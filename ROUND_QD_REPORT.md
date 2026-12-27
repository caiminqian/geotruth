# Round QD Report

Queue H step 49: check2 PCB ATTR `parentId` counted
disclosure. Baseline `ae5bcad`, code commit `a08bc99`.
No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. Zero-case captured before
editing and re-verified after. Hand-finished to the QC
proposal spec after the opencode QD run died silently
with no edits.

## Audit: the single branch and the join half QA left open

One read site, one storage branch, in
`src/geotruth/check2.py` `_load_pcb_components` (lines
794-796 at `2f3d404`), the exact mirror of QC on the
other loader and the join half of QA's PCB COMPONENT
id site:

- `attrs.setdefault(str(parent), {})[key] = value`
  behind the truthy gate (`parent and key and value is
  not None`): joins PCB COMPONENT id, downstream read
  as Designator (pairing) and DeviceName (model,
  unless body `attrs.DeviceName` shadows it).

Old coercion, proven synthetically before editing on
minimal PCBs (COMPONENT `comp1` + Designator ATTR
`R1` + DeviceName ATTR `MODELX`; joined state
`R1`/`MODELX`):

- Legal `"comp1"` verbatim, no strip: `" comp1 "`
  parentId joins only a spaced COMPONENT id.
- Missing and explicit `None` parentId stored
  nothing.
- Legal `""` never stores (truthy gate), so there is
  no live empty bucket on this side — unlike QC's
  `pin_attrs` branch; an empty-id COMPONENT is dropped
  by QA before any join in any case.
- Truthy malformed coerced to its literal and
  fabricated the join against a legal string COMPONENT
  id: parentId `123` / `["c1"]` / `True` / `1.5`
  against COMPONENT id `"123"` / `"['c1']"` / `"True"`
  / `"1.5"` joined both designator and model — the
  mirror image of QA/QC. A malformed record also
  overwrote a legal same-literal link (legal `"123"`
  then `123`: designator `R1` -> `R9`).
- Falsy malformed `0`/`False`/`[]`/`{}` was gated out
  silently: COMPONENT id `"0"`/`"False"`/`"[]"`/`"{}"`
  joined nothing, and a falsy record could not
  overwrite a legal same-literal link (`"0"` then `0`:
  designator stayed `R1`). No branch split here: the
  PCB loader has no `pin_attrs`-style second branch.
- Same-record consumption: parentId is read for every
  ATTR before the key/value gates. A malformed
  parentId with a malformed key stored nothing (key
  counted separately under PS); with `value: None` or
  missing value nothing stored; a non-Designator/
  DeviceName key (`Foo`) with malformed parentId
  stored under the literal, unread downstream.
  Consequences split by key: malformed parentId on
  the Designator record loses only the designator
  (model kept), on the DeviceName record only the
  model (designator kept). Body `attrs.DeviceName`
  shadows the ATTR DeviceName (even when `None`)
  without consulting parentId.

Fixture distribution (`tests/fixtures/pcb_wired/
PCB2.epcb2`): 29 ATTR records; parentId 19 non-empty
legal strings, 10 `""`, no missing, no `None`, no
malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

