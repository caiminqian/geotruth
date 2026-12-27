# Round PD Report

Queue H seed step 23: check4 LAYER head-id
layer part `parts[1]` counted disclosure.
Baseline `c45a305`, code commit `7eaf12b`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by name, staged diff
verified before commit. (Hand-finished after the
dispatched opencode run died silently ~44s in with
no edits, HEAD still at baseline.)

## Audit: where the layer part is consumed

One read site in `src/geotruth/check4.py`, previously
`str(parts[1]) if len(parts) >= 2 else ""` in the
`LAYER` branch of `load_pcb`, where
`parts = _json_id(rec.head.get("id"))` parses the
head id as a JSON list. The value was passed as both
`unset` and `fallback` to `_layer_id` for the body
`layerId`, so it is the layer id exactly when the
body `layerId` is unset (`None`/missing) or malformed
(fallback), and unused when the body `layerId` is
legal. The resolved id is the `layers` dict key
(`layers[layer_id] = {layerType, layerName}`, stored
only when non-empty, last write wins), which feeds
copper-layer classification and Gerber layer mapping.
The `LAYER` branch has no `doc_type` gate
(pre-existing semantics, unchanged): records in
non-PCB docs and before any `DOCHEAD` are consumed
the same way. Extra head-id parts beyond 2 still
consume `parts[1]`.

Fixture census (169 LAYER records, all int head
parts): 109 in FOOTPRINT docs have no body `layerId`
(head part is the sole source, consumed); 60 in the
PCB doc have a legal body `layerId` agreeing with
the head part (head part unused). Legal values are
integers, not strings, so the legal rule follows
`_layer_id` (non-bool int or integral finite float,
normalized `str(int(...))`), not the PA/PB/PC string
rule. `None`/missing part adjudication: unset,
uncounted — uniform with every prior
`malformed_*_inputs` round, and `"None"` was only a
`str()` artifact, not a real layer id.

## Evidence (before fix)

Synthetic LAYER records through `load_pcb`, varying
only `parts[1]` (body `layerId` unset unless noted):

- Legal `1` stored layer `"1"`; legal float `1.0`
  stored a distinct layer `"1.0"`.
- Part `"1"` silently stored layer `"1"` — a legal
  `1` record followed by a `"1"` record had its
  definition overwritten by the string record
  (false-join, no count anywhere).
- Part `True`/`False`/`1.5`/`None`/`["1"]`/
  `{"x": 1}`/`"junk"` each silently `str()`-coerced
  to a distinct layer key `"True"`/`"False"`/`"1.5"`/
  `"None"`/`"['1']"`/`"{'x': 1}"`/`"junk"`.
- Body `layerId` legal `5` with head part `"junk"`
  stored `"5"` (head unused, as designed); body
  `layerId` malformed with head part `"1"` stored
  `"1"` via the fallback (false-join through the
  fallback path; only the body malformation counted,
  on `malformed_check4_layer_id_inputs`).
- Short head id (`["LAYER"]`) and missing head id
  stored nothing; extra parts
  (`["LAYER", "1", "x"]`) still consumed `"1"`;
  non-PCB-doc and pre-`DOCHEAD` records stored
  layers (no doc gate).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates
to `check_production`, so the coverage key flows
through unchanged), mirroring the established pattern:

- New `_layer_head_id` helper: legal rule follows
  `_layer_id` via a shared `_is_legal_layer_id`
  predicate (non-bool int or integral finite float,
  normalized `str(int(...))`, so `1.0` -> `"1"`);
  `None`/missing part = unset, uncounted; any other
  malformed part (string incl. `"1"`, bool, fraction,
  list, dict, NaN/inf) increments
  `malformed_check4_layer_head_id_inputs` and falls
  back to `""`.
- Consumption rule: the branch evaluates the head
  part only when body `layerId` is not legal
  (`_is_legal_layer_id` gate), i.e. exactly when it
  would be taken as `unset`/`fallback`. A legal body
  `layerId` leaves a malformed head part unused and
  uncounted, mirroring the fallback-chain rule for
  COMPONENT angle/rotation. Counted once per
  actually-consumed record (single `load_pcb` pass,
  no double-load/double-count path); duplicates each
  count.
- Key `malformed_check4_layer_head_id_inputs`
  (matches existing `malformed_check4_*` convention),
  carried on `PcbModel`, emitted in `check_production`
  result `coverage` only when nonzero.
- Behavior change beyond disclosure, by design: a
  malformed head part now falls back to `""` and the
  layer is not stored — it no longer false-joins or
  overwrites a real layer definition, and `None`
  stops creating a `"None"` layer. A legal integral
  float part normalizes (`1.0` -> `"1"`, joining the
  int layer instead of a distinct `"1.0"` key), same
  normalization `_layer_id` already applied to body
  values. Double-malformed records: body `layerId`
  malformed + head part malformed counts each once
  and stores nothing; `layerType`/`layerName` are
  read only when the layer is stored, so they stay
  uncounted on a not-stored record and count normally
  when stored via a legal head or legal body id.
  Counted, not guessed back.
