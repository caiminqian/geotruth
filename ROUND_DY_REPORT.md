# Round DY Report

## Baseline
- Baseline HEAD before DY code: `6237d28` (docs: add Round DX report)
- Scope: `tests/test_check1.py` only; pin serialized finding dicts exactly in two tests. No production changes, no push.

## Code commit
- `5298be8` test(check1): pin serialized finding dicts exactly (+58 lines, `tests/test_check1.py` only).

## Pinned tests
1. `test_wire_endpoint_near_miss_detail_exact_kind_and_fields` — exact `serialized` dict: kind `WIRE_ENDPOINT_NEAR_MISS`, net `None`, x `325.0`, y `300.0`, detail `{"wire_id": "502da926e2406f5c", "target": [320.0, 300.0], "distance": 5.0}`, verbatim message.
2. `test_pin_unconnected_detail_exact_kind_and_fields` — exact `serialized` dict: kind `PIN_UNCONNECTED`, net `None`, x `280.0`, y `300.0`, detail `{"designator": "R1", "part_id": "0603WAF1002T5E.1", "component_id": "082aed1b23535510"}`, verbatim message.

Note: due to an interrupted/restarted worker, each of the two tests contains the identical exact-dict assert twice (2 × 29 lines); all existing assertions were kept and the suite passes.

## Verification
`TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q` → `10 passed in 0.47s`.

## DX DY-proposal correction
DX's proposal said check3 spacing-band summaries at `tests/test_check3.py` L792-797 and L924-929 assert per-key values only. Correction: both uses already pin the full dict via `assert summary == expected_summary` (plus `assert findings[i].to_dict() == ...`), so check3 spacing bands were already exact-dict pinned and need no DY-style change.
