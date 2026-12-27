# Round QA Report

Queue H step 46: check2 PCB COMPONENT/PAD head/body
`id` counted disclosure. Baseline `a2194ee`, code
commit `6886f39`. No push. Pre-existing modified
reports (ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked
logs untouched; code/tests staged by filename and
staged diff verified before commit. Zero-case
captured before editing and re-verified after.
Hand-finished to the PZ proposal spec.

## Audit: the two read sites and both join halves

Two read sites in scope, in `src/geotruth/check2.py`
`_load_pcb_components` (lines 572/576 at `b211c70`),
both `str(rec.head.get("id") or body.get("id") or "")`:

- COMPONENT keys `components`, joined by ATTR
  `parentId` (`attrs`, Designator/DeviceName) and by
  the PAD_NET component segment (`link[0]` must equal
  the component id for pads to attach). Empty id is
  not stored (`if component_id:`).
- PAD keys `pad_defs`, joined by the PAD_NET pad-id
  segment. Empty id skips the record before center /
  `num` are read (`if not pad_id: continue`).

Old coercion, proven synthetically before editing on
minimal PCB boards (COMPONENT + Designator ATTR +
PAD num `1` + PAD_NET to NET1; joined state is
designator `R1` plus pad `p1/1/NET1`):

- Legal `"c1"`/`"p1"` verbatim, no strip: `" c1 "`
  joins only spaced parentId/link; `" p1 "` joins
  only a spaced PAD_NET segment; `" "` PAD is stored
  but the PAD_NET segment strip gate makes it
  unjoinable.
- Head missing, explicit `None`, and `""` all fell
  back to a legal body id and joined, for both kinds
  (the `or` chain already unified the three unset
  forms, unlike check3 PX where `None` blocked the
  body fallback). Double missing/`None`/`""` gave
  `""`: COMPONENT not stored, PAD skipped, and an
  empty parentId / empty PAD_NET segment could not
  hit anything (no anonymous bucket today).
- Truthy malformed coerced to its literal and
  fabricated either join against a legal string:
  COMPONENT head `123` / `["c1"]` / `True` against
  parentId and link segment `"123"` / `"['c1']"` /
  `"True"` joined; PAD head `123` / `["p1"]` against
  link segment `"123"` / `"['p1']"` joined. Body
  `123` under an unset head likewise. A truthy
  malformed head made the body id unread (head `123`
  + body `"c1"` stored under `"123"`, parent `"c1"`
  missed); a legal head made a malformed body unread.
- Falsy malformed collapsed into the body id: head
  `0`/`False`/`[]`/`{}` with body `"c1"`/`"p1"`
  joined exactly as legal; with body missing it fell
  to `""` and dropped (parent/link `"0"` never hit).
  Body `0` under an empty head likewise dropped.
- Per-kind field consumption: a dropped COMPONENT
  (empty id) never consumed angle/mirror/x/y/
  DeviceName (result loop only sees stored records),
  while a coerced `123` component did (malformed
  angle counted). A skipped PAD never consumed
  center/`num` (malformed num silent), while a
  coerced `123` pad did (malformed num counted);
  a legal pad with non-float center dropped before
  `num` was read.

Fixture distribution (`tests/fixtures/pcb_wired/
PCB2.epcb2`): 2 COMPONENT and 4 PAD records, every
head id a legal JSON string, no body `id` anywhere.
No unset or malformed exporter form to preserve.

## Counting rule, unset semantics, fallback decision

New `_pcb_record_id` helper mirroring check3 PX /
check4 PE/PF, with two separate dynamic keys
`malformed_check2_pcb_component_id_inputs` /
`malformed_check2_pcb_pad_id_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies). Separate keys because the
records, join halves (parentId + PAD_NET component
segment vs PAD_NET pad segment) and consequences
differ, and a shared key would hide which side the
exporter broke; the `pcb_` prefix keeps them distinct
from the schematic COMPONENT/PIN id sites deferred
below, as PS split PCB ATTR key from PR.

- Legal = string returned verbatim, no strip added.
  Legal non-empty head: body id unread, even if
  malformed.
- Unset: head missing, explicit `None`, and `""` are
  the same unset and fall back to body `id`, itself
  judged by the same rule (body missing/`None`/`""`
  unset, uncounted, result `""`). This preserves the
  `or` chain's existing unification instead of
  inventing a PX-style split check2 never had.
- Present-malformed (int incl. `0`, bool incl.
  `False`, float, list incl. `[]`, dict), whether
  head or the consumed body: counted once per
  consumed record, fallback `""`, never guessed.
  A malformed head does not read the body id
  (different namespace, no identity guessing; PX /
  PE/PF precedent), so falsy malformed no longer
  collapses into a legal body id and double
  anomalies never double count. Present-malformed
  is not unset: treating `0`/`False` as unset was
  the `or` artifact being removed.

Counting scope is per COMPONENT/PAD record at read
time in the PCB loader, which has no docType gate
(it does not track the current document): records
under any DOCHEAD, or before any, count. PAD id is
read before the center gate, so a malformed-id pad
with non-float center still counts its id while its
`num` stays unread; duplicates count per record and
a malformed record never overwrites a legal one.

Fallback `""` converges with legal empty at each
site's existing gate, deliberately not check3 PX's
`components[""]` convergence:

- COMPONENT `""` is not stored, exactly as legal
  empty/missing today. Inventing an anonymous bucket
  would create a phantom component that an empty
  parentId ATTR or empty PAD_NET segment could join,
  attaching designator/model/pads and changing legal
  behavior beyond the malformed scope. Same-record
  angle/mirror/x/y/DeviceName stay unconsumed, as
  for legal empty.
- PAD `""` triggers the existing empty-id skip
  before center/`num`, exactly as legal `""` does;
  no anonymous pad bucket (an empty PAD_NET pad
  segment is already gated out by its strip check,
  so a `""` pad could never join anyway).

## Join direction and fallback reasoning

- Dismantling a fabricated literal join (COMPONENT
  head `123` vs legal `"123"`, PAD head `123` vs
  legal PAD_NET segment `"123"`) drops that
  component (designator/model/pads with it, matched
  count falls) or that pad definition (component
  still matches by designator, pad list shrinks).
  That is the disclosed cost of removing a
  coercion-fabricated join; the counter names the
  exporter bug and the fix is string ids at export.
  No geometry verdict is at stake in check2; the
  visible side is matching and pin/pad findings.
- Falsy malformed head with a legal body id, which
  previously joined silently, now drops and counts:
  the exporter wrote a present non-string identity,
  and guessing that the body id was meant would
  preserve exactly the silent collapse being
  disclosed. Unset head (missing/`None`/`""`) with
  a legal body id still joins, uncounted.
- Legal, missing, `None` and empty ids are
  byte-for-byte unchanged, verbatim spacing included.

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`, no
malformed key in either output — byte-identical:

- cli `check2('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 2159
  bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- `check_pin_mapping(same pair, references=[])`:
  2645 bytes, sha256
  `5e43bf9833726175bf4bba29c070a728d5bb36e1d364cf38439633b530fd83bc`.

## Tests

New `test_malformed_check2_pcb_component_pad_id_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 28 -> 29), pinning on the minimal
boards above: legal `"c1"`/`"p1"` and spaced ids
verbatim (spaced joins only spaced keys, `" "` pad
unjoinable); head missing/`None`/`""` -> legal body
id joins, body missing/`None`/`""` unset uncounted
with empty parentId/link hitting nothing;
present-malformed `123`/`["c1"]`/`True`/`1.5`/`0`/
`False`/`[]`/`{}` head each counted once on its own
key with legal body unread, literal joins dismantled
on both halves; malformed body counted only when
head unset, legal head malformed body unread, double
malformed counted once, both kinds malformed split
1/1; same-record consumption (malformed COMPONENT
angle unread vs legal control counted, malformed PAD
num unread, bad-center pad id counted / num unread
vs legal-id control); no docType gate (PCB/
FOOTPRINT/SYMBOL/`""` heads, before any DOCHEAD);
duplicates per record, malformed never overwrites
legal, legal after malformed joins, two malformed
count 2; real-fixture mutation (2 COMPONENT heads
to `123` -> count 2, matched 0; 4 PAD heads to `123`
-> count 4, matched 2 with empty pad lists; each
identical to `None`/`""` mutation modulo the counter;
malformed body id under legal heads uncounted and
identical; both dirty 2/4, same file as both params
2/4 once); cli clean has no key, dirty counts 2/4.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 29 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: check2 malformed keys surface
through coverage dynamic keys, not the cli check3
whitelist.

