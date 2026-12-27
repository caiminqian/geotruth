# Round QE Report

Queue H step 50: check2 schematic Symbol-lookup
`str(a.get("Symbol"))` counted disclosure. Baseline
`2c431bb`, code commit `16bdd93`. No push.
Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. Zero-case captured before
editing and re-verified after. Hand-finished to the QD
proposal spec after the opencode QE run died silently
with no edits.

## Audit: the single ungated lookup, the join half PZ left open

One read site in `src/geotruth/check2.py`
`_load_schematic` (line 765 at `2c431bb`):
`symbol_models_by_doc.get(str(a.get("Symbol")))` at
component instantiation, where `a` is the component's
attribute dict. PZ disclosed the DOCHEAD `uuid` bucket
key; the component `Symbol` ATTR value that looks the
bucket up still coerced, with no truthy/`is not None`
gate. The value is stored raw by the ATTR branch
(gate: parent and key truthy, `value is not None`), so
falsy malformed values are stored too and explicit
`None` never is. A by-doc hit supplies the model;
a miss falls through `symbol_models.get(part_id) or
_component_model(part_id)`.

Old coercion, proven synthetically before editing on
minimal schematics (SYMBOL doc with `Symbol` ATTR
partId `OTHER.1` value `MODELX`, component partId
`PART.1`; joined model `MODELX`, fallback `PART`):

- Legal `"u1"` verbatim, no strip: spaced uuid
  `" u1 "` (stripped by `_doc_uuid` to bucket `"u1"`)
  joins only bare `"u1"`, spaced lookup `" u1 "` never
  joins — the existing asymmetry, preserved. Legal
  `"None"` joins a `"None"`-uuid bucket; legal `""`
  never joins (no `""` bucket can exist: `_doc_uuid`
  maps empty to `None`, the store is gated on truthy
  uuid).
- Missing Symbol ATTR and explicit `value: None`
  both coerced to `"None"` and joined a doc whose
  uuid is literally `"None"` — the one site where
  missing itself fabricates. The two are
  indistinguishable at lookup (`None` is never
  stored), as is an empty-id component (no `""`
  attrs key) or an orphan-parent Symbol ATTR.
- Truthy and falsy malformed alike coerced to their
  literal and fabricated the join against a legal
  string uuid of the same literal: `123` / `["u1"]` /
  `True` / `1.5` / `0` / `False` / `[]` / `{}` against
  uuid `"123"` / `"['u1']"` / `"True"` / `"1.5"` /
  `"0"` / `"False"` / `"[]"` / `"{}"` all joined
  `MODELX`. Without a same-literal bucket the outcome
  was already the fallback, silently.
- Same-record consumption: key/parentId gates decide
  presence (malformed key or parentId stores nothing,
  counted under PR/QC); the fallback chain decides
  what a dismantled join falls back to
  (`symbol_models[part_id]` when the doc Symbol
  ATTR's partId equals the component's, else
  `_component_model(part_id)`). Lookup is read-only;
  overwrite happens only in the attrs dict (last
  write wins), and duplicate COMPONENT records each
  look up.

Fixture distribution (`tests/fixtures/demo/P1.esch2`):
5 instantiated components, all Symbol values legal
non-empty strings; 10 `Symbol` ATTR records, of which
only the 5 component-parented ones are ever consumed
(the rest have parent `""` or a partId string) — no
malformed exporter form to preserve, and a first
demonstration that ATTR-record counting would
overcount.

## Counting rule, unset semantics, fallback decision

New `_symbol_lookup_key` helper beside `_doc_uuid`,
dynamic key `malformed_check2_symbol_lookup_inputs`
(nonzero only, surfaced through `check_pin_mapping`
coverage; cli `check2` is a passthrough, so no cli
whitelist or zero-init entry applies). The PCB loader
never performs this lookup, so there is one
schematic key and no PCB key; the same dirty file
passed as both params counts the schematic side once.

