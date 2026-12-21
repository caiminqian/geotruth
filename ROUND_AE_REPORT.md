# Round AE Report — GERBER_PAD_EXTRA thin-kind mutation round

Baseline `edc53c1`. Scope: `GERBER_PAD_EXTRA` only (emitter `src/geotruth/check4.py`).

## Step 1 — existing hits and baseline run

- Existing test hits in `tests/test_check4.py`: `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`,
  `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`,
  `test_top_pad_findings_are_not_duplicated` (none asserted exact kind/severity/detail/message).
- Emitter: `src/geotruth/check4.py:1131`; sort_order entry line 1428.
- `python3 tests/test_check4.py` → `22 check4 tests passed`, rc=0.

## Step 2 — mutation check (temp copy only)

- Temp copy of `tests/fixtures/production`; perturbed `Gerber_TopLayer.GTL` by injecting an
  extra Pad stroke `G01X100000Y-582807D03*` before `G04 Via Start*`.
- Mutated: `total_findings=1`, exactly 1 `GERBER_PAD_EXTRA`, layer `TOP:Top Layer`,
  `point_mm [1.0, -5.82807]`, `nearest_source_distance_mm 0.292077`.
- Restored original member bytes: extras=0, `total_findings=0`.
- Removal makes the finding disappear; no `src` defect found, no `src` changes.

## Step 3 — dedicated regression

- Added `test_gerber_pad_extra_exact_kind_severity_detail_and_message` in `tests/test_check4.py`;
  `__main__` runner auto-discovers `test_*` so count updates to 23.
- Asserts exact kind, HARD via `normalize_level`, no top-level `severity`, `net None`,
  `x=1.0`, `y=-5.82807`, exact `detail` dict, exact message.
- `python3 tests/test_check4.py` → `23 check4 tests passed`, rc=0.
- Commit `87c42ad` (author `caiminqian <caiminqian@gmail.com>`).

## Counts

- check4 tests before: 22; after: 23 (+1).
- `GERBER_PAD_EXTRA` exact-kind regression tests: 1 (new).
- Full test suite not run (coordinator verifies); no other changes.

## Next queue

- Next thin kind lacking any exact-kind regression: `FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING`
  (emitter `src/geotruth/check3.py:575`; zero test references).
