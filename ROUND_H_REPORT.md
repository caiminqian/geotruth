# Round H TAIL3 pack1 (baseline 5cf2c8e)

## Lead
Deleted drill hole silently passed: the `drill_points` guard in
`check_production()` conflated a zero-hole drill file (drill file present,
no parsed holes) with an absent drill file. A board whose drill file existed
but yielded zero holes skipped the hole-consistency loop entirely, so design
holes absent from the drill file produced no `DRILL_HOLE_MISSING` finding.

## Reproduction Evidence

Input: drill files `Drill_PTH_Through.DRL` and `Drill_PTH_Through_Via.DRL`.
- `source_center`: [5.08, -4.699]
- `nearest_drill_distance_mm`: None
- `holes`: []
- Reported `DRILL_HOLE_MISSING == 1`, no EXTRA finding.

## Reproduction evidence
- Source center: `[5.08, -4.699]`
- Nearest drill distance: `None`
- Drill files: present (non-empty `drill_files` list); parsed `holes == []`
- Summary finding: `drill_hole_missing == 1`
- No `EXTRA` finding in this reproduction.

## Fix

- Guard on `drill_points` or `drill_files` so a zero-hole drill file is distinguished from an absent drill file.
- Non-finite distance maps to `None` in both directions.
- 4 new tests: deleted drill file, moved drill file, absent drill file, extra holes.
- Counts: 18 test scripts, 159 test functions, all rc=0; check4 has 14 tests.

## Remaining Untested Finding Kinds

Queue for next free-mining round I: any finding kinds not yet exercised remain untested and are queued for round I.

## Fix description
- In `src/geotruth/check4.py`, the drill compare condition is now
  `if drill_points or package.get("drill_files"):` so the check runs when
  drill files are present even if they contain zero holes.
- `nearest_drill_distance_mm` and `nearest_source_distance_mm` now serialize
  to `None` when the nearest distance is non-finite (instead of `inf`).

## Tests added (`tests/test_check4.py`)
- `test_deleted_drill_holes_reports_missing`
- `test_moved_drill_holes_reports_missing_and_extra`
- `test_absent_drill_file_does_not_report_holes`
- `test_extra_drill_hole_is_reported`

## Test counts
- 18 test scripts, 159 test functions.
- All 18 test scripts rc=0 (coordinator independently verified 2026-12-21).

## Remaining untested finding kinds queue
- Queue for next free-mining round: remaining untested check4 finding kinds
  were not enumerated or audited in this pack. No additional claims made here.
