# Round DX Report

## Baseline
- Baseline HEAD: `21aa105` (docs: add Round DV report)
- Scope: pin `result["summary"]` exact dict in the last 5 tests in `tests/test_check4.py`, DW pattern. No production changes, no push by worker.
- Note: worker (3rd attempt, pack2) wrote the 5 pins (+60 lines) but died before test/commit/report; coordinator independently verified and committed.

## Pinned tests
1. `test_baseline_reports_consistent_package` — total=0, all counters 0.
2. `test_directory_package_includes_bottom_copper_layer` — total=0, all counters 0.
3. `test_zip_non_gerber_binary_members_are_ignored` — total=0, all counters 0.
4. `test_missing_drill_hole_exact_kind_severity_detail_and_message` — total=1, drill_hole_missing=1.
5. `test_cli_check4_baseline_and_usage` — total=0, all counters 0.

## Verification (coordinator, independent)
`TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q` → `23 passed in 3.71s`.
`grep -c 'assert result["summary"] ==' tests/test_check4.py` → 23, matching the 23 tests: check4 summary pinning is now closed.

## Code commit
- `91eb656` test(check4): pin remaining summary dicts exactly (+60 lines, tests/test_check4.py only).

## DY proposal
check3 spacing-band summaries at `tests/test_check3.py` L792-797 and L924-929 assert per-key values but not the exact dict; pin both as exact dicts (values already in the per-key asserts). Then scan test_check2.py remaining per-key summary asserts (e.g. L1054, L1076-1110) for exact-dict pins.
