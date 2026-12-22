# Round ED Report

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `110b8c7` (`docs: add Round EC report`)
- Scope: tests only (`tests/test_pad_hole_geometry.py`); no production change, no test change beyond the pinned code commit `cbbaa5d`, no push, no existing `ROUND_*_REPORT.md` edited.

## Code commit
- Commit: `cbbaa5d` — `test(pad_hole_geometry): pin short and spacing findings exactly`
- Diff: +100 lines, `tests/test_pad_hole_geometry.py` only (no other file touched).

## What was pinned
Commit `cbbaa5d` added exact `findings[0].to_dict()` pins to two tests in `tests/test_pad_hole_geometry.py` (all prior assertions kept):

1. `test_line_crossing_annular_copper_is_a_short`
   - Full serialized findings pin: `kind` = `FOREIGN_NET_SHORT`, `message` = `"异网元素 PAD 'GND' 与 LINE 'SIG' 接触/重叠（间距 -2 mil）"`, `net` = `GND`, `x` = `0.0`, `y` = `0.0`, `level` = `HARD`.
   - `detail` pinned exactly: `kind_a` = `PAD`, `primitive_id_a` = `pad`, `net_a` = `GND`, `layer_a` = `1`, `layers_a` = `[1]`, `center_a` = `[0.0, 0.0]`, `kind_b` = `LINE`, `primitive_id_b` = `line`, `net_b` = `SIG`, `layer_b` = `1`, `layers_b` = `[1]`, `center_b` = `[0.0, 10.5]`, `clearance` = `-2.0`, `threshold` = `6.0`, `level` = `HARD`, `level_before` = `HARD`, `pour_clearance` = `6.0`.
   - Co-island / disposition fields pinned exactly: `co_island` = `True`, `island_n_labels` = `2`, `island_size` = `2`, `multi_label_island` = `True`, `pour_outline_unresolved` = `False`, `evidence_tags` = `["multi_label_copper_island"]`, `disposition` = `multi_label_island_review`, `disposition_tag` = `multi_label_island_review`, `disposition_rule` = `MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`, `disposition_changed` = `False`, `level_after` = `HARD`.
   - `disposition_predicate` pinned exactly: `island_connected` = `True`, `island_distinct_labels` = `2`, `island_size` = `2`, `contains_pour` = `False`, `pour_id` = `None`, `foreign_kind` = `""`, `foreign_fully_inside_pour` = `False`, `containment_margin` = `None`, `pour_keepout` = `6.0`, `spacing_threshold` = `6.0`.

2. `test_line_in_hole_close_to_copper_is_spacing_not_short`
   - Full serialized findings pin: `kind` = `SPACING_VIOLATION`, `message` = `"异网间距 0.084 mil 小于阈值 6 mil：'GND' 的 PAD 与 'SIG' 的 LINE"`, `net` = `GND`, `x` = `0.0`, `y` = `0.0`, `level` = `HARD`.
   - `detail` pinned exactly: `kind_a` = `PAD`, `primitive_id_a` = `pad`, `net_a` = `GND`, `layer_a` = `1`, `layers_a` = `[1]`, `center_a` = `[0.0, 0.0]`, `kind_b` = `LINE`, `primitive_id_b` = `line`, `net_b` = `SIG`, `layer_b` = `1`, `layers_b` = `[1]`, `center_b` = `[0.0, 7.9]`, `clearance` = `0.084`, `threshold` = `6.0`, `level` = `HARD`, `level_before` = `HARD`, `pour_clearance` = `6.0`.
   - Co-island / disposition fields pinned exactly: `co_island` = `False`, `island_n_labels` = `None`, `island_size` = `None`, `multi_label_island` = `False`, `pour_outline_unresolved` = `False`, `evidence_tags` = `[]`, `disposition` = `foreign_net_hard`, `disposition_tag` = `foreign_net_hard`, `disposition_rule` = `FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING`, `disposition_changed` = `False`, `level_after` = `HARD`.
   - `disposition_predicate` pinned exactly: `island_connected` = `False`, `island_distinct_labels` = `None`, `island_size` = `None`, `contains_pour` = `False`, `pour_id` = `None`, `foreign_kind` = `""`, `foreign_fully_inside_pour` = `False`, `containment_margin` = `None`, `pour_keepout` = `6.0`, `spacing_threshold` = `6.0`.

## Verification
- Coordinator re-ran `tests/test_pad_hole_geometry.py` twice: `9 passed` both times.
- Already synced to GitHub (coordinator verified, `ok=1`).

## EE proposal
- Target file: `tests/test_pad_zero_copper.py` (5 tests, 0 exact pins per Round EB audit table).
- Two specific tests to pin next (keeping all existing assertions):
  1. `test_solid_pad_still_reports_line_through_center` — pin the full serialized finding (`to_dict()`).
  2. `test_zero_width_annular_ring_is_not_copper` — pin the exact full result (`check_spacing(path) == ...`).
