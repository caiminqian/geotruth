# Round EG Report

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `525c2b7`
- Scope: pin exact results in `tests/test_pad_geometry.py` only; no production change; no push; no existing `ROUND_*_REPORT.md` edited.
- Code commit: `1fe1f74` (`test(pad_geometry): pin pad angle polygons exactly`), touching only `tests/test_pad_geometry.py`.

## Exact pins added
Values were derived by importing the test helpers (`_build`, `_pad_body`, `load_elements`) and printing `elements[0].points`; they were not guessed.

1. `test_pad_angle_is_applied` (L84): kept all existing rounded width/height assertions and added an exact full polygon pin:
   `assert points == ((115.0, 95.0), (115.0, 105.0), (85.0, 105.0), (85.0, 95.0))`
2. `test_relative_angle_does_not_double_pad_angle` (L101): kept all existing rounded width/height assertions and added the same exact full polygon pin:
   `assert points == ((115.0, 95.0), (115.0, 105.0), (85.0, 105.0), (85.0, 95.0))`

- Floats: the new polygon assertions pin exact `repr` float values returned by the loader (`115.0`, `95.0`, `105.0`, `85.0`); no rounding is applied to the new pins. Existing width/height assertions remain rounded to 3 decimals as before.

## Verification
- Baseline: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pad_geometry.py -q` -> `3 passed in 0.07s` (no skips).
- After pin edits: same command -> `3 passed in 0.07s` (no skips).
- Only `tests/test_pad_geometry.py` was committed for code (`1fe1f74`).

## EH proposal
- Target file: `tests/test_transform_matrix.py` (5 tests, 0 exact-dict pins in the EB audit table; excluded as already done: `test_check1`, `test_report_html`, `test_pad_hole_geometry`, `test_pad_zero_copper`, `test_arc_polyline`, `test_pad_geometry`).
- At most 2 specific tests to pin next:
  1. `test_expected_values_for_asymmetric_point` (L43): replace the per-coordinate `math.isclose(..., abs_tol=1e-9)` checks with an exact tuple equality pin for all 5 cases — `(103.0, -33.0)`, `(97.0, -33.0)`, `(93.0, -37.0)`, `(93.0, -43.0)`, `(97.0, -47.0)`.
  2. `test_mirror_twice_is_identity` (L63): pin the exact identity result (`p2 == (x, y)`) for the mirror-twice round trip on all 3 points across `c1_transform`, `c2_transform`, and `c4_transform` (e.g. `(3.0, 7.0)` returns exactly `(3.0, 7.0)`), replacing the `math.isclose` checks.
