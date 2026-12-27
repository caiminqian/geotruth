# Round QF Report

Queue H step 51: check2 schematic Designator
`_as_text(a.get("Designator"))` counted disclosure.
Baseline `f18c9d5`, code commit `2a23ca8`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. Zero-case captured before
editing and re-verified after. Hand-finished to the QE
proposal spec after the opencode QF run died silently
with no edits.

## Audit: the pairing join key, coerced on the schematic side

One read site in `src/geotruth/check2.py`
`_load_schematic` (line 852 at `f18c9d5`):
`designator=_as_text(a.get("Designator"))` at component
instantiation, where `a` is the component's attribute
dict. The designator is the pairing join key against
the PCB side (`check_pin_mapping` casefolds both sides
and pairs exactly; falsy designators never enter the
pairing bucket and count coverage-only). The value is
stored raw by the ATTR branch (gate: parent and key
truthy, `value is not None`), so falsy malformed values
are stored too and explicit `None` never is. `_as_text`
coerces non-strings via `str()` while swallowing bool
to `None`.

Old coercion, proven synthetically before editing on
minimal schematic/PCB pairs:

- Legal `"R1"` verbatim modulo the existing strip:
  spaced `" R1 "` strips to `"R1"` and pairs with PCB
  `"R1"`; lower `"r1"` stays `"r1"` and pairs via
  pairing casefold — unlike QE this site does strip,
  and both strip and casefold are preserved. Legal
  `"None"` / `"123"` are ordinary designators.
- Missing, explicit `None`, `""`, and whitespace-only
  were already unified to `None` by `_as_text` — no
  fabrication to dismantle, simpler than QE (no
  `str(None)` join). The four are indistinguishable at
  instantiation (`None` is never stored), as is an
  empty-id component (no `""` attrs key).
- Truthy and falsy malformed coerced to their literal
  and fabricated the pairing against a legal PCB
  designator of the same literal: `123` / `0` /
  `["R1"]` / `1.5` / `[]` / `{}` against PCB `"123"` /
  `"0"` / `"['R1']"` / `"1.5"` / `"[]"` / `"{}"` all
  paired (matched=1). `True`/`False` were silently
  swallowed to no designator. Without a same-literal
  PCB designator the outcome was already unmatched,
  silently.
- Same-record consumption: key/parentId gates decide
  presence (malformed key or parentId stores nothing,
  counted under PR/QC); duplicate COMPONENT records
  each consume; gated-out components (missing x/y/
  partId, empty partId) and orphan-parent ATTRs never
  do; last write wins in the attrs dict.
- Consequence split: dismantling a fabricated pairing
  drops the component to unmatched/coverage-only on
  both sides — there is no model-style fallback chain
  here, the designator simply becomes absent.

Fixture distribution (`tests/fixtures/demo/P1.esch2`):
5 instantiated components, 8 `Designator` ATTR
records. Only 4 are parented to instantiated
components (`R1`, `D1` legal strings; 2 explicit
`None`, never stored); the other 4 are template
defaults (`R?`/`LED?`/`U?`/`?`) never consumed, and
the 5th component has no Designator ATTR at all.
Instantiated designators `[None, "R1", "D1", None,
None]`, matched 2 — no malformed exporter form to
preserve, and ATTR-record counting would overcount
the template defaults.

## Counting rule, unset semantics, fallback decision

New `_schematic_designator` helper beside
`_symbol_lookup_key`, dynamic key
`malformed_check2_designator_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Split from the PCB mirror
`designator=_as_text(a.get("Designator"))` in
`_load_pcb_components` (line 1067 after this round,
same coercion proven: PCB `123` -> `"123"` pairs with
legal schematic `"123"`, bool swallowed) per the
PR/PS, QC/QD loader-split precedent — the PCB side is
the following round, not this one, and will take its
own `pcb_`-infix key. The same dirty file passed as
both params counts the schematic side once.

- Legal = string via `_as_text` (strip, `""`/
  whitespace-only to `None`), pairing casefold
  unchanged: legal values are byte-for-byte unchanged.
- Unset: missing, explicit `None`, `""`, and
  whitespace-only are the same unset (already unified
  by `_as_text`, indistinguishable at instantiation),
  uncounted, result `None`. No behavior change for
  any non-malformed form — unlike QE there was no
  unset fabrication to dismantle.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None`, never guessed. For bool the outcome
  is unchanged (was already swallowed to `None`); it
  only gains the counter.

Counting unit is the consumed COMPONENT record, not
the ATTR record — QE precedent, same read point: the
value is stored raw and read only at instantiation,
and the ATTR branch cannot know whether it will be
consumed at all. An orphan-parent Designator ATTR, a
component gated out by x/y/partId, a template-default
ATTR, and a malformed value overwritten by a later
legal write are all zero-consumption and uncounted;
duplicate COMPONENT records sharing an id each consume
and count once each. Same-record gates that keep the
value out of the attrs dict (malformed key/parentId,
`value: None`, malformed component id falling back to
`""`) leave the designator unset and uncounted here;
those records count under their own keys, neither
swallows the other.

Fallback is `None` (no designator), argued against
QE/QD where the same choice arose: `""` also never
enters the pairing bucket (pairing skips falsy
designators either way), so the two are
outcome-equivalent for pairing and the choice is
convergence shape. But here `""` is not even a legal
present shape — legal `""` already maps to `None`
through `_as_text` — so a `""` fallback would surface
in unmatched output as a shape no legal or unset input
can produce, breaking the established rule that
malformed converges to the unset shape modulo the
counter; `None` is exactly the missing/`None`/`""`
unset shape.

