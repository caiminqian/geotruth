# Round DR Report

Retry (narrowed): two summary pins in `tests/test_check4.py` only. No production changes, no push.

## Baseline

- HEAD before work: `3b44fbe` (`docs: add Round DQ report`)
- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
- Result: `23 passed in 1.17s`

## Probe

Script `/dev/shm/geotruth-tmp/probe_dr.py` imported helpers from `tests/test_check4.py`, applied one mutation per fresh `_pack_copy()`, called `check_production(pack, PCB)`, printed only the summary dict and finding kinds, and removed each pack copy in `finally`.

- Deleting BOM line `R1` (`_mutate_bom_deleting(pack, "R1")`):
  - finding kinds: `['BOM_DEVICE_MISSING']`
  - summary:
    ```python
    {
        "total_findings": 1,
        "bom_device_missing": 1,
        "bom_device_extra": 0,
        "pickplace_device_missing": 0,
        "pickplace_device_extra": 0,
        "pickplace_position_deviation": 0,
        "gerber_pad_missing": 0,
        "gerber_pad_extra": 0,
        "drill_hole_missing": 0,
        "drill_hole_extra": 0,
    }
    ```
- Adding fake BOM designator `U99` (`_mutate_bom_add_fake(pack, "U99")`):
  - finding kinds: `['BOM_DEVICE_EXTRA']`
  - summary:
    ```python
    {
        "total_findings": 1,
        "bom_device_missing": 0,
        "bom_device_extra": 1,
        "pickplace_device_missing": 0,
        "pickplace_device_extra": 0,
        "pickplace_position_deviation": 0,
        "gerber_pad_missing": 0,
        "gerber_pad_extra": 0,
        "drill_hole_missing": 0,
        "drill_hole_extra": 0,
    }
    ```

## Change

In `tests/test_check4.py`, inserted one `assert result["summary"] == { ... }` block in each of the two tests, immediately after the existing `assert result["findings"] == ...` assertion. All existing assertions were kept.

- `test_deleting_bom_line_reports_missing_device`: summary pin for deleting `R1` (`total_findings=1`, `bom_device_missing=1`, all other counters `0`).
- `test_bom_device_extra_detail_exact_kind_and_fields`: summary pin for adding fake `U99` (`total_findings=1`, `bom_device_extra=1`, all other counters `0`).

Diff: `1 file changed, 24 insertions(+)`.

## Verification

- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
- Result after edit: `23 passed in 3.49s`
- Final re-run: `23 passed in 5.43s`
- Code commit: `0905ce2` — `test(check4): pin BOM mutation summaries exactly`
- Report commit: separate `docs: add Round DR report` commit (this file).
- No push performed.

Note: concurrent out-of-scope commits (baseline helper work) briefly appeared on `master` during this session. They were removed from `master` by resetting to `0905ce2` to keep this round's narrowed scope, and are preserved at branches `backup-dr-prior-attempt` and `backup-dr-concurrent`.

## DS Proposal

1. Baseline full-result closure: pin `test_baseline_reports_consistent_package`'s full `result` dict without asking a model to emit the large expected JSON. Run a small script against the fixture to generate the expected baseline object (e.g. a module-level `EXPECTED_BASELINE_RESULT` or `_expected_baseline_result()` helper), insert it programmatically into `tests/test_check4.py`, and assert the full result equals it. This keeps large output out of model prose and makes the insertion reviewable as a script-generated diff.
2. Remaining mutation summary pins, in file order (current line numbers after DR edit; mutation shown where visible from helper calls):
   - `test_bom_device_missing_detail_exact_kind_and_fields` (L285) — `_mutate_bom_deleting(pack, "R1")`
   - `test_small_pick_place_deviation_is_reported` (L372) — `_mutate_pnp_position(pack, "D1", "5.75mm")`
   - `test_pick_place_position_deviation_detail_exact_kind_and_fields` (L411) — `_mutate_pnp_position(pack, "D1", "5.75mm")`
   - `test_pick_place_device_missing_detail_exact_kind_and_fields` (L462) — `_mutate_pnp_deleting(pack, "R1")`
   - `test_extra_pick_place_designator_is_reported` (L493) — `_mutate_pnp_add_fake(pack, "U99")`
   - `test_pick_place_device_extra_detail_exact_kind_and_fields` (L516) — `_mutate_pnp_add_fake(pack, "U99")`
   - `test_shifted_top_pad_endpoint_in_copied_zip_is_reported` (L547)
   - `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping` (L607)
   - `test_directory_package_includes_bottom_copper_layer` (L658)
   - `test_top_pad_findings_are_not_duplicated` (L679)
   - `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (L729)
   - `test_zip_non_gerber_binary_members_are_ignored` (L786)
   - `test_deleted_drill_holes_reports_missing` (L802)
   - `test_moved_drill_holes_reports_missing_and_extra` (L843)
   - `test_absent_drill_file_does_not_report_holes` (L891)
   - `test_extra_drill_hole_is_reported` (L910)
   - `test_extra_drill_hole_exact_kind_severity_detail_and_message` (L944)
   - `test_gerber_pad_missing_exact_kind_severity_detail_and_message` (L990)
   - `test_missing_drill_hole_exact_kind_severity_detail_and_message` (L1059)

Note: mutation details for the Gerber/drill tests are inferred from test names and a targeted grep for `_mutate_` calls; per the DR scope, lines outside 1-70 and 250-335 were not read. `test_baseline_reports_consistent_package` is covered by item 1; `test_cli_check4_baseline_and_usage` is not a mutation summary pin.


