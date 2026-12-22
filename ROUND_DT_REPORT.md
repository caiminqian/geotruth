# Round DT Report

Pinned `result["summary"]` exact dicts in four tests in `tests/test_check4.py` only. No production changes, no push.

## Baseline

- HEAD before work: `58ea781`
- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
- Baseline result: `23 passed`

## Pins

Each pin was added as an `assert result["summary"] == { ... }` block immediately after the existing `assert result["findings"] == ...` line, keeping every existing assertion. All summary keys are in canonical order with `total_findings=1` and one counter set to `1`.

1. `test_bom_device_missing_detail_exact_kind_and_fields`: `bom_device_missing=1`.
2. `test_small_pick_place_deviation_is_reported`: `pickplace_position_deviation=1`.
3. `test_pick_place_position_deviation_detail_exact_kind_and_fields`: `pickplace_position_deviation=1`.
4. `test_pick_place_device_missing_detail_exact_kind_and_fields`: `pickplace_device_missing=1`.

Anchor uniqueness was checked against `tests/test_check4.py` before editing; each edit included surrounding unique context, and each replacement matched exactly once.

## Verification

- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
- Result after edits: `23 passed in 5.20s`
- Git diff: `1 file changed, 48 insertions(+)`
- Code commit: `081a499` — `test(check4): pin pick-place and BOM mutation summaries exactly`
- Report commit: separate `docs: add Round DT report` commit (this file).
- No push performed.

## DU Proposal

Next four mutation summary pins, in file order from the Round DR list:

1. `test_extra_pick_place_designator_is_reported` — `_mutate_pnp_add_fake(pack, "U99")`; expected summary pin `total_findings=1`, `pickplace_device_extra=1`, rest `0`.
2. `test_pick_place_device_extra_detail_exact_kind_and_fields` — `_mutate_pnp_add_fake(pack, "U99")`; expected summary pin `total_findings=1`, `pickplace_device_extra=1`, rest `0`.
3. `test_shifted_top_pad_endpoint_in_copied_zip_is_reported` — probe first: summary may not have `total_findings=1` (a shifted pad may yield paired missing/extra findings); pin only after observing the actual summary.
4. `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping` — probe first: summary may not have `total_findings=1` (layer-mapping stroke mutation may produce multiple findings); pin only after observing the actual summary.
