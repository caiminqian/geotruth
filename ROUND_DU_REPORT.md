# Round DU Report

## Baseline

- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `e04d647` (`docs: add Round DT report`)
- Scope: pin `result["summary"]` exact dict in 4 tests in `tests/test_check4.py`, following the existing DT pattern (full-dict equality using the 10 keys in order). No production changes, no push.

## Pinned tests

All four pins were inserted immediately after the existing `assert result["findings"] == ...` line; every existing assertion (including existing `total_findings` lines) was kept. Unlisted counters are 0.

1. `test_extra_pick_place_designator_is_reported`
   - `total_findings=1`, `pickplace_device_extra=1`, all other counters 0.
   - Anchor: `assert result["findings"] == [expected_hit]` with the U99 `expected_hit` block above it (unique context).
2. `test_pick_place_device_extra_detail_exact_kind_and_fields`
   - `total_findings=1`, `pickplace_device_extra=1`, all other counters 0.
   - Anchor: `assert hit == {...U99...}` + `assert result["findings"] == [hit]` (unique context).
3. `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`
   - `total_findings=2`, `gerber_pad_missing=1`, `gerber_pad_extra=1`, all other counters 0.
   - Anchor: `assert result["summary"]["total_findings"] == 2` + `assert result["findings"] == [extras[0], hits[0]]` (unique line).
4. `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`
   - `total_findings=1`, `gerber_pad_extra=1`, all other counters 0.
   - Anchor: `assert result["summary"]["total_findings"] == 1` + `assert result["findings"] == [extras[0]]` (unique pair).

## Verification

Command:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
```

Result: `23 passed in 3.70s` (expected 23 passed; no test showed a differing summary).

## Code commit

- `303511fc921b722a8d6092b47c69184e73609b39` - `test(check4): pin pick-place extra and gerber pad mutation summaries exactly`
- Files changed: `tests/test_check4.py` (+48 lines).
- Report committed separately as `docs: add Round DU report`.

## DV proposal

Next mutation summary pins, in file order (coordinator must read each test first to derive exact counters; some may be `total_findings=2`):

1. `test_top_pad_findings_are_not_duplicated` (~L886)
2. `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (~L936)
3. `test_deleted_drill_holes_reports_missing` (~L1009)
4. `test_moved_drill_holes_reports_missing_and_extra` (~L1050)

Note: line numbers shifted by +48 after the Round DU edits; use function names as primary anchors.

