# Round AW Report — tighten check4 assertions

Baseline: `50e055e` (Add Round AV report). No src/fixture changes.

Step 1 baseline: `python3 tests/test_check4.py` reported `23 check4 tests passed`, rc=0.
Read ranges in `tests/test_check4.py`: 178-190, 236-250, 300-315, 335-385 (plus helper/import context and L550-575 for the remaining not-any assertion).

## Step 2 probe evidence (`/tmp/aw_probe.py`)

Reused test helpers (`_pack_copy`, `_mutate_bom_deleting`, `_mutate_pnp_position`, `_mutate_pnp_add_fake`, `_rewrite_zip_member`, `check_production`, `PCB`), printing actual counts, details, net/x/y, and kinds without forcing:

1. `bom_delete_R1`: total=1; kinds=`['BOM_DEVICE_MISSING']`; detail=`{"designator":"R1","source":"pcb"}`; net/x/y=`null/null/null`.
2. `pnp_position_D1`: total=1; kinds=`['PICKPLACE_POSITION_DEVIATION']`; detail=`{"delta_x_mm":0.50043,"delta_y_mm":1.5e-05,"designator":"D1","deviation_mm":0.50043,"file_mm":[5.75,-5.828],"source_mm":[5.24957,-5.828015],"tolerance_mm":0.01}`; net=`null`, x=`5.2495704`, y=`-5.828014759999999`.
3. `pnp_add_U99`: total=1; kinds=`['PICKPLACE_DEVICE_EXTRA']`; detail=`{"designator":"U99","source":"pick_and_place"}`; net/x/y=`null/null/null`; missing count=0.
4. `gerber_top_shift`: total=2; kinds=`['GERBER_PAD_EXTRA','GERBER_PAD_MISSING']`. MISSING detail=`{"designator":"D1","layer":"TOP:Top Layer","match_mode":"pad-stroke-endpoints","nearest_distance_mm":0.100001,"nearest_gerber_endpoint_mm":[4.59956,-5.82807],"net":"GND","pad":"2","source_center_mm":[4.499559,-5.828066]}`; net=`GND`, x=`4.499559199999999`, y=`-5.82806556`. EXTRA detail layer=`"TOP:Top Layer"`, x=`4.59956`, y=`-5.82807`.
5. `gerber_bottom_pad`: total=1; kinds=`['GERBER_PAD_EXTRA']`; detail=`{"layer":"BOTTOM:Bottom Layer","match_mode":"pad-stroke-endpoints","nearest_source_distance_mm":Infinity,"point_mm":[1.0,0.0],"source":"gerber"}`; net=`null`, x=`1.0`, y=`0.0`.

## Step 3 assertions changed

- BOM_DEVICE_MISSING: `len(hits) == 1`, exact detail dict, `len(BOM_DEVICE_EXTRA) == 0`.
- PICKPLACE_POSITION_DEVIATION: `len(hits) == 1`, exact full detail dict, exact `deviation_mm == 0.50043` via bracket access.
- PICKPLACE_DEVICE_EXTRA: `len(hits) == 1`, exact detail dict, `len(PICKPLACE_DEVICE_MISSING) == 0`.
- GERBER_PAD_MISSING top: `len(hits) == 1`, exact full detail dict (exact `"TOP:Top Layer"`), `len(extras) == 1`, exact extra layer string.
- GERBER_PAD_EXTRA bottom: `len(extras) == 1`, exact `"BOTTOM:Bottom Layer"` layer plus exact full detail dict with `float("inf")`.
- Extra drill-hole test not-any also converted to explicit `len(DRILL_HOLE_MISSING) == 0` so no `any(` remains.

## Greps and test result

- `grep -n 'any(' tests/test_check4.py` -> 0 matches (rc=1).
- `grep -rn 'detail\.get\|\["detail"\]\.get' tests/` -> 0 matches (rc=1).
- `python3 tests/test_check4.py` -> `23 check4 tests passed`, rc=0 (count unchanged).
- Only `tests/test_check4.py` changed; committed as `91602ab` with author caiminqian <caiminqian@gmail.com>; no push.

## Propose next

No further changes requested in this round. Next round could optionally do a similar exact-count/exact-detail audit for other test files if desired; full suite was intentionally not run.
