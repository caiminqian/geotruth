# Round OZ Report

Queue H seed step 19: check4 ATTR `parentId` counted
disclosure. Baseline `0c798e3`, code commit `45c3116`.
No push. Pre-existing modified reports and untracked
logs untouched; code/test staged by name, staged diff
verified before commit.

## Audit: where ATTR parentId is consumed

One read site in `src/geotruth/check4.py`, previously
`parent = str(body.get("parentId") or "")` in the
`ATTR` branch of `load_pcb`. The value is the
Designator join key: `designator_attrs[parent]`
decides which component a Designator attaches to
(joined later against `components_raw` ids; empty
designator then drops the component and its pads).
`key` itself is a pure gate (`str(body.get("key",
""))`, non-string never equals `"Designator"`,
classification unchanged), so `parentId` is the
substantive half. ATTR has no doc gate: records under
a non-PCB doc or before any `DOCHEAD` are consumed
and join a later PCB component (verified
synthetically). `designator_attrs.setdefault` means
the first stored record per parent wins; a discarded
duplicate was still read. A consumed record whose
parent never joins a component is still read.

Legal values are JSON strings (fixture: 29/29 ATTR
`parentId` strings; 6 Designator records, 2 joined
D1/R1, 4 empty-parent). `None`/missing adjudication:
unset, uncounted — the old `or ""` already mapped
`None`, missing, and `""` identically to `""` and
dropped the record, so there is no distinguishable
state to disclose, and this matches every prior
`malformed_*_inputs` round.

Counting decision for non-Designator records (per
the OY proposal): not counted. Their `parentId` is
never read for joining, so it is unconsumed, same
rule as every prior round's unconsumed records. The
branch now checks `key == "Designator"` before
reading `parentId` at all.

## Evidence (before fix)

Synthetic minimal board (PCB `DOCHEAD`, COMPONENT
whose id equals the coerced parent, ATTR Designator)
through `load_pcb`:

- `parentId` = `123`/`True`/`1.5`/`["comp1"]`/
  `{"x": 1}` each silently `str()`-coerced to a
  distinct parent (`'123'`, `'True'`, `'1.5'`,
  `"['comp1']"`, `"{'x': 1}"`) and false-joined the
  component with that id, designator attached, with
  no count anywhere — `PcbModel` had no parentId
  counter and `coverage` had no such key.
- Falsy `0`/`False`/`[]` became `""` via `or ""` and
  silently dropped the record, also undisclosed.
- `None`/missing/`""` became `""`, record dropped.
- Legal `"comp1"` joined; ATTR under FOOTPRINT doc
  joined a later PCB component (no doc gate).

## Fix

`src/geotruth/check4.py` only (cli `check4` delegates
to `check_production`, so the coverage key flows
through unchanged), mirroring the Round OX/OY
pattern:

- New `_attr_parent_id` helper: legal = string,
  returned verbatim; `None`/missing = unset,
  uncounted (see adjudication above); any other
  non-string value (number, bool, list, dict, NaN,
  including falsy `0`/`False`/`[]`) increments
  `malformed_check4_attr_parent_id_inputs` and falls
  back to `""`.
- Key `malformed_check4_attr_parent_id_inputs`
  (matches existing `malformed_check4_*` convention),
  carried on `PcbModel`, emitted in
  `check_production` result `coverage` only when
  nonzero, following Round OX/OY surfacing.
- Counting semantics: once per consumed ATTR record
  (single `load_pcb` pass, no double-load/double-
  count path). Consumed means `key == "Designator"`
  (in any doc; no doc gate); non-Designator and
  non-string-key records are unconsumed and
  uncounted. A `setdefault`-discarded duplicate
  counts — it was read before the discard, same
  read-but-discarded rule as OW/OX/OY — and
  consumed-but-unlinked records count. A
  double-malformed record (parentId and value both
  malformed) counts parentId only: fallback `""`
  means the Designator value is never consumed, so
  its counter stays 0 (pinned in the test).
- Behavior change beyond disclosure, by design: a
  truthy malformed `parentId` now falls back to `""`
  (record unconsumed) instead of a distinct coerced
  parent that could false-join a component; falsy
  malformed values were already dropped and remain
  dropped, now counted. Because the malformed record
  stores nothing, a later legal Designator record for
  the same component can still join — unlike a
  malformed Designator value (OX), which stores `""`
  and blocks rescue. Counted, not guessed back.
