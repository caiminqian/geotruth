# Round DY Report

## Baseline
- Baseline HEAD: `6237d28`
- Scope: pin `serialized = hit.to_dict()` exact dicts in the 2 check1 `*_detail_exact_kind_and_fields` tests that still asserted per-field values only. `tests/test_check1.py` only; no production changes, no push.

## Pinned tests (2)
1. `test_wire_endpoint_near_miss_detail_exact_kind_and_fields` (L177) — exact dict with kind `WIRE_ENDPOINT_NEAR_MISS`, net `None`, x `325.0`, y `300.0`, detail `{"wire_id": "502da926e2406f5c", "target": [320.0, 300.0], "distance": 5.0}`, message verbatim from existing assert.
2. `test_pin_unconnected_detail_exact_kind_and_fields` (L240) — exact dict with kind `PIN_UNCONNECTED`, net `None`, x `280.0`, y `300.0`, detail `{"designator": "R1", "part_id": "0603WAF1002T5E.1", "component_id": "082aed1b23535510"}`, message verbatim from existing assert.

Both asserts were inserted immediately after the existing `serialized["message"]` assert block; all pre-existing assertions kept.

## Verification
- `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q`
- Result: `10 passed in 0.25s` (10 tests total).

## Code commit
- `5298be8` `test(check1): pin serialized finding dicts exactly` (`tests/test_check1.py`, +58 lines)
- Report commit: separate `docs: add Round DY report` (this file).

## DX report correction (DY proposal)
The Round DX report's DY proposal said check3 spacing-band summaries at `tests/test_check3.py` L792-797 and L924-929 assert per-key values but not the exact dict. Correction: those two blocks are already backed by exact-dict pins — `expected_summary` dicts at L904/L983 and `assert summary == expected_summary` at L911/L990. Check3 bands are already exact-dict pinned; no check3 work is needed for this axis.
