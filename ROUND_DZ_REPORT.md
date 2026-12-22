# Round DZ Report

## Baseline
- Baseline HEAD: `5298be8` (Round DY code commit; DY report added separately as `docs: add Round DY report`).
- Scope: `tests/test_check1.py` only; added one exact-dict `assert serialized == {...}` per test, keeping all existing assertions. No production changes, no push.

## DY report completion
- `ROUND_DY_REPORT.md` written and committed separately (`docs: add Round DY report`): DY pins `WIRE_ENDPOINT_NEAR_MISS` and `PIN_UNCONNECTED` exact serialized dicts, 10 check1 tests passed, and notes the DX DY-proposal correction (check3 spacing bands already exact-dict pinned).

## DZ pins (2, inserted immediately after each existing `serialized["message"]` assert block)
1. `test_floating_wire_detail_exact_kind_and_fields` — `kind` `FLOATING_WIRE`, `net`/`x`/`y` `None`, `detail` `{"wire_ids": ["floatwire0000001"]}`, message `"导线分量上既无器件引脚也无网络标号（悬空导线）"`.
2. `test_net_flag_unattached_detail_exact_kind_and_fields` — `kind` `NET_FLAG_UNATTACHED`, `net` `"VCC"`, `x` `280.0`, `y` `300.0`, `detail` `{"component_id": "d28a8ade45cd0fed"}`, message `"网络标号 VCC 在 (280,300) 未落在任何导线段上——仅与引脚坐标重合不构成连接"`.
- No extra/missing keys surfaced; both exact-dict asserts passed without forcing.

## Verification
- `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q`
- Result: `10 passed in 0.18s` (10 tests total).
- Code commit: `1bb932c` `test(check1): pin remaining serialized finding dicts exactly` (`tests/test_check1.py` only, +21 lines).

## check1 status
- check1 `detail_exact` serialized pinning is now complete (4/4): `WIRE_ENDPOINT_NEAR_MISS`, `PIN_UNCONNECTED`, `FLOATING_WIRE`, `NET_FLAG_UNATTACHED` all have full exact-dict `serialized` pins.

## EA proposal (scan check2 / check3 / check4)
- `tests/test_check2.py`: closed — no per-field `serialized[...]` asserts; findings are compared by full dict/helper equality (`assert hit == expected_finding`, `assert finding == expected_finding`, `assert result["findings"] == expected_findings`).
- `tests/test_check3.py`: closed — the three `serialized[...]` per-field blocks (`test_spacing_clearance_is_reduced_by_half_widths` L245-271, `test_foreign_net_short_detail_exact_kind_and_fields` L1168-1205, `test_spacing_violation_detail_exact_kind_and_fields` L1226-1264) each end with `assert serialized == expected_serialized`; all other tests compare full `to_dict()` / `summary == expected_summary`.
- `tests/test_check4.py`: closed — the only per-field `serialized[...]` block (`test_bom_device_missing_detail_exact_kind_and_fields` L479-486, `serialized = hit`) is followed by full-dict `assert hit == {...}` at L487; all other findings use full-dict asserts.
- Conclusion: serialized exact-dict axis is closed; no check2/check3/check4 candidates remain.
