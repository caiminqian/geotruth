# Round PB Report

Queue H seed step 21: check4 PAD_NET head-id
pad-id segment `parts[3]` counted disclosure.
Baseline `dae61f6`, code commit `dd5a97c`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by name, staged diff
verified before commit.

## Audit: where the pad-id segment is consumed

One read site in `src/geotruth/check4.py`, previously
`str(parts[3])` in the `PAD_NET` branch of `load_pcb`,
where `parts = _json_id(rec.head.get("id"))` parses
the head id as a JSON list. The branch is consumed
only in a PCB doc (`doc_type == "PCB"`) with
`len(parts) >= 4`; extra parts beyond 4 still consume.
The value is the dict key of `pad_nets`:
`pad_nets[str(parts[3])] = (component, number, net)`.
Later, for each PAD record loaded into `pads_raw`
(keyed by PAD record `id`), `pad_nets.get(pad_id)`
decides whether that PAD geometry gets a link; a
malformed key can therefore false-join PAD geometry
whose id equals the coerced string. Last write wins
per key, so a later record overwrites an earlier link
for the same key. A consumed record whose pad/component
never joins is still read and stored.

Legal values are JSON strings (fixture: 4/4 PAD_NET
pad segments strings, joining e15/e16/e7/e8).
`None` adjudication: unset, uncounted — uniform with
every prior `malformed_*_inputs` round, and `"None"`
was only a `str()` artifact, not a real PAD id, so
it joins `""` as unset (the one behavior change for
`None` is that the key stops joining a PAD literally
named `"None"`). Missing/short handling: a head id
with < 4 parts, a missing or unparseable head id
(`_json_id` returns `[]`), a non-PCB doc, or a record
before any PCB `DOCHEAD` never reaches the segment —
unconsumed, uncounted, same gate as Round PA on the
same branch.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT,
ATTR Designator, PAD with id equal to the coerced
segment, PAD_NET) through `load_pcb`:

- Segment `123`/`True`/`1.5`/`0`/`False`/`None`/
  `["pad1"]` each silently `str()`-coerced to
  `"123"`/`"True"`/`"1.5"`/`"0"`/`"False"`/`"None"`/
  `"['pad1']"` and false-joined a PAD record with
  that id, attaching the pad geometry, with no count
  anywhere (`coverage` had no such key).
- Legal `"pad1"` joined; `"ghost"`/`""` joined
  nothing, pad dropped.

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates
to `check_production`, so the coverage key flows
through unchanged), mirroring the Round PA pattern:

- New `_pad_net_pad_id` helper: legal = string,
  returned verbatim; `None` = unset, uncounted (see
  adjudication above); any other non-string segment
  (number, bool, list, dict, NaN, including falsy
  `0`/`False`/`[]`) increments
  `malformed_check4_pad_net_pad_id_inputs` and falls
  back to `""`.
- Key `malformed_check4_pad_net_pad_id_inputs`
  (matches existing `malformed_check4_*` convention),
  carried on `PcbModel`, emitted in `check_production`
  result `coverage` only when nonzero, following
  Round PA surfacing.
- Counting rule: once per consumed PAD_NET record
  (single `load_pcb` pass, no double-load/double-count
  path). Consumed means PCB doc and head id >= 4
  parts; non-PCB, short-id, missing/unparseable-head-id,
  and pre-`DOCHEAD` records are unconsumed and
  uncounted. A last-write-overwritten earlier record
  counts — it was read before the overwrite, same
  read-but-discarded rule as PA — and consumed-but-
  unlinked records count. A double-malformed record
  (pad-id segment, component segment `parts[1]`, and/or
  `padNet` malformed) counts each malformed field once:
  all are read independently on a consumed record and
  the link is still stored (under the fallback key).