## Join direction and fallback reasoning

- Dismantling a fabricated literal pairing (schematic
  `123` vs legal PCB `"123"`) drops both components
  to unmatched: `physical_components_matched` falls,
  `unmatched_schematic` and `unmatched_pcb` each gain
  an entry, and pin-level findings for that pair
  disappear with the pairing. That is the disclosed
  cost of removing a coercion-fabricated join; the
  counter names the exporter bug. There is no fallback
  chain to soften it — no designator means
  coverage-only, by design.
- Malformed without a same-literal PCB designator
  keeps its exact old outcome and only gains the
  counter; bool likewise.
- Legal (incl. spaced, lower-case, `"None"`, `"123"`)
  and unset values are byte-for-byte unchanged.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`, no
malformed key in any output — byte-identical:

- cli `check2('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 2159
  bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- cli `check3('tests/fixtures/pcb_wired/PCB2.epcb2')`:
  369 bytes, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`.
- cli `check4('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`
  (check_production): 5233 bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`.

## Tests

New `test_malformed_check2_designator_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 33 -> 34), pinning on the minimal pairs
above: legal strip and pairing casefold verbatim
(spaced `" R1 "` pairs, `"r1"` pairs, legal `"123"`
pairs); missing/`None`/`""`/whitespace-only unset
uncounted (empty-id component likewise); truthy and
falsy malformed `123`/`0`/`["R1"]`/`True`/`False`/
`1.5`/`[]`/`{}` literal pairings dismantled and
counted, malformed without a same-literal PCB
designator counted with outcome unchanged; counting
unit (duplicate components count 2, gated-out
component by missing x/y/partId or empty partId and
orphan parent count 0, malformed overwritten by legal
counts 0, legal overwritten by malformed counts 1,
two malformed writes count 1); same-record gates
(malformed key/parentId/component id count under
PR/QC/QB keys only, designator unset); real-fixture
mutation (2 consumed legal Designator values to `123`
-> key 2, matched 2 -> 0, unmatched 5 schematic / 2
PCB, identical to `None`/`""` mutation modulo the
counter; all 8 Designator values to `123` counts 4 —
legal 2 plus explicit-`None` 2 become present-
malformed, template defaults 4 unconsumed; same dirty
file as both params counts 2 once); cli clean has no
key, dirty counts 2.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 34 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the Designator malformed key
surfaces through coverage dynamic keys, not the cli
check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  Designator value and a legal PCB designator
  literally equal to the coerced text (`"123"`,
  `"['R1']"`) loses that pairing; matched count and
  pin findings change with it. The counter names the
  exporter bug; the fix is string Designator values.
- Bool Designator values were already no-designator;
  they now also count. An exporter writing `true`/
  `false` placeholders will see the counter where
  before there was silence — outcome unchanged.
- The counter does not split truthy from falsy, and
  counts consumption, not records: a malformed
  Designator ATTR that is orphaned, a template
  default, overwritten, or on a gated-out component
  is not disclosed, and duplicate components disclose
  the same stored value once each. That is the
  read-point semantics argued above, but it means the
  count is not an ATTR-record census.
- The pairing join is now disclosed on the schematic
  side only; the PCB mirror still coerces silently
  until QG, so a fabricated pairing can still enter
  from the PCB side (legal schematic `"123"` vs
  malformed PCB `123` pairs today, proven).

## Next (QG proposal)

Queue H step 52: check2 PCB Designator
`_as_text(a.get("Designator"))` counted disclosure —
the smallest substantive next silent-coercion site,
the exact mirror of QF: `src/geotruth/check2.py`
line 1067 at `2a23ca8`,
`designator=_as_text(a.get("Designator"))` in
`_load_pcb_components` instantiation. Same coercion
proven synthetically at `2a23ca8`: PCB Designator
`123` / `0` / `["R1"]` become `"123"` / `"0"` /
`"['R1']"` and malformed PCB `123` pairs (matched=1)
with a legal schematic Designator `"123"`, while
`True`/`False` silently become no designator;
missing/`None`/`""` are already `None`, spaced legal
`" R1 "` strips to `"R1"`. Audit needs synthetic
proof first (legal verbatim modulo the existing strip,
pairing casefold preserved; missing/`None`/`""`/
whitespace-only; truthy and falsy malformed vs legal
schematic designator literals, bool swallowed;
same-record consumption on the PCB side — value stored
raw, key/parentId gates (PS/QD) decide presence,
duplicate PCB COMPONENT records each consume, gated-
out PCB components never do — PCB instantiation gates
differ from schematic (QA drops malformed-id PCB
components), so the gated-out set must be re-derived,
not copied; consequence: dismantled pairing drops
both sides to unmatched/coverage-only, no fallback).
Counting rule to argue: per consumed PCB COMPONENT
record (QF/QE precedent, same read point) vs per ATTR
record; unset semantics missing/`None`/`""` (already
unified to `None` by `_as_text`); fallback `None` vs
`""` argued against QF/QE/QD. Stats key name to pin
(e.g. `malformed_check2_pcb_designator_inputs`), split
from the schematic key per PR/PS, QC/QD, QF precedent
— after QG both pairing halves are disclosed.
Deferred beyond QG: schematic `partId` coercions
(ATTR Symbol-model key, ATTR pin_attrs key, PIN
partId, COMPONENT partId — one field, four sites, a
bigger round); remaining `_as_text` value sites (Pin
Number/Name, Global Net Name, Symbol model value,
DeviceName, padNet); check2 `float(x/y)` raises
instead of coercing (crash-hardening, not silent
disclosure).