- Legal = string returned verbatim, no strip added,
  `""` and `"None"` included: both look up exactly as
  before (`""` still misses, `"None"` still hits a
  same-literal bucket).
- Unset: missing and explicit `None` are the same
  unset (indistinguishable at lookup, `None` never
  stored), uncounted, result `None`, which skips the
  by-doc lookup and takes the existing fallback
  chain. This is the one behavior change beyond
  disclosure for a non-malformed form: unset no
  longer fabricates a `"None"`-bucket join.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted,
  fallback `None`, never guessed. Present-malformed
  is not unset, even though the fallback coincides.

Counting unit is the consumed COMPONENT record, not
the ATTR record — the opposite of PR/QC/QD, argued
from the read point: those fields are read for every
ATTR record before the storage gates, so every record
is consumed; this value is stored raw and read only
at instantiation, and the ATTR branch cannot know
whether it will be consumed at all. An orphan-parent
Symbol ATTR, a component gated out by x/y/partId, and
a malformed value overwritten by a later legal write
are all zero-consumption and uncounted; duplicate
COMPONENT records sharing an id each look up and
count once each (QB/PH consumed-record precedent).
Same-record gates that keep the value out of the
attrs dict (malformed key/parentId, `value: None`,
malformed component id falling back to `""`) leave
the lookup unset and uncounted here; those records
count under their own keys, neither swallows the
other.

Fallback is skip the by-doc lookup (`None`; no `None`
bucket can exist, the store is gated on truthy uuid),
argued against QD where the same choice arose: `""`
also misses (no `""` bucket can exist either), so the
two are outcome-equivalent today and the choice is
purely convergence shape. `""` is a legal present
Symbol value, so a `""` fallback would conflate
malformed with legal-empty in the lookup shape and
break the established rule that malformed converges
to the unset shape modulo the counter; `None` is
exactly the missing/`None` unset shape. If a `""`
bucket ever became possible, the `""` fallback would
additionally fabricate joins — the `None` fallback
cannot.

## Join direction and fallback reasoning

- Dismantling a fabricated literal join (Symbol `123`
  vs legal uuid `"123"`, or missing Symbol vs uuid
  `"None"`) loses the by-doc model; the component
  falls back to `symbol_models[part_id]` or
  `_component_model(part_id)`, which may change the
  model, reference lookup, and findings. That is the
  disclosed cost of removing a coercion-fabricated
  join; the counter names the exporter bug (for the
  missing case there is no counter — a `"None"`-uuid
  doc simply stops donating its model to Symbol-less
  components, which is the correct unset semantics).
- Malformed without a same-literal bucket keeps its
  exact old outcome and only gains the counter.
- Legal (incl. spaced, `""`, `"None"`) values are
  byte-for-byte unchanged.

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

