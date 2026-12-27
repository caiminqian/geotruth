# Round QB Report

Queue H step 47: check2 schematic COMPONENT/PIN head
`id` counted disclosure. Baseline `207ea38`, code
commit `cf6f366`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. Zero-case
captured before editing and re-verified after.
Hand-finished to the QA proposal spec after the
opencode QB run died silently with no edits.

## Audit: the two read sites and both join halves

Two read sites in scope, in `src/geotruth/check2.py`
`_load_schematic` (lines 512/519 at `6886f39`), both
`str(rec.head.get("id") or "")`, no body fallback:

- PIN id joins pin ATTR `parentId` via
  `pin_attrs[(partId, parentId)]`, falling back to
  `attrs[pin_id]`. The record is kept in `raw_pins`
  gated on x/y/partId, not id.
- COMPONENT id joins ATTR `parentId` via `attrs`
  (Designator/Symbol/Global Net Name). The record is
  kept in `raw_components` gated on x/y/partId, not
  id, and instantiated after the read loop.

Old coercion, proven synthetically before editing on
minimal schematics (COMPONENT partId `M.1` +
Designator ATTR + PIN partId `M.1` + Pin Number ATTR
with partId; joined state is designator `R1`, model
`M`, pin `p1/1`):

- Legal `"c1"`/`"p1"` verbatim, no strip: `" c1 "` /
  `" p1 "` join only spaced parentId.
- Head missing, explicit `None`, and `""` all gave
  `""` and the record was still kept, for both kinds:
  COMPONENT instantiated with designator `None`, model
  from the partId fallback, pins still attached by
  partId; PIN kept with number `None`. A legal body
  `id` did not rescue either kind and a malformed
  body `id` was unread (no body fallback exists to
  preserve, unlike QA).
- Empty-id join asymmetry per kind: an empty
  COMPONENT id could not join anything, because the
  ATTR branch stores `attrs` only under a truthy
  `parentId`, so `attrs` never has a `""` key (empty
  parentId Designator missed). An empty PIN id could
  join: `pin_attrs` accepts `parentId == ""` (only
  `is not None` is checked, partId required), so Pin
  Number under empty parentId attached, and two
  empty-id pins of the same part shared that bucket.
  Without partId on the ATTR, the `attrs` fallback
  missed as for COMPONENT.
- Truthy malformed coerced to its literal and
  fabricated either join against a legal string:
  COMPONENT head `123` / `["c1"]` / `True` / `1.5`
  against parentId `"123"` / `"['c1']"` / `"True"` /
  `"1.5"` joined; PIN head `123` / `["p1"]` against
  parentId `"123"` / `"['p1']"` joined.
- Falsy malformed `0`/`False`/`[]`/`{}` collapsed to
  `""` for both kinds: COMPONENT exactly as legal
  empty; PIN exactly as legal empty, including
  joining the empty-parentId pin bucket.
- Same-record field consumption: empty-id records
  still consumed rotation (PIN and COMPONENT) and
  mirror (COMPONENT) — malformed values counted —
  opposite of QA, where dropped records consumed
  nothing. Records failing the x/y/partId gate never
  had their id read at all.
- Duplicates: two legal `"c1"` COMPONENTs both
  instantiated and both joined; nothing overwrites.

Fixture distribution (`tests/fixtures/demo/
P1.esch2`): 6 COMPONENT and 6 PIN records, every
head id a legal JSON string, no body `id` anywhere;
5 COMPONENT and all 6 PIN pass the x/y/partId gate
(1 COMPONENT has no partId/x/y). No unset or
malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

