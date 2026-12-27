# Round PC Report

Queue H seed step 22: check4 PAD_NET head-id
number segment `parts[2]` counted disclosure.
Baseline `dd81a38`, code commit `2f7cfe9`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by name, staged diff
verified before commit. (Hand-finished after the
dispatched opencode run died silently with no edits.)

## Audit: where the number segment is consumed

One read site in `src/geotruth/check4.py`, previously
`str(parts[2])` in the `PAD_NET` branch of `load_pcb`,
where `parts = _json_id(rec.head.get("id"))` parses
the head id as a JSON list. The branch is consumed
only in a PCB doc (`doc_type == "PCB"`) with
`len(parts) >= 4`; extra parts beyond 4 still consume.
The value is the middle element of the link tuple
`pad_nets[pad_id] = (component, number, net)`. Later,
for each PAD record joined through `pad_nets`, it
becomes `PadSource.number = number or str(raw["number"])`:
a non-empty link number decides pad discovery/label
attribution (and hole labels), and only an empty link
number falls back to the PAD record's `num`
(already guarded in Round OY). Last write wins per
pad key, so a later record overwrites an earlier link
for the same pad. A consumed record whose pad/component
never joins is still read and stored.

Legal values are JSON strings (fixture: 4/4 PAD_NET
number segments strings `"1"`/`"2"`, each equal to the
joined PAD's `num`). `None` adjudication: unset,
uncounted — uniform with every prior
`malformed_*_inputs` round, and `"None"` was only a
`str()` artifact, not a real pad number, so it joins
`""` as unset (the behavior change for `None` is that
it stops blocking the PAD `num` fallback). Missing/
short handling: a head id with < 4 parts, a missing
or unparseable head id (`_json_id` returns `[]`), a
non-PCB doc, or a record before any PCB `DOCHEAD`
never reaches the segment — unconsumed, uncounted,
same gate as Rounds PA/PB on the same branch.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT,
ATTR Designator, PAD with `num` `"7"`, PAD_NET)
through `load_pcb`, varying only `parts[2]`:

- Legal `"1"` gave pad number `"1"` (link wins);
  legal `""` fell back to PAD `num` `"7"`.
- Segment `123`/`True`/`1.5`/`0`/`False`/`None`/
  `["1"]`/`{"x": 1}`/`[]` each silently `str()`-
  coerced to `"123"`/`"True"`/`"1.5"`/`"0"`/`"False"`/
  `"None"`/`"['1']"`/`"{'x': 1}"`/`"[]"` as the pad
  number. The coerced value is always truthy (no
  `or ""` here), so every malformed segment —
  including falsy `0`/`False` and `None` — blocked
  the PAD `num` fallback, with no count anywhere
  (`PcbModel` had no such field, `coverage` no key).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates
to `check_production`, so the coverage key flows
through unchanged), mirroring the Round PA/PB pattern:

- New `_pad_net_number` helper: legal = string,
  returned verbatim; `None` = unset, uncounted (see
  adjudication above); any other non-string segment
  (number, bool, list, dict, NaN, including falsy
  `0`/`False`/`[]`) increments
  `malformed_check4_pad_net_number_inputs` and falls
  back to `""`.
- Key `malformed_check4_pad_net_number_inputs`
  (matches existing `malformed_check4_*` convention),
  carried on `PcbModel`, emitted in `check_production`
  result `coverage` only when nonzero, following
  Round PA/PB surfacing.
- Counting rule: once per consumed PAD_NET record
  (single `load_pcb` pass, no double-load/double-count
  path). Consumed means PCB doc and head id >= 4
  parts; non-PCB, short-id, missing/unparseable-head-id,
  and pre-`DOCHEAD` records are unconsumed and
  uncounted. A last-write-overwritten earlier record
  counts — it was read before the overwrite, same
  read-but-discarded rule as PA/PB — and consumed-but-
  unlinked records count. A multi-malformed record
  (number segment, component segment `parts[1]`,
  pad-id segment `parts[3]`, and/or `padNet`
  malformed) counts each malformed field once: all
  are read independently on a consumed record and
  the link is still stored.
