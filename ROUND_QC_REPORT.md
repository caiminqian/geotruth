# Round QC Report

Queue H step 48: check2 schematic ATTR `parentId`
counted disclosure. Baseline `013954b`, code commit
`2f3d404`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. Zero-case captured before
editing and re-verified after. Hand-finished to the QB
proposal spec after the opencode QC run died silently
with no edits.

## Audit: the two branches and both join halves

One read site, two storage branches, in
`src/geotruth/check2.py` `_load_schematic` (lines
567-580 at `cf6f366`), the other join half of both QB
sites:

- `attrs.setdefault(str(parent), {})[key] = value`
  behind a truthy gate (`parent and key and value is
  not None`): joins COMPONENT id (Designator/Symbol/
  Global Net Name) and, as fallback, PIN id when the
  pin ATTR has no partId.
- `pin_attrs.setdefault((str(partId), str(parent)),
  {})[key] = value` behind `parent is not None` plus
  Pin Number/Name key and partId present, with no
  value gate: joins PIN id within its part.

Old coercion, proven synthetically before editing on
minimal schematics (COMPONENT `c1` partId `M.1` +
Designator ATTR + PIN `p1` partId `M.1` + Pin Number
ATTR with partId; joined state designator `R1`, model
`M`, pin `p1/1`):

- Legal `"c1"`/`"p1"` verbatim, no strip: `" c1 "` /
  `" p1 "` parentId joins only a spaced id.
- Missing and explicit `None` parentId stored in
  neither branch, for both ATTR kinds.
- Legal `""` splits by branch: never reaches `attrs`
  (truthy gate), so an empty-id COMPONENT joins
  nothing; reaches `pin_attrs`, so an empty-id PIN
  joins the empty bucket (partId required; without
  partId the `attrs` fallback misses). This is the QB
  empty bucket, preserved.
- Truthy malformed coerced to its literal and
  fabricated either join against a legal string id:
  parentId `123` / `["c1"]` / `True` / `1.5` against
  COMPONENT id `"123"` / `"['c1']"` / `"True"` /
  `"1.5"` joined the designator; `123` / `["p1"]` /
  `True` / `1.5` against PIN id literals joined the
  pin number — the mirror image of QB. A malformed
  record also overwrote a legal same-literal link
  (legal `"123"` then `123`: designator `R1` -> `R9`).
- Falsy malformed splits by branch: `0`/`False`/`[]`/
  `{}` never reach `attrs` (COMPONENT id `"0"`/`"[]"`
  joined nothing), but land in `pin_attrs` buckets
  `"0"`/`"False"`/`"[]"`/`"{}"` that a legal PIN id of
  the same literal hits, and a falsy record overwrote
  a legal same-literal pin bucket (`"0"` then `0`:
  number `1` -> `9`).
- Same-record consumption: parentId is read for every
  ATTR before the key/value/partId gates. A malformed
  parentId with a malformed key stored nothing (key
  counted separately under PR); with `value: None` the
  `attrs` branch stored nothing but the pin branch
  still created a `None`-valued bucket that shadowed
  the `attrs` fallback; without partId a Pin Number
  ATTR still fabricated the join through `attrs`
  alone; a non-pin key (`Designator`) with malformed
  parentId stored under the literal in `attrs`. A
  `key="Symbol"` record's partId model link does not
  consult parentId at all.

Fixture distribution (`tests/fixtures/demo/
P1.esch2`): 233 ATTR records; parentId 179 non-empty
legal strings, 42 missing, 12 `""`, no `None`, no
malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

New `_attr_parent_id` helper returning `str | None`,
one dynamic key `malformed_check2_attr_parent_id_inputs`
(nonzero only, surfaced through `check_pin_mapping`
coverage; cli `check2` is a passthrough, so no cli
whitelist or zero-init entry applies). One key, not
per-branch: the same record and single read feed both
branches, and a Pin Number record is stored in both,
so per-branch keys would double-count it or attribute
it arbitrarily. PR's single schematic ATTR key and
check3's single `malformed_check3_attr_parent_id_inputs`
are the precedent; PS split by loader/file, and the
still-undisclosed PCB-side parentId (QD below) will
take a `pcb_` key on that precedent. No `pcb_` prefix
here, following PR against PS.

- Legal = string returned verbatim, no strip added,
  `""` included: the branch asymmetry is untouched
  (`attrs` truthy gate still excludes `""`;
  `pin_attrs` still accepts it).
- Unset: missing and explicit `None` are the same
  unset, uncounted, result `None`, which both branches
  already skip exactly as before.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted
  once per ATTR record, fallback `None`, never
  guessed. Present-malformed is not unset, even
  though the fallback value coincides.

Counting scope is every ATTR record: parentId is read
before the key/value/partId gates and both branch
gates consult it, so those gates do not gate the
count (PR key and check3 parentId precedent); a
malformed key on the same record counts separately
under its own key, neither swallows the other. The
loader has no docType gate, so ATTR records under any
DOCHEAD, or before any, count. Duplicates count per
record; a malformed record stores nothing and never
overwrites or revokes a legal link, legal last-write
still wins.

Fallback is skip storing (`None`, no bucket in either
branch), argued per branch against `""`:

- `pin_attrs`: `""` is a live bucket empty-id PINs
  join (QB), so a `""` fallback would fabricate that
  join for every malformed pin ATTR. `None` fails the
  existing `is not None` gate and stores nothing.
