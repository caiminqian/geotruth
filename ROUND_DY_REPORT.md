# Round DY Report

## Baseline
- Baseline HEAD: `6237d28` (docs: add Round DX report)
- Scope: pin `serialized = hit.to_dict()` exact dicts in 2 check1 `*_detail_exact_kind_and_fields` tests. Changes limited to `tests/test_check1.py`; no production changes, no push.

## Pinned tests (2)
1. `test_wire_endpoint_near_miss_detail_exact_kind_and_fields` (L177) — ONE exact-dict assert inserted after the existing `serialized["message"]` block: kind `WIRE_ENDPOINT_NEAR_MISS`, net `None`, x `325.0`, y `300.0`, detail `{"wire_id": "502da926e2406f5c", "target": [320.0, 300.0], "distance": 5.0}`, message verbatim from existing assert.
2. `test_pin_unconnected_detail_exact_kind_and_fields` (L225) — ONE exact-dict assert inserted after the existing `serialized["message"]` block: kind `PIN_UNCONNECTED`, net `None`, x `280.0`, y `300.0`, detail `{"designator": "R1", "part_id": "0603WAF1002T5E.1", "component_id": "082aed1b23535510"}`, message verbatim from existing assert.

Each test has exactly one new `assert serialized == {...}`; all pre-existing assertions kept.

## Verification
- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q`
- Result: `10 passed in 0.23s` (10 tests total).

## Code commit
- `176028e` `test(check1): pin serialized finding dicts exactly` (`tests/test_check1.py`, +29 lines)
- Report commit: separate `docs: add Round DY report` (this file).

## DX report correction (DY proposal)
The Round DX report's DY proposal said check3 spacing-band summaries at `tests/test_check3.py` L792-797 and L924-929 assert per-key values but not the exact dict. Correction: those two bands are already exact-dict pinned — `expected_summary` dicts at L904/L983 with `assert summary == expected_summary` at L911/L990. No check3 work is needed for this axis.

## DZ proposal
Remaining `tests/test_check1.py` `*_detail_exact_kind_and_fields` tests that still lack an exact `serialized` dict pin:
1. `test_floating_wire_detail_exact_kind_and_fields` (L289; `serialized = hit.to_dict()` at L310) — per-field asserts for kind `FLOATING_WIRE`, net/x/y `None`, detail `{"wire_ids": ["floatwire0000001"]}`, message `"导线分量上既无器件引脚也无网络标号（悬空导线）"`. Insert exact dict after the message assert block.
2. `test_net_flag_unattached_detail_exact_kind_and_fields` (L323; `serialized = hit.to_dict()` at L334) — per-field asserts for kind `NET_FLAG_UNATTACHED`, net `"VCC"`, x `280.0`, y `300.0`, detail `{"component_id": "d28a8ade45cd0fed"}`, message `"网络标号 VCC 在 (280,300) 未落在任何导线段上——仅与引脚坐标重合不构成连接"`. Insert exact dict after the message assert block.

After those 2 pins, all 4 check1 `*_detail_exact_kind_and_fields` tests will have exact `serialized` dict pins.