- Legal inputs byte-identical (zero case below).

## Pin test

`test_malformed_check4_attr_parent_id_counted_not_guessed`
in `tests/test_check4.py` (runner count 35 -> 36):

- Base count 0 (29 ATTR, all string `parentId`;
  components D1/R1, pads D1/R1 x `1`/`2`).
- Fixture mutation: legal non-matching parent
  uncounted, R1 drops; `None`/missing/`""` uncounted,
  identical dropped state (unset reference).
- Malformed (123/True/1.5/`["comp1"]`/`{"x": 1}`/
  NaN/0/False/`[]`): count 1 each, state identical
  to unset.
- Per-record: all 6 Designator records malformed
  counts 6, no components/pads; all non-Designator
  records malformed counts 0, state unchanged.
- Synthetic linked board: legal joins, legal ghost
  uncounted no join, unset uncounted, malformed
  count 1 no join.
- False-join pinned: component id `"123"` joins
  legal `"123"` but int `123` counts 1 and does not
  join; `True` vs component `"True"` likewise.
- Duplicates: first stored wins; legal+malformed
  count 1 first wins; malformed+legal count 1 and
  legal rescues the join; malformed+malformed
  count 2; unset+legal uncounted rescue.
- Unconsumed uncounted: non-Designator key,
  non-string key, both with malformed parentId.
- Double-malformed: parentId count 1, Designator
  value count 0.
- Consumed but unlinked (malformed parent 999):
  count 1.
- No doc gate: FOOTPRINT-doc and pre-`DOCHEAD` ATTR
  records consumed — legal joins later PCB
  component, malformed counts 1 with no join.
- Coverage key absent on clean input, 1 on fixture
  mutation, cli delegates with same count.

## Zero case (legal inputs unchanged)

`check_production(tests/fixtures/production, PCB2.epcb2)`
with relative paths, `json.dumps(..., sort_keys=True,
ensure_ascii=False)`: 5233 bytes, sha256
`2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`,
verified before editing and byte-identical after the
fix; coverage has no
`malformed_check4_attr_parent_id_inputs` key (and no
other malformed key).

## Tests

- `tests/test_check4.py`: 36 passed.
- `tests/test_check3.py`: 35 passed.
- `tests/test_check3_dedup.py`: 12 passed.

## Caveats

- Truthy malformed `parentId` behavior changes by
  design from a distinct coerced parent (possibly
  false-joining a component) to record-unconsumed;
  falsy malformed values only gain disclosure. A
  malformed parentId still loses the Designator
  attachment — counted, not guessed back.
- ATTR `key` (pure gate), PAD_NET head-id parts
  (component/number/pad id), LAYER head-id layer
  part, and head/body `id` fields in check4 remain
  `str()`-coerced; check2/check3 `num`,
  check1/check2/inject Designator, check3
  `plated=bool(...)`/`netName`/`docType`/`layerType`,
  and report_html `layerName`/`layerType` remain
  unvalidated.

## Next (PA proposal)

Round naming wraps OZ -> PA. Queue H seed step 20:
check4 PAD_NET head-id component part counted
disclosure. It is the smallest remaining substantive
step: one element (`str(parts[1])` in the `PAD_NET`
branch, consumed only in a PCB doc with >= 4 head-id
parts), and the value is the join key deciding which
component a pad link attaches to, so a malformed
non-string element silently coerces to a distinct
component (`123` -> `"123"`, potentially
false-joining that component; there is no `or ""`
here, so falsy `0`/`False` become `"0"`/`"False"`)
with no disclosure. Legal strings verbatim;
non-string counted, fallback `""` (link attaches to
no component, pad dropped), dynamic key
`malformed_check4_pad_net_component_id_inputs`, same
zero-case check. Note for PA: decide and pin whether
`None` element is unset-uncounted (proposal: yes,
uniform with prior rounds, though here it previously
coerced to `"None"`); head-id number/pad-id parts
(`parts[2]`/`parts[3]`) stay for later steps.
