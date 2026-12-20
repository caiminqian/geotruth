# Round J Report (baseline 817750d)

## Scope
Thin-kind mutation round for `SAME_NET_DISCONNECTED_ISLANDS` only.

## Step 1: existing hit and emitter
- Single existing test hit: `tests/test_check1.py:101`
  (`test_duplicate_vcc_flag_creates_islands`).
- Emitter in `src/geotruth/check1.py:235-243`; kind emitted when a net's
  flags span `>= 2` DSU segment roots (`len(roots) >= 2`), with
  `detail={"components": sorted(roots)}`.
- Pre-change run of touched script `tests/test_check1.py` (pure-python
  runner, all `test_*`): 5/5 PASS, rc=0.

## Step 2: mutation check (temp copies only)
- Fixture was never edited; mutations applied to temp files built in
  `/tmp` from fixture lines.
- Unmutated clone (duplicate VCC flag at x=400): total findings=1,
  `SAME_NET_DISCONNECTED_ISLANDS` hits=1, net=`VCC`,
  `detail.components=[0, 1]`.
- Mutation: added bridging LINE wire `(280,300)->(320,300)` in temp copy,
  connecting the stub-wire island to the main-wire island.
- Result: total findings=0, hits=0 (`MUTATION_OK`). Finding disappears
  when islands connect; no defect found, so no src change was needed.

## Step 3: dedicated regression test
- Added `test_same_net_disconnected_islands_detail` in
  `tests/test_check1.py`, asserting exact kind, `net == "VCC"`,
  `detail == {"components": [0, 1]}`, and message text.
- Touched script rerun after test addition: 6/6 PASS, rc=0.
- Commit (code+test): `3606b0d`
  author `caiminqian <caiminqian@gmail.com>`. No push.
- Full suite intentionally not run (coordinator verifies).

## Next queue
- `PIN_NET_COLLAPSE`
