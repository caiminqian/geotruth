# Round PR Report

Queue H step 37: check2 (schematic) ATTR `key`
counted disclosure. Baseline `803c4df`, code commit
`4dd89d8`. No push. Pre-existing modified reports
(ROUND_EQ/ES/EX/FL/HS/IA/JE) and untracked logs
untouched; code/tests staged by filename and staged
diff verified before commit. (Hand-finished after the
dispatched opencode run died silently with no edits;
HEAD verified unmoved at `803c4df` and the working
tree clean apart from the pre-existing reports/logs
before editing, and the zero-case captured before
editing.)

## Audit: the read site and consumption gating

One read site in scope, in `src/geotruth/check2.py`
`_load_schematic` ATTR branch (line 312 at baseline):
`key = str(body.get("key") or "")`, compared exactly
(no strip/lower, unlike check3 PQ) against `"Symbol"`
(symbol-model linkage into `symbol_models` /
`symbol_models_by_doc`) and `"Pin Number"` /
`"Pin Name"` (pin attribute linkage into `pin_attrs`),
and stored as the `attrs[parent]` dict key, which
downstream lookups read by name (`Designator`,
`Symbol`, `Global Net Name`, pin keys as fallback).

Proven synthetically before fixing (minimal schematic:
SYMBOL doc, Symbol ATTR parentId sym1 partId PART.1
value MODELX, PIN pin1 with Pin Number/Name ATTRs,
COMPONENT comp1 partId PART.1, Designator R1):
legal `"Symbol"` -> model MODELX; legal
`" Symbol "`/`"symbol"`/`""` and unset `None` ->
model falls back to `PART` (partId stem); malformed
`123`/`["Symbol"]`/`0`/`False`/`[]`/`True`/`1.5`/
`{"k": "Symbol"}` -> same `PART` fallback, with no
counter in any case. Truthy malformed coerced
silently (`123` -> `"123"`, `["Symbol"]` ->
`"['Symbol']"`) and never matched, so the linkage
was silently dropped; falsy malformed fell to `""`
via `or`, equally silent. Malformed pin keys
likewise dropped pin number/name to `None`. No JSON
non-string coerces into `Symbol`/`Pin Number`/
`Pin Name` (or any downstream lookup name), so
malformed can only subtract linkage, never fabricate
it; dirty-case output is therefore unchanged by the
fix — disclosure only. Rounds PL-PQ are the direct
precedents and their semantics are mirrored.

Fixture verified: schematic `P1.esch2` has 233 ATTR
records (SYMBOL 67, FOOTPRINT 6, SCH_PAGE 160), of
which 42 have `key=None` (unset) and the rest legal
strings, including 10 `Symbol`, 6 `Pin Number`,
6 `Pin Name`.

Consumption gating, in read order:

- ATTR records are consumed in every doc type — the
  schematic loader tracks only the DOCHEAD `uuid`,
  never gates on `docType`, and consumes ATTR even
  before any DOCHEAD (all pinned: legal `Symbol`
  links under FOOTPRINT/SCH_PAGE/PCB/`""` heads and
  pre-DOCHEAD; malformed counts in each). This is
  the opposite of check3 PQ's PCB-only gate.
- `key` is read before every consumer branch, so no
  branch gate gates the key read: a malformed key
  counts even with missing/empty `parentId`, missing
  `partId`, or missing/`None` `value`.
- The three consumer branches gate differently.
  `attrs` store requires truthy `parentId`, truthy
  key, and `value is not None`. The `Symbol` branch
  requires only `partId is not None` plus a non-empty
  text `value` (no parent needed — pinned). The pin
  branch requires `parentId is not None` and
  `partId is not None` (value may be `None`); a pin
  ATTR without `partId` still reaches the pin via
  the `attrs[pin_id]` fallback when no `pin_attrs`
  entry exists.
- The `""` fallback never enters `attrs` (the store
  branch requires a truthy key), so a malformed
  record cannot overwrite a legal same-name
  attribute; pinned for `Designator`, `Pin Number`
  and `Symbol` (legal-then-malformed keeps the legal
  value, count 1). Duplicates count per record;
  linkage is last-wins, and a malformed record does
  not undo an existing linkage (malformed-then-legal
  links, malformed-twice counts 2 with no linkage).

## Counting rule implemented

New helper `_attr_key(value, stats)` in check2, used
by the one read site, following the established
`malformed_*_inputs` pattern:

- Legal = string, returned verbatim (existing exact
  compares unchanged, so `" Symbol "` still does not
  link and `"Symbol"` still does).
- `None`/missing = unset, fallback `""` (no linkage,
  no `attrs` entry), uncounted — exactly today's
  outcome (42 such records in the fixture).
- Present-malformed (int incl. `0`, bool incl.
  `False`/`True`, float, list incl. `[]`, dict) =
  counted once per consumed ATTR record on the
  dynamic key `malformed_check2_attr_key_inputs`,
  fallback `""`, never guessed. Because no malformed
  value could ever coerce into a compared or
  looked-up name, the fallback preserves dirty-case
  output bit for bit (the only internal difference
  is the absence of a coerced `"123"`-style `attrs`
  entry that nothing ever looked up).
- Surfaced via `check_pin_mapping` coverage stats
  (lazy-created dynamic key, the
  `malformed_check2_pad_num_inputs` precedent),
  nonzero only. The schematic file is loaded once,
  so no double count; pinned by test (fixture
  mutation counts exactly 233 via both
  `check_pin_mapping` and cli `check2`).

## Zero-case

Captured before editing and re-verified after,
relative paths from repo root,
`json.dumps(sort_keys=True, ensure_ascii=False)`,
no malformed key in any output — byte-identical:

