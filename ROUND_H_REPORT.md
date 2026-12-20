# Round H RETRY2 report (baseline 5cf2c8e)

## Lead
Deleting the only hole coordinate from both `.DRL` members in the fixture zip
produced `findings=[]` and `drill_holes=0`. The guard `if drill_points:` in
`check_production()` skipped drill comparison when drill files existed but
parsed zero holes, conflating it with the no-drill-file case (only an absent
drill file is excused; `drill_files` was already tracked and line 1193
distinguishes referenced-but-zero-holes).

## Reproduction
Copied `tests/fixtures/production` to /tmp, removed `X5.08Y-4.699` from both
`Drill_PTH_Through.DRL` and `Drill_PTH_Through_Via.DRL`, ran `check_production`
against `PCB2.epcb2`: `drill_files` listed both members, `holes=[]`,
`findings=0` before fix. After fix: `DRILL_HOLE_MISSING` reported (1), no EXTRA,
`nearest_drill_distance_mm=None`.

## Fix
- `src/geotruth/check4.py`: run drill comparison when
  `drill_points or package.get("drill_files")`; absent drill file
  (`drill_files=[]`) remains silent.
- `_nearest_candidate` on an empty candidate list returns `inf`; details
  `nearest_drill_distance_mm` and `nearest_source_distance_mm` now serialize
  to `None` when non-finite.
- No thresholds or corpus numbers changed.

## Tests added (`tests/test_check4.py`)
- `test_deleted_drill_holes_reports_missing`
- `test_moved_drill_holes_reports_missing_and_extra`
- `test_absent_drill_file_does_not_report_holes`
- `test_extra_drill_hole_is_reported`

## Test counts
- At Round H completion: 18 test scripts, 159 test functions
  (`tests/test_check4.py`: 14 tests), all rc=0 per-script runner.
- Command: `PYTHONPATH=src python3 tests/test_X.py`.

## Remaining untested kinds queue
- Remaining finding kinds not exercised by mutations stay queued for the
  next audit round (thin kinds noted earlier: SAME_NET_DISCONNECTED_ISLANDS,
  PIN_NET_COLLAPSE, POLARITY_NET_SUSPECT, BOM_*, PICKPLACE_*).