- Side fix in the shared predicate: `_layer_id`
  previously ran `math.isfinite(value)` on any
  int/float, which raises `OverflowError` for a huge
  int body `layerId`; `_is_legal_layer_id` checks
  int before float, so arbitrary-size ints are legal
  (as `str(int)` always handled them) and no longer
  crash. No other `_layer_id` behavior change.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_layer_head_id_counted_not_guessed`
in `tests/test_check4.py` (runner count 39 -> 40):

- Base count 0 (169 LAYER, all int head parts;
  layer `"1"` = TOP / Top Layer).
- Fixture mutation, all head parts stringified:
  exactly the 109 consumed (body-unset) records
  count, the 60 body-legal records do not, and
  layer `"1"` still defined from the PCB doc.
  Head part junked only where body `layerId` is
  legal: count 0, `layers` identical to base
  (unconsumed pin on the real fixture).
- Synthetic legal: `1`/`1.0` -> `"1"`, `0`, `-1`,
  huge int stored normalized, uncounted.
  `None`/missing part, short/missing/unparseable
  head id: unset, uncounted, not stored.
- Synthetic malformed (`"1"`, `"junk"`, bool, `1.5`,
  list, dict, NaN, inf): counted once, not stored.
  False-join blocked in both orders (malformed `"1"`
  never overwrites the real layer 1 definition).
- Consumption: legal body `layerId` (int and
  integral float) + malformed head part uncounted,
  stored under body id; malformed body + legal head
  stored under head, body counter 1, head 0;
  malformed body + malformed head both count 1,
  not stored; explicit body `None` + malformed head
  counts head only.
- Duplicates count per consumed record; a
  body-legal twin does not. Extra head-id parts
  still consume. Non-PCB-doc and pre-`DOCHEAD`
  records consumed and counted (no doc gate,
  pre-existing semantics pinned).
- Double-malformed with `layerType`/`layerName`:
  not-stored record leaves them uncounted; stored
  via legal head (body malformed) or legal body
  (head malformed, uncounted) counts each once.
- Coverage key absent on clean input, `109` on the
  stringified fixture; cli `check4` same count.

## Verification

- `python3 tests/test_check4.py`: 40 passed.
- `python3 tests/test_check3.py`: 35 passed.
- `python3 tests/test_check3_dedup.py`: 12 passed.
- Zero case:
  `check_production('tests/fixtures/production',
  'tests/fixtures/pcb_wired/PCB2.epcb2')`,
  `json.dumps(sort_keys=True, ensure_ascii=False)`
  stays 5233 bytes, sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
  no malformed key in coverage. Verified before and
  after the change.

## Caveats

- The LAYER branch still has no `doc_type` gate:
  FOOTPRINT-doc layer definitions accumulate into
  the same `layers` dict as PCB-doc ones (fixture:
  109 of 169 records). PD discloses malformed head
  parts within that semantics; whether non-PCB
  layer definitions should be admitted at all is a
  separate, larger question, not touched here.
- A malformed head part on a body-legal record is
  deliberately invisible (unconsumed), so the count
  is a lower bound on malformed head parts in the
  file, by the established actually-consumed rule.
- Legal-but-implausible layer ids (0, negative,
  huge) are accepted as before; only type-shape is
  judged, same as `_layer_id`.
- Remaining unguarded `str()` parses in check4
  `load_pcb`: PAD and COMPONENT head/body `id`
  fields, ATTR `key` (pure gate — no non-string
  JSON value `str()`-coerces to `"Designator"`, so
  no false-join; disclosure value low). check2/
  check3 `num`, check1/check2/inject Designator,
  check3 `plated=bool(...)`/`netName`/`docType`/
  `layerType`, and report_html `layerName`/
  `layerType` remain unvalidated.

## Next (PE proposal)

The head-id segment series is exhausted (PAD_NET
`parts[1..3]` PA/PB/PC, LAYER `parts[1]` PD).
Queue H seed step 24: check4 PAD head/body `id`
counted disclosure — the smallest remaining
substantive step in `load_pcb`. One read site
(`str(rec.head.get("id", body.get("id", "")))` in
the PAD branch); the value is the `pads_raw` key
joined against PAD_NET pad segments (string-only
since PB), so a malformed int head id `123` ->
`"123"` can false-join a PAD_NET link for pad
`"123"`, and a `None` head id -> `"None"` blocks
the body-id fallback (`.get` only falls through
when the key is missing). Fixture: 4 PAD records,
head and body ids all strings but never equal
(head id is the join namespace, e.g. `e15`), so PE
must decide and pin the fallback rule: recommend
missing/`None` head id = unset, fall through to
body id (itself string-judged); present-but-
malformed head id counted once per consumed PAD
record, fallback `""` (record skipped, as empty id
already is) — do not guess identity from the
different-namespace body id. Legal = string
verbatim; dynamic key
`malformed_check4_pad_id_inputs`, same zero-case
check. COMPONENT head/body `id` (same shape, joins
ATTR parentId / PAD_NET component segment) is the
natural PF after it.
