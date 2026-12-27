# Round PZ Report

Queue H step 45: check2 DOCHEAD `uuid` via `_as_text`
counted disclosure. Baseline `5cda7e1`, code commit
`b211c70`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. Zero-case captured
before editing and re-verified after. (The dispatched
opencode died silently with no edits; this round was
hand-finished to the PY proposal spec.)

## Audit: two read sites, only one consumed

Two read sites in scope, in `src/geotruth/check2.py`
(lines 368/506 at `9a22dbe`), both
`current_doc_uuid = _as_text(body.get("uuid"))`,
where `_as_text` coerces non-strings with `str()`,
strips, maps empty to `None`, and swallows bool to
`None`.

- Schematic loader (`_load_schematic`): the uuid is
  the `symbol_models_by_doc` bucket key. A
  `key="Symbol"` ATTR stores its model value under
  the current doc uuid; a component's model lookup
  is `symbol_models_by_doc.get(str(a.get("Symbol")))`
  (join side not stripped), falling back to
  `symbol_models[part_id]`, then the partId-derived
  model. The schematic loader never reads `docType`:
  every DOCHEAD sets the current uuid, any doc kind.
- PCB loader (`_load_pcb_components`): the assignment
  was a dead store. `current_doc_uuid` was never read
  anywhere in that loader (no bucket, no join, not
  even initialized before the loop). A malformed PCB
  uuid had exactly zero consequence.

Old coercion, proven synthetically before editing on
minimal schematic boards (DOCHEAD + Symbol ATTR
partId `OTHER.1` value `MODELX` + component partId
`PART.1` whose Symbol attr is the join key, so
`MODELX` resolves only through the by-doc bucket and
`PART` is the partId fallback):

- Legal `"u1"` / join `"u1"` -> `MODELX`. Legal
  `" u1 "` is stripped to bucket `"u1"`: join `"u1"`
  -> `MODELX`, join `" u1 "` -> `PART`; legal `"u1"`
  with join `" u1 "` -> `PART` (strip asymmetry on
  the bucket side only).
- Missing, explicit `None`, `""` and `"   "` all ->
  `None`, no bucket, `PART` for every join key
  including `"None"`/`""`. Unlike the head-id rounds,
  `_as_text` already unified missing vs `None`.
- Malformed `123` against legal join `"123"` ->
  `MODELX`: the coercion fabricated the doc-to-model
  join. `["u1"]` vs `"['u1']"`, `0` vs `"0"`, `1.5`
  vs `"1.5"`, `[]` vs `"[]"`, `{}` vs `"{}"` likewise
  (falsy `0`/`[]`/`{}` do not collapse; `_as_text`
  has no `or ""`).
- Bool is the exception: `False`/`True` were
  silently swallowed to `None` by `_as_text` (join
  `"False"`/`"True"` -> `PART`), undisclosed, the
  same swallow Round PH found for PAD `num`.
- No docType gating: SYMBOL/FOOTPRINT/SCH_PAGE/PCB/
  `""` heads all set the bucket key identically.
  A Symbol ATTR before any DOCHEAD stored no bucket.

Fixture distribution: `tests/fixtures/demo/P1.esch2`
has 14 DOCHEAD records (SYMBOL 5, DEVICE 5,
FOOTPRINT 2, BLOB 1, SCH_PAGE 1), every uuid a legal
string; `tests/fixtures/pcb_wired/PCB2.epcb2` has 7
(SYMBOL 2, FOOTPRINT 2, DEVICE 2, PCB 1), likewise.
No unset or malformed exporter form to preserve.
Mutating all 14 schematic uuids to `123` under the
old code left matched D1/R1 models unchanged (they
resolve via `symbol_models[part_id]`), but the three
unmatched net-label instances' models did resolve
through the by-doc bucket (`3faece34a69a1152`,
`Power-5V`, `Ground-GND`) and fell back to the
last-written `symbol_models[part_id]` value
(`Ground-GND` three times) once the bucket key was
gone. That exact change is pinned in the test.

## Counting rule, unset semantics, fallback decision

New `_doc_uuid` helper in check2 mirroring Round PH
(`_pad_num`), with one dynamic key
`malformed_check2_doc_uuid_inputs` (nonzero only,
surfaced through `check_pin_mapping` coverage; cli
`check2` is a passthrough, so no cli whitelist or
zero-init entry applies — the key is lazily created
like the PAD num / ATTR key keys). One key, not
shared-vs-per-loader split: only the schematic
loader consumes uuid. Counting the PCB side would
disclose a value nothing reads, breaking the
per-consumed-record scope (check3 PU precedent:
non-FOOTPRINT docs do not read uuid and do not
count). The PCB dead store is deleted instead, with
a comment; a malformed PCB uuid stays consequence-
free and uncounted, exactly as today. The same file
passed as both parameters therefore counts once,
not twice.

- Legal = string through `_as_text` as today: strip
  kept, empty/whitespace-only -> `None`. Keeping
  strip preserves legal behavior; switching to
  verbatim would break `" u1 "`-uuid / `"u1"`-join
  boards and newly join `" u1 "`/`" u1 "`, a legal-
  behavior change beyond the malformed scope. The
  join-side no-strip asymmetry is pinned, not fixed
  here (the `str(a.get("Symbol"))` lookup is a
  separate deferred site, below).
