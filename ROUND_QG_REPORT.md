# Round QG Report

Queue H step 52: check2 PCB Designator
`_as_text(a.get("Designator"))` counted disclosure.
Baseline `0cb21b5`, code commit `4b925a9`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. Zero-case captured before
editing and re-verified after. Hand-finished to the QF
proposal spec after the opencode QG run died silently
with no edits.

## Audit: the pairing join key, coerced on the PCB side

One read site in `src/geotruth/check2.py`
`_load_pcb_components` (line 1087 at `0cb21b5`):
`designator=_as_text(a.get("Designator"))` at component
instantiation, where `a` is the component's attribute
dict — the exact mirror of QF's schematic side. The
designator is the pairing join key against the
schematic side (`check_pin_mapping` casefolds both
sides and pairs exactly; falsy designators never enter
the pairing bucket and count coverage-only). The value
is stored raw by the ATTR branch (gate: parent and key
truthy, `value is not None`), so falsy malformed values
are stored too and explicit `None` never is; body
`attrs` `Designator` is never read (unlike
`DeviceName`'s body fallback). `_as_text` coerces
non-strings via `str()` while swallowing bool to
`None`.

Old coercion, proven synthetically before editing on
minimal schematic/PCB pairs:

- Legal `"R1"` verbatim modulo the existing strip:
  spaced `" R1 "` strips to `"R1"` and pairs with
  schematic `"R1"`; lower `"r1"` stays `"r1"` and
  pairs via pairing casefold — both strip and casefold
  are preserved. Legal `"None"` / `"123"` are ordinary
  designators.
- Missing, explicit `None`, `""`, and whitespace-only
  were already unified to `None` by `_as_text` — no
  fabrication to dismantle. The four are
  indistinguishable at instantiation (`None` is never
  stored).
- Truthy and falsy malformed coerced to their literal
  and fabricated the pairing against a legal schematic
  designator of the same literal: `123` / `0` /
  `["R1"]` / `1.5` / `[]` / `{}` against schematic
  `"123"` / `"0"` / `"['R1']"` / `"1.5"` / `"[]"` /
  `"{}"` all paired (matched=1). `True`/`False` were
  silently swallowed to no designator. Without a
  same-literal schematic designator the outcome was
  already unmatched, silently.
- Same-record consumption, re-derived for the PCB
  loader (its instantiation gates differ from the
  schematic side): key/parentId gates (PS/QD) decide
  presence (malformed key or parentId, or legal empty
  parentId, stores nothing); there is no x/y/partId
  gate (missing x/y still instantiates, x/y default
  0.0); empty/malformed-id components are dropped by
  QA and never consume (head missing/`None`/`""`
  falls back to body `id` — a legal body id consumes
  normally, a malformed body id counts under QA and
  drops); orphan-parent ATTRs never consume; last
  write wins in the attrs dict. One correction to the
  QF proposal's expectation: duplicate PCB COMPONENT
  records with the same id do not each consume — they
  collapse in the `components` dict (last body wins)
  and instantiate once, so the stored value counts
  once, unlike the schematic side where duplicate
  components each consume.
- Consequence split: dismantling a fabricated pairing
  drops the component to unmatched/coverage-only on
  both sides — there is no model-style fallback chain
  here, the designator simply becomes absent.

Fixture distribution (`tests/fixtures/pcb_wired/PCB2.epcb2`):
2 instantiated components, 6 `Designator` ATTR
records. Only 2 are parented to instantiated
components (`D1`, `R1` legal strings); the other 4 are
template defaults (`R?`/`LED?`/`U?`/`?`) with empty
parentId, never stored. Instantiated designators
`["D1", "R1"]`, matched 2 — no malformed exporter form
to preserve, and ATTR-record counting would overcount
the template defaults.

## Counting rule, unset semantics, fallback decision

New `_pcb_designator` helper beside
`_schematic_designator`, dynamic key
`malformed_check2_pcb_designator_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Split from the schematic key
`malformed_check2_designator_inputs` per the PR/PS,
QC/QD, QF loader-split precedent — after QG both
pairing halves are disclosed. The same dirty file
passed as both params counts each side's own
consumption under its own key (dirty schematic file:
2 + 2; dirty PCB file: PCB 2 only, the schematic
loader instantiates 0 components from it).

- Legal = string via `_as_text` (strip, `""`/
  whitespace-only to `None`), pairing casefold
  unchanged: legal values are byte-for-byte unchanged.
- Unset: missing, explicit `None`, `""`, and
  whitespace-only are the same unset (already unified
  by `_as_text`, indistinguishable at instantiation),
  uncounted, result `None`. No behavior change for
  any non-malformed form.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None`, never guessed. For bool the outcome
  is unchanged (was already swallowed to `None`); it
  only gains the counter.

Counting unit is the consumed PCB COMPONENT record,
not the ATTR record — QF/QE precedent, same read
point: the value is stored raw and read only at
instantiation, and the ATTR branch cannot know whether
it will be consumed at all. An orphan-parent
Designator ATTR, a template-default ATTR (empty
parentId), a QA-dropped empty/malformed-id component,
a malformed value overwritten by a later legal write,
and a body-`attrs` Designator are all zero-consumption
and uncounted; duplicate same-id COMPONENT records
collapse to one instantiation and count once (the PCB
dict semantics above, differing from QF). Same-record
gates that keep the value out of the attrs dict
(malformed key/parentId, `value: None`, legal empty
parentId) leave the designator unset and uncounted
here; those records count under their own keys (PS/QD),
neither swallows the other.

Fallback is `None` (no designator), argued as in QF
against QE/QD where the same choice arose: `""` also
never enters the pairing bucket (pairing skips falsy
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

- Dismantling a fabricated literal pairing (legal
  schematic `"123"` vs malformed PCB `123`) drops both
  components to unmatched: `physical_components_matched`
  falls, `unmatched_schematic` and `unmatched_pcb` each
  gain an entry, and pin-level findings for that pair
  disappear with the pairing. That is the disclosed
  cost of removing a coercion-fabricated join; the
  counter names the exporter bug. There is no fallback
  chain to soften it — no designator means
  coverage-only, by design.
- Malformed without a same-literal schematic
  designator keeps its exact old outcome and only gains
  the counter; bool likewise.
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

New `test_malformed_check2_pcb_designator_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 34 -> 35), pinning on the minimal pairs
above: legal strip and pairing casefold verbatim
(spaced `" R1 "` pairs, `"r1"` pairs, legal `"123"`
pairs); missing/`None`/`""`/whitespace-only unset
uncounted; truthy and falsy malformed `123`/`0`/
`["R1"]`/`True`/`False`/`1.5`/`[]`/`{}` literal
pairings dismantled and counted (schematic key
untouched), malformed without a same-literal schematic
designator counted with outcome unchanged; counting
unit (duplicate same-id components collapse and count
1, missing x/y still consumes, orphan parent counts
0, malformed overwritten by legal counts 0, legal
overwritten by malformed counts 1, two malformed
writes count 1, body-`attrs` Designator legal or
malformed never consumed); same-record gates
(malformed key/parentId count under PS/QD keys only,
legal empty parentId unset, empty-id component dropped
uncounted, malformed id under QA key only, head-empty
body-id fallback consumes, malformed body id under QA
key only); real-fixture mutation (2 consumed legal
Designator values to `123` -> key 2, matched 2 -> 0,
unmatched 5 schematic / 2 PCB, identical to
`None`/`""` mutation modulo the counter; all 6
Designator values to `123` still counts 2 — template
defaults' empty parentId never stores, unlike the
schematic side's all-mutation count of 4; same dirty
PCB file as both params counts PCB 2 once, schematic
key absent); cli clean has no key, dirty counts 2.
The QF test's same-file assertion was updated to the
now-disclosed mirror (dirty schematic file as both
params counts 2 under each key).

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 35 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the PCB Designator malformed
key surfaces through coverage dynamic keys, not the
cli check3 whitelist.

## Caveats

- A PCB whose exporter wrote a numeric/list Designator
  value and a legal schematic designator literally
  equal to the coerced text (`"123"`, `"['R1']"`) loses
  that pairing; matched count and pin findings change
  with it. The counter names the exporter bug; the fix
  is string Designator values.
- Bool Designator values were already no-designator;
  they now also count. An exporter writing `true`/
  `false` placeholders will see the counter where
  before there was silence — outcome unchanged.
- The counter does not split truthy from falsy, and
  counts consumption, not records: a malformed
  Designator ATTR that is orphaned, a template default,
  overwritten, on a QA-dropped component, or in body
  `attrs` is not disclosed, and duplicate same-id
  COMPONENT records disclose the stored value once,
  not once per record. That is the read-point
  semantics argued above, but it means the count is
  not an ATTR-record census.
- The pairing join is now disclosed on both sides;
  the remaining silent-coercion surface is the
  deferred list below (partId, other `_as_text` value
  sites, float crash-hardening).

## Next (QH proposal)

Queue H step 53: check2 schematic Global Net Name
`_as_text(attrs.get(component.component_id, {}).get(_NET_NAME_ATTR))`
counted disclosure — the smallest substantive next
silent-coercion site: `src/geotruth/check2.py` line
1025 at `4b925a9`, the single read site in
`_load_schematic`'s net-label pass. Same coercion
proven synthetically at `4b925a9` on a minimal
component/pin/segment: Global Net Name `123` / `0` /
`["GND"]` become net labels `"123"` / `"0"` /
`"['GND']"` and the pin on the labelled segment takes
that fabricated net, while `True`/`False` silently
become no label; missing/`None`/`""` are already
`None`, spaced legal `" GND "` strips to `"GND"`. The
label is a join identity (it names the wire net that
pin nets, and downstream net comparisons, are derived
from), so a coerced label can fabricate or mask net
identity exactly as a coerced designator fabricated
pairing. It is preferred over the other deferred
`_as_text` value sites because it is one site with the
QF/QG consumption shape already established: value
stored raw in attrs, read once per instantiated
component, so counting per consumed component,
unset = missing/`None`/`""`/whitespace-only uncounted,
fallback `None` (no net point) vs `""` argued against
QF/QG, stats key to pin (e.g.
`malformed_check2_global_net_name_inputs`). Pin
Number/Name (lines 990-991) are the more central join
keys but are two fields with a `pin_attrs`-vs-`attrs`
fallback and per-pin consumption — a bigger round;
padNet (line 1133) pairs with PAD `netName` (line
1118) as two sites feeding one net field;
`DeviceName` runs through `_model_from_device_name`'s
dict/JSON-string branches; the Symbol model value
(line 945) is read at ATTR-record time into two dicts,
so its counting unit needs its own argument. Audit
needs synthetic proof first (legal verbatim modulo the
existing strip; missing/`None`/`""`/whitespace-only;
truthy and falsy malformed vs segment labelling, bool
swallowed; consumption gates — orphan parent,
gated-out component, overwritten value, duplicate
components each consume, key/parentId gates PR/QC
decide presence; consequence: dismantled label leaves
the segment unlabelled and its pins net-less, no
fallback). Deferred beyond QH: schematic `partId`
coercions (ATTR Symbol-model key, ATTR pin_attrs key,
PIN partId, COMPONENT partId — one field, four sites,
a bigger round); remaining `_as_text` value sites (Pin
Number/Name, Symbol model value, DeviceName,
padNet/netName); check2 `float(x/y)` raises instead of
coercing (crash-hardening, not silent disclosure).