QC's `_attr_parent_id` helper generalized with a
`stats_key` parameter (the `_attr_key` PR/PS shape),
PCB side passing the new dynamic key
`malformed_check2_pcb_attr_parent_id_inputs` (nonzero
only, surfaced through `check_pin_mapping` coverage;
cli `check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Split by loader/file per
the PS precedent, as QC pre-registered: the same
dirty file passed as both params counts each side
under its own key, neither double-counts within a
key, and the schematic key's semantics are unchanged.

- Legal = string returned verbatim, no strip added,
  `""` included: the truthy gate still excludes `""`,
  so legal empty parentId stores nothing exactly as
  before.
- Unset: missing and explicit `None` are the same
  unset, uncounted, result `None`, which the truthy
  gate already skips exactly as before.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted
  once per ATTR record, fallback `None`, never
  guessed. Present-malformed is not unset, even
  though the fallback value coincides.

Counting scope is every ATTR record: parentId is read
before the key/value gates and the storage gate
consults it, so those gates do not gate the count
(PR/PS key and QC parentId precedent); a malformed
key on the same record counts separately under its
own key, neither swallows the other. The loader has
no docType gate, so ATTR records under any DOCHEAD
(PCB/SYMBOL/FOOTPRINT/`""`), or before any, count.
Duplicates count per record; a malformed record
stores nothing and never overwrites or revokes a
legal link, legal last-write still wins.

Fallback is skip storing (`None`, no bucket), argued
against QC where the choice was forced, and here
where it is not:

- On this side `""` is also gated out by the truthy
  gate, so `None` and `""` store identically — there
  is no live empty bucket to fabricate into (QC's
  `pin_attrs` hazard) and no unreachable `""` key
  would become reachable (QC's `attrs` hazard; an
  empty-id COMPONENT is dropped by QA regardless).
  The choice is purely which shape malformed
  converges to.
- `""` is a legal present value on this side (10 of
  29 fixture records), so a `""` fallback would
  conflate malformed with legal-empty in the stored
  shape and break the established rule that malformed
  converges to the unset shape modulo the counter.
- `None` is exactly the missing/`None` unset shape
  and the QC fallback, so both loaders now share one
  helper, one rule, and one convergence shape; only
  the stats key splits. Same-record consumption
  otherwise unchanged: body `attrs.DeviceName`
  shadowing does not consult parentId and still
  applies under a malformed DeviceName ATTR parentId
  (which is counted).

## Join direction and fallback reasoning

- Dismantling a fabricated literal join (parentId
  `123` vs legal COMPONENT id `"123"`) loses the
  designator (component no longer matches its
  schematic counterpart, matched count falls) and/or
  the DeviceName model (reference lookup may change),
  depending on which record was malformed. That is
  the disclosed cost of removing a coercion-fabricated
  join; the counter names the exporter bug and the
  fix is string parentIds at export.
- Falsy malformed keeps its exact old outcome
  (nothing stored, no overwrite) and only gains the
  counter.
- Legal (incl. spaced and `""`), missing and `None`
  parentIds are byte-for-byte unchanged.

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

New `test_malformed_check2_pcb_attr_parent_id_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 31 -> 32), pinning on the minimal PCBs
above: legal and spaced parentId verbatim;
missing/`None`/`""` unset-or-gated uncounted and
same-shaped (empty-id COMPONENT dropped); truthy
malformed `123`/`["c1"]`/`True`/`1.5` literal joins
dismantled, falsy `0`/`False`/`[]`/`{}` gated out
and now counted, each converging to the unset shape
modulo the counter; single key per record (one
malformed record counts 1, two count 2); same-record
gates do not gate the count (malformed key counts
both keys, `value: None`, missing value, non-
Designator/DeviceName key; Designator-only vs
DeviceName-only consequences; body
`attrs.DeviceName` shadow incl. `None` still applies
and the malformed record still counts); duplicates
(malformed never overwrites legal, truthy or falsy;
legal last-write wins after malformed and after
legal); no docType gate (PCB/SYMBOL/FOOTPRINT/`""`
heads, before any DOCHEAD); real-fixture mutation
(all 29 ATTR parentIds to `123` -> PCB key 29,
schematic key absent, matched 0; identical to
`None`/`""` mutation modulo the counter; both sides
dirty counts schematic 233 + PCB 29; same dirty PCB
file as both params counts 29 under each key); cli
clean has neither key, dirty counts PCB 29 only.
One stale QC-test comment updated (same-file case now
also counts the PCB key); no QC assertion changed.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 32 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the PCB parentId malformed
key surfaces through coverage dynamic keys, not the
cli check3 whitelist.

## Caveats

- A PCB whose exporter wrote a numeric/list parentId
  and a legal string COMPONENT id literally equal to
  the coerced text (`"123"`, `"['c1']"`) loses that
  designator and/or model join; matching and findings
  may change with it. The counter names the exporter
  bug; the fix is string parentIds.
- The counter does not split truthy from falsy or
  Designator from DeviceName consumption; one count
  per ATTR record either way, including records whose
  key/value gates would have stored nothing —
  parentId is read for every ATTR, so it is disclosed
  for every ATTR.
- Both ATTR parentId sides are now disclosed; the
  remaining schematic coercions are the `partId`
  sites and the Symbol-lookup half (QE below).

## Next (QE proposal)

Queue H step 50: check2 schematic Symbol-lookup
`str(a.get("Symbol"))` counted disclosure — the
smallest substantive next silent-coercion site, a
single ungated lookup: `src/geotruth/check2.py` line
765 at `a08bc99`, `symbol_models_by_doc.get(
str(a.get("Symbol")))`, the join half PZ left open
(PZ disclosed the DOCHEAD `uuid` bucket key; the
component `Symbol` ATTR value that looks the bucket
up still coerces). Unlike the parentId sites there
is no truthy/`is not None` gate, so every malformed
form can fabricate a model join against a legal
string uuid of the same literal — proven
synthetically at `a08bc99`: Symbol value `123` /
`["u1"]` / `0` against DOCHEAD uuid `"123"` /
`"['u1']"` / `"0"` all joined the by-doc model, and
even a missing Symbol ATTR coerces to `"None"` and
joins a doc whose uuid is literally `"None"`. Audit
needs synthetic proof first (legal verbatim incl.
spaced — lookup does not strip while `_doc_uuid`
does, an existing asymmetry to preserve; missing/
`None`/`""`; truthy and falsy malformed vs legal
uuid literals; same-record consumption — the value
is stored raw by the ATTR branch, so key/parentId
gates decide whether it is present at all, and the
fallback chain `symbol_models.get(part_id) or
_component_model(part_id)` decides what a dismantled
join falls back to; overwrite is not in play, the
lookup is read-only, but duplicate COMPONENT records
each look up). Counting rule to argue: per consumed
COMPONENT record vs per ATTR record (the value is
consumed at instantiation, possibly zero times if
the COMPONENT is gated out by x/y/partId, or once
per duplicate), unset semantics for missing/`None`
(currently `"None"`-lookup, not unset — the one
site where missing itself fabricates), and a
fallback that skips the by-doc lookup (converge to
missing) vs `""` (no `""` bucket can exist,
`_doc_uuid` maps empty to `None` and the store is
gated on truthy uuid, so both miss — again a
convergence-shape choice, argued against QD).
Deferred beyond QE: schematic `partId` coercions
(ATTR Symbol-model key line 700, ATTR pin_attrs key
line 706, PIN partId line 714, COMPONENT partId
line 756 at `a08bc99` — one field, four sites, a
bigger round); check2 `float(x/y)` raises instead
of coercing (crash-hardening, not silent
disclosure).