New `test_malformed_check2_symbol_lookup_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 32 -> 33), pinning on the minimal
schematics above: legal and spaced asymmetry verbatim
(spaced uuid joins bare lookup only, spaced lookup
never joins, legal `"None"` hits, legal `""` misses);
missing/`None` unset uncounted and no longer joining
a `"None"` bucket (empty-id component likewise);
truthy and falsy malformed `123`/`["u1"]`/`True`/
`1.5`/`0`/`False`/`[]`/`{}` literal joins dismantled
and counted, malformed without a bucket counted with
outcome unchanged; fallback chain
(`symbol_models[part_id]` hit for malformed counted
and missing uncounted, else `_component_model`);
counting unit (duplicate components count 2, gated-out
component by missing x/y/partId or empty partId and
orphan parent count 0, malformed overwritten by legal
counts 0, legal overwritten by malformed counts 1,
two malformed writes count 1); same-record gates
(malformed key/parentId/component id count under
PR/QC/QB keys only, lookup unset); real-fixture
mutation (5 consumed Symbol values to `123` -> key 5,
matched models unchanged, unmatched models fall back
to `Ground-GND` x3, identical to `None`/`""` mutation
modulo the counter; all 10 Symbol values to `123`
still counts 5; same dirty file as both params counts
5 once); cli clean has no key, dirty counts 5.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 33 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the Symbol-lookup malformed
key surfaces through coverage dynamic keys, not the
cli check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  Symbol value and a legal string doc uuid literally
  equal to the coerced text (`"123"`, `"['u1']"`)
  loses that model join; matching and findings may
  change with it. The counter names the exporter
  bug; the fix is string Symbol values.
- A doc whose uuid is literally `"None"` no longer
  donates its model to components with missing/`None`
  Symbol attributes. That join was fabricated by
  `str(None)`; there is no counter for it because
  unset is not malformed.
- The counter does not split truthy from falsy, and
  counts consumption, not records: a malformed Symbol
  ATTR that is orphaned, overwritten, or on a
  gated-out component is not disclosed, and duplicate
  components disclose the same stored value once
  each. That is the read-point semantics argued
  above, but it means the count is not an ATTR-record
  census.
- Both Symbol join halves are now disclosed (PZ uuid
  bucket key, QE lookup value); the remaining
  schematic coercions are the `partId` sites, the
  `_as_text` value sites, and float crash-hardening.

## Next (QF proposal)

Queue H step 51: check2 schematic Designator
`_as_text(a.get("Designator"))` counted disclosure —
the smallest substantive next silent-coercion site, a
single consumed lookup mirroring QE's shape:
`src/geotruth/check2.py` line 852 at `16bdd93`,
`designator=_as_text(a.get("Designator"))` in
`_load_schematic` instantiation. Designator is the
pairing join key against the PCB side (exact after
strip, casefolded at pairing), and `_as_text` coerces
non-strings via `str()` while swallowing bool to
`None` — proven synthetically at `16bdd93`: schematic
Designator `123` / `0` / `["R1"]` become `"123"` /
`"0"` / `"['R1']"` and a malformed schematic `123`
pairs (matched=1) with a legal PCB Designator
`"123"`, while `True`/`False` silently become no
designator; missing/`None`/`""` are already `None`,
spaced legal `" R1 "` strips to `"R1"`. Audit needs
synthetic proof first (legal verbatim modulo the
existing strip — unlike QE this site does strip, and
pairing casefolds, both to preserve; missing/`None`/
`""`/whitespace-only; truthy and falsy malformed vs
legal PCB designator literals, bool swallowed;
same-record consumption — value stored raw, key/
parentId gates decide presence, duplicate COMPONENT
records each consume, gated-out components never do;
consequence split — dismantled pairing drops the
component to unmatched/coverage-only, no model
fallback chain here). Counting rule to argue: per
consumed COMPONENT record (QE precedent, same read
point) vs per ATTR record; unset semantics for
missing/`None`/`""` (already unified to `None` by
`_as_text`, no fabrication to dismantle — simpler
than QE); fallback `None` (no designator, converge
to unset) vs `""` (pairing skips falsy designators
either way, convergence-shape choice argued against
QE/QD). Stats key name to pin (e.g.
`malformed_check2_designator_inputs`), split from the
PCB mirror `designator=_as_text(a.get("Designator"))`
in `_load_pcb_components` (line 1011 at `16bdd93`,
same coercion proven: PCB `123` -> `"123"`) per the
PR/PS, QC/QD loader-split precedent — PCB side is
the following round, not this one. Deferred beyond
QF: schematic `partId` coercions (ATTR Symbol-model
key, ATTR pin_attrs key, PIN partId, COMPONENT
partId — one field, four sites, a bigger round);
remaining `_as_text` value sites (Pin Number/Name,
Global Net Name, Symbol model value, DeviceName,
padNet); check2 `float(x/y)` raises instead of
coercing (crash-hardening, not silent disclosure).
