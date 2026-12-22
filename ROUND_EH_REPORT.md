# Round EH Report

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `dedfb16` (`dedfb1692f6a63b98bb912f245fedcd898f82294`)
- Scope: tests only; no production code change, no push, no existing `ROUND_*_REPORT.md` edited.

## Step 1: baseline test run
- Command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_transform_matrix.py -q`
- Result: `5 passed in 0.08s` (0 skipped).

## Pins added (`tests/test_transform_matrix.py`)
1. `test_expected_values_for_asymmetric_point` (L43): replaced the two per-coordinate `math.isclose(...)` checks with an exact tuple equality pin `assert got == expected` for all 5 cases. Values verified by running the code:
   - rotation 0, no mirror: `(103.0, -33.0)`
   - rotation 0, mirror: `(97.0, -33.0)`
   - rotation 90, no mirror: `(93.0, -37.0)`
   - rotation 90, mirror: `(93.0, -43.0)`
   - rotation 180, no mirror: `(97.0, -47.0)`
   (Matches the EG proposal; exact-pin replacement of the isclose checks on the same values.)
2. `test_mirror_twice_is_identity` (L63): replaced the two per-coordinate `math.isclose(...)` checks with an exact tuple equality pin `assert p2 == (x, y)` for all 3 points (`(3.0, 7.0)`, `(-11.5, 4.25)`, `(2.5, -9.75)`) across all 3 transforms (`c1_transform`, `c2_transform`, `c4_transform`). Exact-pin replacement of the isclose checks on the same values.

## Verification result
- Post-edit command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_transform_matrix.py -q`
- Result: `5 passed in 0.07s` (0 skipped).
- Code commit: `8adb772f4735d18b072bb3f26c9bc4a706afb283` (`test(transform_matrix): pin asymmetric and mirror results exactly`), touching only `tests/test_transform_matrix.py`.

## EI proposal (proposal only, no code change)
- Next file: `tests/test_demo_fixture.py` (from EB audit table; not among the done files: test_check1, test_report_html, test_pad_hole_geometry, test_pad_zero_copper, test_arc_polyline, test_pad_geometry, test_transform_matrix).
- At most 2 specific tests to pin next (names from `grep -n "def test_" tests/test_demo_fixture.py`):
  1. `test_fixture_parses` (L16): currently asserts only `DOCHEAD` and `WIRE` counts; add an exact full `inventory(FIXTURE)` dict pin derived by running the code.
  2. `test_demo_placements` (L22): currently checks only `r1` and `d1` poses; add exact full placements/full per-part tuple pins for all parts derived by running the code.