## Caveats

- A board whose exporter wrote a numeric/list id and
  a legal string parentId/PAD_NET segment literally
  equal to the coerced text (`"123"`, `"['c1']"`)
  loses that component/pad join; matching and
  findings may change with it. The counter names the
  exporter bug; the fix is string ids.
- A falsy malformed head (`0`/`False`/`[]`) with a
  legal body id previously joined and now drops:
  present-malformed is counted, not treated as unset.
  Only missing/`None`/`""` heads reach the body id.
- The counters do not split head from consumed-body
  malformed, nor truthy from falsy; one count per
  record either way.
- Schematic-side ids are untouched this round: a
  malformed schematic COMPONENT/PIN head id still
  coerces silently (QB proposal below).

## Next (QB proposal)

Queue H step 47: check2 schematic COMPONENT/PIN head
`id` counted disclosure — the smallest substantive
next silent-coercion pair, mirroring QA in check2's
own schematic loader: `src/geotruth/check2.py` lines
512/519 at `6886f39`, `str(rec.head.get("id") or "")`
for PIN (joined by pin ATTR `parentId` via
`pin_attrs[(partId, parentId)]`, falling back to
`attrs[pin_id]`) and COMPONENT (joined by ATTR
`parentId` for Designator/Symbol/Global Net Name).
No body fallback here: falsy malformed collapses to
`""` while truthy malformed coerces to its literal
and can fabricate either join against a legal string
parentId; empty-id records are still kept (raw lists
gated on x/y/partId, not id), so fallback `""`
converges rather than skips — the opposite gate
shape from QA, to be argued per kind. Audit needs
synthetic proof first (legal verbatim; missing/
`None`/empty; `123` vs legal `"123"` parentId joins
on both kinds; `["c1"]`; `0`/`False` collapse;
empty-id record retention and same-record field
consumption per kind), unset semantics,
present-malformed fallback with separate keys
justified (and distinct from QA's `pcb_` keys), and
zero-case byte-identity. Deferred beyond QB:
schematic `partId`/`parentId` `str(...)` coercions
and the `str(a.get("Symbol"))` lookup half left by
PZ (lines 496-560 at `6886f39`); check2 `float(x/y)`
raises instead of coercing (crash-hardening, not
silent disclosure).