- Behavior change beyond disclosure, by design: a
  malformed pad-id segment now falls back to `""`,
  stored under the empty key; the PAD branch skips
  empty pad ids (`if not pad_id: continue`), so no PAD
  record can match `""` — the link attaches to no PAD
  geometry and is dropped instead of coercing to a
  distinct key that could false-join a same-named PAD.
  `None` likewise stops joining a PAD literally named
  `"None"`. Because a malformed record stores under
  `""`, unlike PA it cannot overwrite a legal link for
  a real pad; two malformed records overwrite each
  other under `""` but each counts. Counted, not
  guessed back.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_pad_net_pad_id_counted_not_guessed`
in `tests/test_check4.py` (runner count 37 -> 38):

- Base count 0 (4 PAD_NET, all string pad segments;
  pads D1/R1 x `1`/`2`).
- Fixture mutation on the GND record: legal ghost
  segment uncounted, D1 pad `2` drops; `""`/`None`
  uncounted, identical dropped state (unset
  reference).
- Malformed (123/True/1.5/`["e15"]`/`{"x": 1}`/
  NaN/0/False/`[]`): count 1 each, state identical
  to unset.
- Per-record: all 4 PAD_NET records malformed
  counts 4, no pads, components intact.
- Synthetic linked board: legal joins, legal
  ghost/`""`/`None` uncounted no pad, malformed
  count 1 no pad.
- False-join pinned: PAD id `"123"` joins legal
  string segment `"123"` but int `123` counts 1 and
  does not join; `"True"`/`"0"`/`"pad1"`/`"None"`/
  `"['pad1']"` likewise; a list/dict/float segment
  does not false-join; `None` vs PAD id `"None"`
  uncounted, no join.
- Empty pad id PAD record is skipped, so even the
  `""` fallback key attaches nothing; malformed
  record still counts 1.
- Duplicates (overwrite): legal+malformed count 1,
  pad remains linked (malformed stores `""`,
  cannot overwrite the real pad); malformed+legal
  count 1 linked; malformed+malformed count 2, no
  pad; `None`+legal and legal+`None` uncounted,
  legal link intact.
- Unconsumed uncounted: FOOTPRINT doc, short head
  id (2-3 parts), missing/junk/unparseable head id,
  pre-`DOCHEAD` record.
- Consumed but unlinked (no PAD/component): count
  1. Extra head-id parts (>= 5) still consume:
  malformed counts 1, legal joins.
- Double-malformed: pad-id count 1, component
  segment count 1, `padNet` count 1; no pad.
- Coverage key absent on clean input, 1 on fixture
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the
fix; coverage has no
`malformed_check4_pad_net_pad_id_inputs` key
(and no other malformed key).

## Tests

- `tests/test_check4.py`: 38 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Malformed segment behavior changes by design from
  a distinct coerced pad key (possibly false-joining
  a same-named PAD's geometry) to link-attaches-to-
  no-pad; the link is dropped — counted, not guessed
  back. `None` segment likewise stops joining a PAD
  named `"None"`, uncounted as unset.
- A malformed pad-id record writes the empty key,
  which cannot match any PAD (empty PAD ids are
  skipped), so unlike PA a malformed record cannot
  overwrite a legal link for a real pad; two malformed
  records still overwrite each other under `""` and
  both count.
- PAD_NET head-id number part (`parts[2]`), PAD and
  COMPONENT head `id` fields, LAYER head-id layer
  part, ATTR `key` (pure gate), and head/body `id`
  fields in check4 remain `str()`-coerced; check2/
  check3 `num`, check1/check2/inject Designator,
  check3 `plated=bool(...)`/`netName`/`docType`/
  `layerType`, and report_html `layerName`/`layerType`
  remain unvalidated.

## Next (PC proposal)

Queue H seed step 22: check4 PAD_NET head-id number
part `parts[2]` counted disclosure. It is the smallest
remaining substantive step: one element (`str(parts[2])`
in the same `PAD_NET` branch, same PCB-doc + >= 4-parts
gate), and the value is the link's `number`, which
becomes `PadSource.number` (`number or str(raw["number"])`)
and thus feeds pad discovery/labels; a malformed
non-string element silently coerces to a distinct pad
number (`123` -> `"123"`, potentially matching a pad
number that does not exist; no `or ""` here, so falsy
`0`/`False` become `"0"`/`"False"` and `None` becomes
`"None"`, which is truthy and blocks the PAD `num`
fallback) with no disclosure. Legal strings verbatim;
non-string counted, fallback `""` (empty link number
falls back to PAD `num` via `number or ...`, which is
an existing semantics change to pin, so PC must decide
and pin that interaction); `None` unset-uncounted per
PA/PB precedent (previously coerced to `"None"` and
blocked fallback); dynamic key
`malformed_check4_pad_net_number_inputs`, same
zero-case check.
