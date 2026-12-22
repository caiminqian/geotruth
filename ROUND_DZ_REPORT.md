# Round DZ Report (retry, unfinished part only)

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `93b0d82`
- Note: `ROUND_DY_REPORT.md` was already committed by the coordinator at `93b0d82` after the earlier DZ attempts died; it was not modified.

## Code change (tests/test_check1.py only)
Added exactly one exact-dict `assert serialized == {...}` in each of the two remaining tests, immediately after the existing `serialized["message"]` assert block, keeping all existing assertions:

1. `test_floating_wire_detail_exact_kind_and_fields`
   - `kind`: `"FLOATING_WIRE"`
   - `net`: `None`, `x`: `None`, `y`: `None`
   - `detail`: `{"wire_ids": ["floatwire0000001"]}`
   - `message`: `"导线分量上既无器件引脚也无网络标号（悬空导线）"`

2. `test_net_flag_unattached_detail_exact_kind_and_fields`
   - `kind`: `"NET_FLAG_UNATTACHED"`
   - `net`: `"VCC"`, `x`: `280.0`, `y`: `300.0`
   - `detail`: `{"component_id": "d28a8ade45cd0fed"}`
   - `message`: `"网络标号 VCC 在 (280,300) 未落在任何导线段上——仅与引脚坐标重合不构成连接"`

No extra/missing keys surfaced; both exact-dict asserts passed without forcing.

## Verification
- Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q`
- Result: `10 passed in 0.26s`
- Code commit: `3867bbc` — `test(check1): pin remaining serialized finding dicts exactly`
- No production change; no push; no existing `ROUND_*_REPORT.md` edited.

## Status
- check1 `detail_exact` serialized pinning is now complete (4/4): `WIRE_ENDPOINT_NEAR_MISS`, `PIN_UNCONNECTED`, `FLOATING_WIRE`, `NET_FLAG_UNATTACHED` all have full exact-dict pins.

## EA proposal: scan check2 / check3 / check4 for remaining per-field-only serialized asserts
- `tests/test_check3.py`: closed — the per-field blocks around `SPACING_VIOLATION` / `FOREIGN_NET_SHORT` are each paired with full-dict assertions (`expected_serialized` / `serialized == expected_serialized`), and other tests compare complete dicts directly.
- `tests/test_check4.py`: closed — `test_bom_device_missing_detail_exact_kind_and_fields` has the per-field block followed by full-dict `assert hit == {...}` (all 6 keys), and other findings are already full-dict compared.
- `tests/test_check2.py`: closed as-is — the `*_detail_exact_kind_and_fields` tests assert per-field values and then full-dict equality via `_expected_*_finding()` helpers (`assert finding == expected_finding`, `assert d1 == expected_findings[0]`, etc.), which already pin every key exactly; no per-field-only serialized assert remains.
- Conclusion: EA axis closed; no check2/check3/check4 follow-up edits proposed.