- cli `check2('tests/fixtures/demo/P1.esch2',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 2159
  bytes, sha256
  `ec26bbc66d5d85941b4c1269e56897ef2b51eda091aba7f9cbe3dc2c5bb39753`.
- Same via `check_pin_mapping(..., references=[])`:
  2645 bytes, sha256
  `5e43bf9833726175bf4bba29c070a728d5bb36e1d364cf38439633b530fd83bc`.
- `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`: 5233
  bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  (matches the prior-round value exactly).

## Tests

New `test_malformed_check2_attr_key_counted_not_guessed`
in `tests/test_check2.py` (registered in the plain
runner; count 25 -> 26), pinning on the minimal
schematic above: legal `Symbol` links and is
uncounted; other legal strings `" Symbol "`/
`symbol`/`SymbolX`/`""`/`Designator` verbatim no
linkage, uncounted; missing/`None` unset uncounted
with shape identical to the `""` case;
present-malformed `123/0/True/False/1.5/["Symbol"]/
[]/{"k": "Symbol"}` as Symbol key and
`123/["Pin Number"]/0/False/[]` as pin-number key
(plus malformed pin-name, and both pin keys
malformed counting 2), each counted once with the
linkage dropped and the rest unchanged; consumer
gates do not gate counting (missing/empty parent,
missing partId, missing/`None` value still count),
while legal-side gates are pinned (Symbol links
without parent, not without partId/value; pin ATTR
without partId reaches the pin via the `attrs`
fallback); doc-type non-gating (FOOTPRINT/SCH_PAGE/
PCB/`""` heads and pre-DOCHEAD: legal links,
malformed counts); duplicates count per record
(legal+malformed and malformed+legal: count 1,
linkage present; malformed+malformed: count 2, none;
legal MODELX then legal MODEL2: last-wins);
attrs-overwrite pin (malformed after legal
`Designator`/`Pin Number`/`Symbol` overwrites
nothing, counts per record); real-fixture mutation
(all 233 ATTR `key` = `123` -> count exactly 233,
output identical to the `key=None` and `key=""`
mutations modulo counter and path, both uncounted);
cli clean has no key, dirty counts 233 with no
double count.

Plain runner (`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify
PYTHONPATH=src python3 tests/xxx.py`, no pytest),
all RC=0: `test_check2.py` 26 passed,
`test_check3.py` 45 passed, `test_check4.py` 42
passed.

## Caveats

- Disclosure only: a board whose exporter wrote
  numeric/list ATTR keys still loses those
  symbol-model and pin linkages (model falls back
  to the partId stem, pin number/name to `None`),
  now counted instead of silent. Guessing a key
  name from a malformed value would risk
  fabricating a linkage.
- The counter does not split by which linkage was
  lost; a malformed key carries no reliable signal
  of the intended attribute name, and non-linkage
  attributes are equally invisible either way.
- Scope is the schematic loader only, per this
  round's task. The PCB-side loader has its own
  ATTR `key` read (`_load_pcb_components`, lines
  498-499 at `4dd89d8`) that still coerces silently
  and is NOT covered by
  `malformed_check2_attr_key_inputs`; a malformed
  key in the PCB file remains undisclosed until the
  PS round below. The module docstring states this
  scope explicitly.
- Remaining `str(... or "")` / silent-coercion
  sites in the check2/check3 loaders (grep after
  this round, line numbers at `4dd89d8`): check2
  PCB-side ATTR `key` (498-499), pin-attr join keys
  `str(partId)`/`str(parentId)` (373), PIN/COMPONENT
  head `id` (378/385), component `partId` (417),
  PCB COMPONENT/PAD `id` (502/506); check3 PAD
  `plated` `bool(body.get("plated", True))` (2161)
  plus the join-key and label sites listed in
  ROUND_PQ_REPORT.md. The detail-dict sites read
  internally generated findings, not source records,
  and are not disclosure candidates.

## Next (PS proposal)

Queue H step 38: check2 PCB-side ATTR `key` counted
disclosure — the smallest substantive remaining
site, found by this round's audit
(`src/geotruth/check2.py` lines 498-499 at
`4dd89d8`, `_load_pcb_components`:
`if parent and body.get("key") and
body.get("value") is not None:
attrs[str(parent)][str(body["key"])] = value`).
The coerced key is the `attrs` dict key downstream
lookups read as `Designator` (schematic/PCB pairing)
and `DeviceName` (PCB model); a malformed truthy key
coerces silently (`123` -> `"123"`,
`["Designator"]` -> `"['Designator']"`) and never
matches, so the designator/model linkage is silently
dropped, uncounted, while falsy malformed
(`0`/`False`/`[]`) is skipped by the truthiness gate,
equally silent. No JSON non-string coerces into
`Designator`/`DeviceName`, so malformed can only
subtract linkage, never fabricate it —
disclosure-only, mirroring PL-PR. Audit points for
that round: the gate reads `key` for truthiness
before coercing, so counting falsy malformed (per
the PL-PQ rule) requires reading the key before the
parent/value gates and deciding whether those gates
gate counting (this round's schematic site counts
regardless; the PCB site's current read order
differs); whether to reuse
`malformed_check2_attr_key_inputs` (schematic and
PCB files then both contribute, and passing the same
file as both arguments would count each record
twice — once per loader consumption, to be pinned
either way) or split a PCB-specific key; and the
`""` fallback must be pinned against the
`Designator`/`DeviceName` lookups so a malformed
record cannot overwrite a legal same-name attribute.
Alternatives considered and deferred: check3 PAD
`plated` (2161) is substantive (`"false"` -> `True`
fabricates a plated through-hole, `None` -> `False`
today) but its unset/fallback semantics change
geometry and need their own audit, like the join
keys (`partId`/`parentId`/head `id` sites above),
where a strict `""` fallback changes join semantics.
