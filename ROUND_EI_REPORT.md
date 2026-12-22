# Round EI Report

## Baseline and scope
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `e11d55f`
- Scope: finish only. No production change, no push, no existing `ROUND_*_REPORT.md` edited.
- Only file changed: `tests/test_demo_fixture.py` (+46 lines), work originally left
  uncommitted by the EI worker.

## What was pinned in each test
### `test_fixture_parses`
- Kept the existing assertions and added an exact full inventory dict pin (21 keys):
  `DOCHEAD 14, META 13, TABLE 1, ATTR 233, CANVAS 7, PART 5, ELE_PLACEHOLDER 35,
  OBJ 1, PIN 6, RECT 1, POLY 24, LAYER 109, ACTIVE_LAYER 2, FILL 12, PAD 4,
  PREFERENCE 1, LAYER_PHYS 8, BLOB 1, COMPONENT 6, WIRE 3, LINE 3`.

### `test_demo_placements`
- Kept the existing assertions and added an exact full placements list pin (5 entries,
  `(part_id, x, y, rotation, mirror)`):
  - `pid8a0e77bacb214e` at `(0.0, 0.0, 0.0, False)`
  - `0603WAF1002T5E.1` at `(300.0, 300.0, 0.0, False)`
  - `KT-0603R.1` at `(500.0, 300.0, 180.0, False)`
  - `pid8a0e77bacb214e` at `(280.0, 300.0, 0.0, False)`
  - `pid8a0e77bacb214e` at `(520.0, 300.0, 0.0, False)`
- Added a per-part dict pin grouping the same entries: `pid8a0e77bacb214e` x3,
  `0603WAF1002T5E.1` x1, `KT-0603R.1` x1.

## Verification
- Re-ran:
  `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_demo_fixture.py -q`
- Result: `2 passed in 0.06s`.
- Code commit: `da98742` (`da98742a9eb842a3003ee8bda0a017945211d6b7`),
  message `test(demo_fixture): pin inventory and placements exactly`,
  containing only `tests/test_demo_fixture.py`.

## EJ proposal (proposal only, no code change)
- Source: EB audit table in `ROUND_EB_REPORT.md`, excluding done files
  (`test_check1`, `test_report_html`, `test_pad_hole_geometry`, `test_pad_zero_copper`,
  `test_arc_polyline`, `test_pad_geometry`, `test_transform_matrix`, `test_demo_fixture`).
- Target file: `tests/test_inject.py` (11 tests, 2 `== {` occurrences; low exact-dict
  pin density relative to test count). Both proposed tests currently compare run A to
  run B rather than pinning an absolute expected manifest/artifact result.
- At most 2 specific tests to pin next:
  1. `test_same_seed_manifest_and_artifacts_are_deterministic` (L107): add an exact full
     manifest dict pin for `inject_all(..., seed=1234)` (seed, schema_version,
     sample_counts, case ids, artifact paths/bytes/sha256) plus the 25 case
     ids/targets/magnitudes, so identical regressions in both runs cannot pass.
  2. `test_different_seed_is_recorded_without_changing_artifacts` (L172): add an exact
     full manifest pin for seeds 10 and 11 (including generator_seed values 10/11) and
     verify the artifact sha set equals the literal expected bytes/sha records.