- Behavior change beyond disclosure, by design: a
  malformed number segment now falls back to `""`,
  and the empty link number falls back to the PAD
  record's `num` via `number or ...` — the pad keeps
  its PAD-side number instead of a distinct coerced
  number. `None` likewise stops blocking that
  fallback. If the PAD `num` is itself empty or
  malformed (Round OY counter), the pad number is
  `""`; neither side is guessed back. Unlike PB
  pad-id, a malformed/`None` record stores under the
  same pad key, so it overwrites an earlier legal
  link for that pad (last write wins, as before);
  both records count if malformed. Counted, not
  guessed back.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_pad_net_number_counted_not_guessed`
in `tests/test_check4.py` (runner count 38 -> 39):

- Base count 0 (4 PAD_NET, all string number
  segments; pads D1/R1 x `1`/`2`).
- Fixture mutation on the GND record: legal `"9"`
  uncounted, wins over PAD `num`; `""`/`None`
  uncounted, fall back to PAD `num` `"2"`, state
  identical to base (unset reference).
- Malformed (123/True/1.5/`["2"]`/`{"x": 1}`/
  NaN/0/False/`[]`): count 1 each, state identical
  to base (fallback, no coerced number).
- Per-record: all 4 PAD_NET records malformed
  counts 4, state unchanged (every pad falls back
  to its PAD `num`, equal to the fixture link
  number).
- Synthetic linked board with PAD `num` `"7"`
  distinct from link numbers, so the fallback is
  observable: legal `"1"`/`"9"` win uncounted;
  `""`/`None` fall back to `"7"` uncounted;
  malformed (123/`["1"]`/`{"x": 1}`/True/1.5/0/
  False/`[]`) count 1, number `"7"`.
- Fallback target empty/malformed: PAD `num` `""`
  leaves number `""` (pad still joins); malformed
  PAD `num` counts on the Round OY counter and
  likewise leaves `""`; legal link number still
  wins over a malformed PAD `num`, which still
  counts as consumed.
- Duplicates (overwrite, same pad key): legal+
  malformed count 1, number falls back to `"7"`
  (malformed overwrites, unlike PB); malformed+
  legal count 1, number `"1"`; malformed+malformed
  count 2, number `"7"`; `None`+legal uncounted
  number `"1"`, legal+`None` uncounted number
  `"7"`.
- Unconsumed uncounted: FOOTPRINT doc, short head
  id (2-3 parts), missing/junk/unparseable head id,
  pre-`DOCHEAD` record.
- Consumed but unlinked (no PAD/component): count
  1. Extra head-id parts (>= 5) still consume:
  malformed counts 1 with fallback, legal joins.
- Multi-malformed: number count 1, component
  segment count 1, pad-id segment count 1,
  `padNet` count 1, no pad; number+`padNet` only:
  pad joins, number `"7"`, net `""`.
- Coverage key absent on clean input, 1 on fixture
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the
fix; coverage has no
`malformed_check4_pad_net_number_inputs` key
(and no other malformed key).

## Tests

- `tests/test_check4.py`: 39 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed segment behavior changes by design from
  a distinct coerced pad number (blocking the PAD
  `num` fallback) to the PAD-side `num`; the number
  is not guessed back from the segment. `None`
  segment likewise stops blocking the fallback,
  uncounted as unset. Where PAD `num` is empty or
  malformed, the pad number becomes `""`.
- A malformed/`None` record overwrites an earlier
  legal link for the same pad (same pad key, last
  write wins — unchanged storage semantics, now
  disclosed by the count when malformed).
- PAD and COMPONENT head/body `id` fields, LAYER
  head-id layer part, ATTR `key` (pure gate), and
  other head/body `id` fields in check4 remain
  `str()`-coerced; check2/check3 `num`, check1/
  check2/inject Designator, check3
  `plated=bool(...)`/`netName`/`docType`/
  `layerType`, and report_html `layerName`/
  `layerType` remain unvalidated.

## Next (PD proposal)

Queue H seed step 23: check4 LAYER head-id layer
part `parts[1]` counted disclosure. It is the
smallest remaining substantive step: one element
(`str(parts[1])` in the `LAYER` branch of
`load_pcb`, the last unguarded head-id segment),
and the value is the fallback layer id — passed as
both `unset` and `fallback` to `_layer_id` for the
body `layerId`, which is `None` throughout the
fixture's first document, so the head part is the
sole source of the `layers` dict key that feeds
copper-layer classification and Gerber layer
mapping. Legal values here are integers, not
strings (fixture: `["LAYER", 1]`, `["LAYER", 15]`,
...), so the legal rule must follow `_layer_id`
(non-bool int or integral finite float, normalized
via `str(int(...))`), not the PA/PB/PC string rule:
a malformed part silently coerces today (`"1"` ->
`"1"` false-joins layer 1, `True` -> `"True"`,
`1.5` -> `"1.5"`, `["1"]` -> `"['1']"`, `None` ->
`"None"`) into a distinct layer key with no
disclosure. PD must decide and pin the consumption
rule: the head part is computed for every LAYER
record but only actually taken when body `layerId`
is unset (`None`/missing) or malformed (fallback);
when body `layerId` is a legal int the head part is
unused and should stay uncounted, mirroring the
fallback-chain rule used for COMPONENT angle/
rotation. Malformed counted once per consumed
record, fallback `""` (layer not stored, since the
branch skips empty layer ids); `None` part unset-
uncounted per precedent; dynamic key
`malformed_check4_layer_head_id_inputs`, same
zero-case check.