New `_schematic_record_id` helper mirroring PR/QA,
with two separate dynamic keys
`malformed_check2_component_id_inputs` /
`malformed_check2_pin_id_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Separate keys because the
records, join halves (Designator/Symbol/net-name
attrs vs pin-number/name attrs) and consequences
differ; no `pcb_` prefix, following PR's unprefixed
schematic ATTR key against PS's `pcb_` key, which
keeps them distinct from QA's
`malformed_check2_pcb_component_id_inputs` /
`malformed_check2_pcb_pad_id_inputs`.

- Legal = string returned verbatim, no strip added.
- Unset: head missing, explicit `None`, and `""` are
  the same unset, uncounted, result `""`. This
  preserves the `or` unification. No body fallback is
  invented: body `id` stays unread in all cases, so
  a legal body id does not rescue and a malformed
  body id never counts.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict): counted
  once per consumed record, fallback `""`, never
  guessed. Present-malformed is not unset: treating
  `0`/`False` as unset was the `or` artifact being
  removed, even though the fallback value coincides.

Counting scope is per gate-passing COMPONENT/PIN
record at read time: the id is read inside the
x/y/partId gate, so gate-failing records (the
fixture's partId-less COMPONENT shape) are not
counted — the record is not consumed at all. The
loader has no docType gate, so gate-passing records
under any DOCHEAD, or before any, count. Duplicates
count per record and all are retained.

Fallback `""` converges with legal empty and the
record is retained — the opposite gate shape from
QA, argued per kind:

- COMPONENT `""` is instantiated exactly as legal
  empty today: pins attach by partId, rotation/mirror
  are consumed, model falls back to the partId path.
  No phantom join is created, because `attrs` can
  never hold a `""` key (empty parentId is gated
  out), so designator/Symbol/net-name stay unjoined.
  Dropping the record instead would change legal
  empty behavior and lose the instance and its pins.
- PIN `""` is retained exactly as legal empty: it
  attaches to its part's instances and can join the
  empty-parentId `pin_attrs` bucket, sharing it with
  other empty-id pins of the same part. That bucket
  is pre-existing legal-empty behavior (and falsy
  malformed already landed there); dropping the pin
  would change legal behavior and lose pin geometry.

## Join direction and fallback reasoning

- Dismantling a fabricated literal join (COMPONENT
  head `123` vs legal `"123"`, PIN head `123` vs
  legal `"123"`) loses the designator (component no
  longer matches its PCB counterpart, matched count
  falls) or the pin number/name (number-set findings
  may change). That is the disclosed cost of removing
  a coercion-fabricated join; the counter names the
  exporter bug and the fix is string ids at export.
- A truthy-malformed PIN additionally converges into
  the empty-parentId bucket if such an ATTR exists,
  gaining a number/name the literal join did not
  give it. This is convergence to the legal-empty
  shape, disclosed by the counter; the alternative
  (dropping the pin) was rejected above. COMPONENT
  has no such bucket, so no symmetric gain exists.
- Falsy malformed keeps its exact old outcome (`""`,
  retained, same joins) and only gains the counter.
- Legal, missing, `None` and empty ids are
  byte-for-byte unchanged, verbatim spacing included.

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

New `test_malformed_check2_schematic_component_pin_id_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 29 -> 30), pinning on the minimal
schematics above: legal `"c1"`/`"p1"` and spaced ids
verbatim (spaced joins only spaced parentId);
missing/`None`/`""` unset uncounted with records
retained, legal body id no rescue, malformed body
id unread, empty COMPONENT unjoinable vs empty PIN
joining the empty-parentId bucket (and missing it
without partId on the ATTR); present-malformed
`123`/`["c1"]`/`True`/`1.5`/`0`/`False`/`[]`/`{}`
each counted once on its own key converging to the
legal-empty shape, literal joins dismantled on both
kinds, truthy-malformed PIN landing in the
empty-parent bucket, both kinds malformed split
1/1; same-record consumption (malformed
rotation/mirror still counted on retained records);
gate-failing records uncounted; no docType gate
(SCHEMATIC/SYMBOL/PCB/`""` heads, before any
DOCHEAD); duplicates retained and counted per
record, malformed never revokes legal, two empty
pins sharing the bucket; real-fixture mutation (6
COMPONENT heads to `123` -> count 5, the gate-failing
record unread, matched 0; 6 PIN heads to `123` ->
count 6; each identical to `None`/`""` mutation
modulo the counter; malformed body id under legal
heads uncounted and identical; both dirty 5/6, same
file as both params 5/6 plus QA's pcb component key
6 from the ungated PCB loader, PIN unconsumed
there); cli clean has no key, dirty counts 5/6.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 30 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: check2 malformed keys surface
through coverage dynamic keys, not the cli check3
whitelist.

## Caveats

- A schematic whose exporter wrote a numeric/list id
  and a legal string parentId literally equal to the
  coerced text (`"123"`, `"['c1']"`) loses that
  designator or pin-number join; matching and
  findings may change with it. The counter names the
  exporter bug; the fix is string ids.
- A truthy-malformed PIN converges to `""` and may
  pick up an empty-parentId Pin Number/Name bucket
  shared with legal empty-id pins; the counter is
  the disclosure, the bucket is pre-existing
  legal-empty behavior.
- Gate-failing COMPONENT/PIN records (no x/y/partId)
  never have their id read, so a malformed id there
  stays silent; the record contributes nothing either
  way.
- The counters do not split truthy from falsy; one
  count per consumed record either way. Body `id` is
  never read, so its malformed forms stay silent by
  design.

## Next (QC proposal)

Queue H step 48: check2 schematic ATTR `parentId`
counted disclosure — the smallest substantive next
silent-coercion site, and the other join half of
both QB sites: `src/geotruth/check2.py` lines 569
and 580 at `cf6f366`, `attrs.setdefault(str(parent),
...)` behind a truthy gate (`if parent and key and
value is not None`) and `pin_attrs.setdefault(
(str(partId), str(parent)), ...)` behind
`parent is not None`. Truthy malformed parentId
(`123`, `["c1"]`) coerces to its literal and can
fabricate a join against a legal COMPONENT/PIN id
`"123"` / `"['c1']"` — the mirror image of QB;
falsy malformed splits by branch: `0`/`False`/`[]`
never reach `attrs` (truthy gate) but land in
`pin_attrs` buckets `"0"`/`"False"`/`"[]"` that no
legal PIN id was meant to hit, while legal `""`
reaches only `pin_attrs` (the QB empty bucket).
Audit needs synthetic proof first (legal verbatim
incl. spaced and `""`; missing/`None`; `123` vs
legal `"123"` id joins on both branches; `["c1"]`;
`0`/`False`/`[]` branch split; same-record
consumption — key/value/partId gates per branch),
unset semantics, and a fallback decision argued per
branch: skip storing (no bucket) vs `""` (which for
`pin_attrs` is a live bucket empty-id PINs join, so
`""` fallback would fabricate that join; for
`attrs` a `""` key is currently unreachable and
would make empty-id COMPONENTs joinable). One key
or per-branch keys to be justified against the
PR/PS precedent. Deferred beyond QC: schematic
`partId` coercions (PIN/COMPONENT/ATTR sites and
the Symbol-lookup `str(a.get("Symbol"))` half left
by PZ, lines 574-639 at `cf6f366`); check2
`float(x/y)` raises instead of coercing
(crash-hardening, not silent disclosure).
