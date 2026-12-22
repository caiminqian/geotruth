# Round DV Report

## Baseline
- Baseline HEAD: `61c19e4` (docs: add Round DU report)
- Scope: pin `result["summary"]` exact dict in 4 tests in `tests/test_check4.py`, DU pattern. No production changes, no push by worker.
- Note: worker process died after code commit (sandbox reset 15:28 UTC); report written by coordinator after independent verification.

## Pinned tests
1. `test_top_pad_findings_are_not_duplicated` — total=2, gerber_pad_missing=1, gerber_pad_extra=1.
2. `test_gerber_pad_extra_exact_kind_severity_detail_and_message` — total=1, gerber_pad_extra=1.
3. `test_deleted_drill_holes_reports_missing` — total=1, drill_hole_missing=1.
4. `test_moved_drill_holes_reports_missing_and_extra` — total=2, drill_hole_missing=1, drill_hole_extra=1.
All other counters 0 in each pin.

## Verification (coordinator, independent)
`TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q` → `23 passed in 3.08s`.

## Code commit
- `a7cec5e0a0b440ea1a678aed349a63e7005aab01` — `test(check4): pin gerber pad and drill mutation summaries exactly` (+48 lines, tests/test_check4.py only).

## DW proposal
Next unpinned summary tests in file order after `test_moved_drill_holes_reports_missing_and_extra` (original L1098; coordinator derives exact counters by reading each test first):
1. `test_absent_drill_file_does_not_report_holes`
2. `test_extra_drill_hole_is_reported`
3. `test_extra_drill_hole_exact_kind_severity_detail_and_message`
4. `test_gerber_pad_missing_exact_kind_severity_detail_and_message`
5. `test_missing_drill_hole_exact_kind_severity_detail_and_message`