- `attrs`: a `""` key is currently unreachable (empty
  parentId is gated out), so a `""` fallback would
  create it and make empty-id COMPONENTs joinable —
  a legal-behavior change. `None` fails the existing
  truthy gate and stores nothing.
- `None` is exactly the unset shape in both branches,
  so malformed converges to missing/`None` modulo the
  counter; no anonymous bucket is created. Same-record
  consumption otherwise unchanged: a `Symbol` record's
  partId model link is still stored under a malformed
  parentId (it never consulted parentId).

## Join direction and fallback reasoning

- Dismantling a fabricated literal join (parentId
  `123` vs legal id `"123"`) loses the designator
  (component no longer matches its PCB counterpart,
  matched count falls) or the pin number/name
  (number-set findings may change), on either branch
  and through the no-partId `attrs` fallback. That is
  the disclosed cost of removing a coercion-fabricated
  join; the counter names the exporter bug and the
  fix is string parentIds at export.
- Falsy malformed on the `attrs` branch keeps its
  exact old outcome (nothing stored) and only gains
  the counter; on the pin branch it loses the
  `"0"`/`"False"`/`"[]"` bucket join and the overwrite
  of a legal same-literal bucket.
- A malformed pin ATTR with `value: None` no longer
  creates the `None`-valued bucket that shadowed the
  `attrs` fallback, so a legal fallback number can
  surface where the shadow hid it.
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

New `test_malformed_check2_attr_parent_id_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 30 -> 31), pinning on the minimal
schematics above: legal and spaced parentId verbatim
on both branches; missing/`None` unset uncounted;
legal `""` branch split (empty COMPONENT unjoinable,
empty PIN joining the empty bucket, missing it
without partId); truthy malformed `123`/`["c1"]`/
`True`/`1.5` literal joins dismantled on both
branches, falsy `0`/`False`/`[]`/`{}` branch split
dismantled, each counted once converging to the
unset shape; fallback creates no bucket (malformed
parentId gives an empty-id PIN no number and an
empty-id COMPONENT no designator); single key (Pin
Number double-store counts once, two records count
2); same-record gates do not gate the count
(malformed key counts both keys, `value: None`,
no-partId `attrs`-fallback join dismantled, non-pin
key, `value: None` shadow bucket gone, `Symbol`
partId link still stored); duplicates (malformed
never overwrites legal on either branch, truthy or
falsy; legal last-write wins; two malformed count 2);
no docType gate (SCHEMATIC/SYMBOL/PCB/`""` heads,
before any DOCHEAD); real-fixture mutation (all 233
ATTR parentIds to `123` -> count 233, matched 0;
identical to `None`/`""` mutation modulo the counter;
same file as both params counts 233 once, PCB-side
parentId still undisclosed); cli clean has no key,
dirty counts 233.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 31 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: the check2 malformed key
surfaces through coverage dynamic keys, not the cli
check3 whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list
  parentId and a legal string id literally equal to
  the coerced text (`"123"`, `"['c1']"`, `"0"`) loses
  that designator or pin-number join; matching and
  findings may change with it. The counter names the
  exporter bug; the fix is string parentIds.
- The counter does not split truthy from falsy or
  `attrs` from `pin_attrs` consumption; one count per
  ATTR record either way, including records whose
  key/value/partId gates would have stored nothing —
  parentId is read for every ATTR, so it is disclosed
  for every ATTR.
- The PCB-side ATTR `parentId` in
  `_load_pcb_components` still coerces silently (QD
  below); the same dirty file passed as both params
  counts only the schematic side.

## Next (QD proposal)

Queue H step 49: check2 PCB ATTR `parentId` counted
disclosure — the smallest substantive next
silent-coercion site, and the exact mirror of QC on
the other loader: `src/geotruth/check2.py` lines
794-796 at `2f3d404`, `parent = body.get("parentId")`
then `attrs.setdefault(str(parent), {})[key] = value`
behind the same truthy gate (`parent and key and
value is not None`), joining PCB COMPONENT id
(Designator/DeviceName) — the join half QA left
open. Truthy malformed parentId (`123`, `["c1"]`)
coerces to its literal and can fabricate a join
against a legal PCB COMPONENT id `"123"` / `"['c1']"`;
falsy malformed (`0`/`False`/`[]`) is gated out of
`attrs` silently, and legal `""` likewise never
stores, so there is no live empty bucket on this
side. Audit needs synthetic proof first (legal
verbatim incl. spaced and `""`; missing/`None`;
`123` vs legal `"123"` component id; `["c1"]`;
`0`/`False`/`[]` gated out; same-record consumption
— key/value gates, DeviceName vs Designator
consequences, overwrite of a legal same-literal
link), unset semantics, and a fallback argued against
QC: skip storing (`None`, unset shape) vs `""`
(here `""` is also gated out by the truthy gate, so
both store nothing — the choice is which unset shape
to converge to, and whether the helper is shared
with QC under a `pcb_` stats key per the PS split
precedent, `malformed_check2_pcb_attr_parent_id_inputs`).
Deferred beyond QD: schematic `partId` coercions
(PIN/COMPONENT/ATTR sites and the Symbol-lookup
`str(a.get("Symbol"))` half left by PZ, lines
653-721 at `2f3d404`); check2 `float(x/y)` raises
instead of coercing (crash-hardening, not silent
disclosure).
