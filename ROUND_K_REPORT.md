# Round K Report (baseline 5737ed4)

## Scope
Thin-kind mutation round for `PIN_NET_COLLAPSE` only.

## Step 1: existing hit and emitter
- Existing test hit: `tests/test_check2.py:232`
  (`test_two_pad_component_with_both_pads_on_same_net_collapses`).
- Emitter in `src/geotruth/check2.py:548-567`; emitted when a component's
  symbol pins and PCB pads share exactly two numbers whose pad nets are both
  non-empty and equal; `detail={"designator","numbers","net"}`.
- Pre-change run of touched script `tests/test_check2.py` (pure-python runner,
  all `test_*`): 11/11 PASS, rc=0.

## Step 2: mutation check (temp copies only)
- Fixture was never edited; mutations applied to temp files in `/tmp` via the
  test helpers (`_replace_pad_net`, `_write_tmp`).
- Control clone (D1 pad 2 net set to `$1N1`): total findings=1,
  `PIN_NET_COLLAPSE` hits=1, net=`$1N1`,
  detail=`{"designator": "D1", "numbers": ["1", "2"], "net": "$1N1"}`.
- Mutation: D1 pad 2 net set to distinct third net `MUT_NET`, so the two pads
  no longer share one net.
- Result: total findings=0, hits=0 (`MUTATION_OK`). Finding disappears when
  collapse condition no longer holds; no defect found, no src change needed.

## Step 3: dedicated regression test
- Added `test_pin_net_collapse_detail_exact_kind_and_fields` in
  `tests/test_check2.py`, asserting `_error_kinds == ["PIN_NET_COLLAPSE"]`,
  severity `error`, `net == "$1N1"`, exact `detail` dict, and message text.
- Touched script rerun after test addition: 12/12 PASS, rc=0.
- Commit (code+test): `48d38d7`
  author `caiminqian <caiminqian@gmail.com>`. No push.
- Full suite intentionally not run (coordinator verifies).

## Next queue
- `POLARITY_NET_SUSPECT`