- Unset: missing and explicit `None` are the same
  unset, fallback `None`, uncounted — already true
  under `_as_text`, now explicit.
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict):
  counted once per DOCHEAD record, fallback `None`
  (no bucket), never guessed. An unnamed `""` bucket
  was rejected: it would converge every malformed
  doc under `""`, where a component with empty
  Symbol attr could hit it and fabricate a join;
  `None` is join-safe and identical to unset, with
  the Symbol ATTR still writing the partId path.

Counting scope is per DOCHEAD record in the
schematic loader, at read time: the uuid is consumed
as current-doc state at the head, so it counts even
if no Symbol ATTR follows or its value is
missing/`None`/empty, and under any docType (the
loader has no docType gate to respect; adding one
would change legal bucketing). This matches check3
PU counting FOOTPRINT heads whether or not PADs
follow. Duplicates count per record, state is
last-write-wins (a malformed head before the Symbol
ATTR overwrites a legal head and no bucket is
stored), and an already-stored legal bucket is not
revoked by a later malformed head.

## Join direction and fallback reasoning

- Dismantling a fabricated literal join (uuid `123`
  vs Symbol attr `"123"`) drops the by-doc model for
  that component; the model falls back to
  `symbol_models[part_id]` or the partId-derived
  name, which can change reference-table matching
  downstream. That is the disclosed cost of removing
  a coercion-fabricated join; the counter names the
  exporter bug and the fix is string uuids at export.
  No geometry is at stake in check2; the visible side
  is the model name and any NO_REFERENCE / function
  findings that follow from it.
- Bool uuids (`False`/`True`) behave exactly as
  before (no bucket) but are now counted instead of
  silently swallowed.
- Legal, missing, `None` and empty uuids are
  byte-for-byte unchanged, strip asymmetry included.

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

New `test_malformed_check2_doc_uuid_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 27 -> 28), pinning on the minimal
boards above: legal `"u1"` join, strip asymmetry
both ways, empty/whitespace unset; missing/`None`
unset uncounted for joins `"u1"`/`"None"`/`""`;
present-malformed `123`/`0`/`True`/`False`/`1.5`/
`["u1"]`/`[]`/`{}` counted once, literal joins
dismantled, no other stats key; no docType gate
(SYMBOL/FOOTPRINT/SCH_PAGE/PCB/`""` legal joins and
malformed counts); counting at read (Symbol value
`None`/`""`/`"   "`, lone malformed DOCHEAD);
duplicates (legal-then-malformed before Symbol ATTR
stores no bucket, stored legal bucket survives later
malformed head, malformed-then-legal joins, two
malformed count 2, Symbol ATTR before any DOCHEAD);
partId path rescue under malformed uuid; PCB loader
legal/malformed/`None` uuid identical and uncounted;
real-fixture mutation (14 schematic uuids to `123`
-> exact count 14, matched models unchanged,
unmatched models pinned to the exact fallback list,
`None`/`""` mutation uncounted and otherwise
identical; 7 PCB uuids to `123` -> no key, output
identical; both dirty and same-file-both-params ->
14 once); cli clean has no key, dirty counts 14.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 28 passed,
`test_check3.py` 51 passed, `test_check4.py` 42
passed. No cli change: check2 malformed keys surface
through coverage dynamic keys, not the cli check3
whitelist.

## Caveats

- A board whose exporter wrote a numeric/list uuid
  and a legal string Symbol attr literally equal to
  the coerced text (`"123"`, `"['u1']"`, `"0"`)
  loses the by-doc model; reference matching may
  change with it. The counter names the exporter
  bug; the fix is string uuids.
- The counter does not split doc kinds (the loader
  reads no docType) nor truthy from falsy malformed,
  and a malformed head counts even if its document
  never stores a Symbol model — the uuid was still
  consumed as current-doc state.
- PCB-file uuids remain entirely unread: a malformed
  uuid that appears only in the PCB file is not
  disclosed by check2 (check3 PU covers FOOTPRINT
  uuids in the PCB file when check3 runs).
- Legal string uuids keep today's strip behavior and
  the join side keeps its no-strip `str()` lookup;
  only non-string coercion and the bool swallow are
  removed.

## Next (QA proposal)

Queue H step 46: check2 PCB COMPONENT/PAD head/body
`id` counted disclosure — the smallest substantive
next silent-coercion pair, mirroring check3 PX /
check4 PE/PF in check2's own loader:
`src/geotruth/check2.py` lines 572/576 at `b211c70`,
`str(rec.head.get("id") or body.get("id") or "")` for
COMPONENT (keys `components`, joined by ATTR
`parentId` and the PAD_NET component segment) and
PAD (keys `pad_defs`, joined by the PAD_NET pad-id
segment; empty id skips the record). The `or` chain
makes falsy malformed (`0`/`False`/`[]`) collapse
into the body id while truthy malformed coerces to
its literal and can fabricate either join against a
legal string segment. Audit needs synthetic proof
first (legal verbatim; head missing/`None`/empty vs
body fallback; `123` vs legal `"123"` joins on both
halves; `["c1"]`; `0`/`False` body-fallback
collapse; empty-id skip and same-record field
consumption per kind), unset semantics, present-
malformed fallback (converge vs skip per kind, as PX
decided differently for the two) with separate keys
justified, and zero-case byte-identity. Deferred
beyond QA: schematic-side join keys (COMPONENT/PIN
head id and `partId`/`parentId` `str(...)` coercions
at lines 428-492, incl. the `str(a.get("Symbol"))`
lookup half left by PZ); check2 `float(x/y)` raises
instead of coercing (crash-hardening, not silent
disclosure).
