# Round EE Report

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline code HEAD: `cbbaa5d` (`test(pad_hole_geometry): pin short and spacing findings exactly`)
- Scope: tests only (`tests/test_pad_zero_copper.py`); no production change, no push, no existing `ROUND_*_REPORT.md` edited.

## What was pinned
Two of the 5 tests in `tests/test_pad_zero_copper.py` got exact pins (all existing assertions kept); values derived by running the code via the test helpers.

1. `test_solid_pad_still_reports_line_through_center` (L81):
   - Added full `findings[0].to_dict()` pin:
     - Top level: `kind` = `FOREIGN_NET_SHORT`, `message` = `"异网元素 LINE 'SIG' 与 PAD 'GND' 接触/重叠（间距 -21 mil）"`, `net` = `SIG`, `x` = `115.0`, `y` = `100.0`, `level` = `HARD`.
     - `detail`: `kind_a` = `LINE`, `primitive_id_a` = `line0`, `net_a` = `SIG`, `layer_a` = `1`, `layers_a` = `[1]`, `center_a` = `[115.0, 100.0]`, `kind_b` = `PAD`, `primitive_id_b` = `p0`, `net_b` = `GND`, `layer_b` = `12`, `layers_b` = `[1]`, `center_b` = `[100.0, 100.0]`, `clearance` = `-21.0`, `threshold` = `6.0`, `level` = `HARD`, `level_before` = `HARD`, `pour_clearance` = `6.0`.
     - Co-island / disposition: `co_island` = `True`, `island_n_labels` = `2`, `island_size` = `2`, `multi_label_island` = `True`, `pour_outline_unresolved` = `False`, `evidence_tags` = `["multi_label_copper_island"]`, `disposition` = `multi_label_island_review`, `disposition_tag` = `multi_label_island_review`, `disposition_rule` = `MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`, `disposition_changed` = `False`, `level_after` = `HARD`.
     - `disposition_predicate`: `island_connected` = `True`, `island_distinct_labels` = `2`, `island_size` = `2`, `contains_pour` = `False`, `pour_id` = `None`, `foreign_kind` = `""`, `foreign_fully_inside_pour` = `False`, `containment_margin` = `None`, `pour_keepout` = `6.0`, `spacing_threshold` = `6.0`.

2. `test_zero_width_annular_ring_is_not_copper` (L91):
   - Added exact pin of the full result: `findings = check_spacing(path)`; `assert findings == [], findings` (code returns an empty list for the zero-width annular ring).
   - Existing `assert [e for e in load_elements(path) if e.kind == "PAD"] == []` and `assert check_spacing(path) == []` kept.

## Verification
- Code commit: `780bd11` (`test(pad_zero_copper): pin solid and zero-copper findings exactly`, +52 lines, tests only).
- Coordinator re-ran `tests/test_pad_zero_copper.py`: 5 passed.
- Worker died after writing the report body, before this section and the report commit; coordinator completed the tail (2026-12-23).

## EF proposal
- Target `tests/test_arc_polyline.py` (5 tests, 0 exact pins per EB audit): pin `test_quarter_arc_preserves_endpoints_and_midpoint` and `test_negative_sweep_uses_the_clockwise_side_of_the_chord` exactly.
