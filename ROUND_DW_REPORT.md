# Round DW Report

## Baseline
- Baseline HEAD: `c445dbb` (docs: add Round DV report)
- Scope: pin `result["summary"]` exact dict in 4 tests in `tests/test_check4.py`, DV pattern. No production changes, no push by worker.
- Note: worker (4th attempt, pack2) wrote the 4 pins but died before test/commit and left an incomplete rewrite of `ROUND_DV_REPORT.md`; coordinator restored DV report to committed version, independently verified, and committed.

## Pinned tests
1. `test_absent_drill_file_does_not_report_holes` — total=0, all counters 0.
2. `test_extra_drill_hole_is_reported` — total=1, drill_hole_extra=1.
3. `test_extra_drill_hole_exact_kind_severity_detail_and_message` — total=1, drill_hole_extra=1.
4. `test_gerber_pad_missing_exact_kind_severity_detail_and_message` — total=2, gerber_pad_missing=1, gerber_pad_extra=1.
All other counters 0 in each pin.

## Verification (coordinator, independent)
`TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q` → `23 passed in 3.92s`.

## Code commit
- `5071fbb` test(check4): pin drill and gerber pad summary dicts exactly (+48 lines, tests/test_check4.py only).

## DX proposal
Remaining unpinned summary tests (last 5 in check4): `test_missing_drill_hole_exact_kind_severity_detail_and_message` (total=1, drill_hole_missing=1), `test_cli_check4_baseline_and_usage`, `test_baseline_reports_consistent_package`, `test_directory_package_includes_bottom_copper_layer`, `test_zip_non_gerber_binary_members_are_ignored` (latter four findings=[] → all counters 0). After DX, check4 summary pinning is closed; next axis per queue: check3/check2 remaining exact pins or free mining.
