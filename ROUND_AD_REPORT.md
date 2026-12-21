# Round AD Report — thin-kind regression: DRILL_HOLE_MISSING

Baseline: 08be87a. Scope: `DRILL_HOLE_MISSING` emitter in `src/geotruth/check4.py`
(around line 1388) only. No src change was needed.

## Step 1 — Existing coverage
- Emitter: `src/geotruth/check4.py:1388` (`_append_finding(..., "DRILL_HOLE_MISSING", ...)`).
- Existing test hits in `tests/test_check4.py`:
  - `test_deleted_drill_holes_reports_missing`
  - `test_moved_drill_holes_reports_missing_and_extra`
- Ran `python3 tests/test_check4.py` at baseline: 21 check4 tests passed, rc=0.

## Step 2 — Mutation check (temp copy only)
Perturbation: copied `tests/fixtures/production` to a temp dir and stripped
`X5.08Y-4.699\n` from `Drill_PTH_Through.DRL` and `Drill_PTH_Through_Via.DRL`
inside `Gerber_cli-demo.zip`. No fixture or src file was modified.

Result (perturbed): exactly 1 finding, kinds `['DRILL_HOLE_MISSING']`:
- kind: `DRILL_HOLE_MISSING`
- message: `源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）`
- net/x/y: `null` / `5.08` / `-4.699`
- detail: `{"designator": null, "pad": null, "source_center_mm": [5.08, -4.699], "nearest_drill_distance_mm": null}`

Control (fresh unperturbed temp copy): `findings == []`.
Removing the perturbation makes the finding disappear; trigger is exact.
No defect found; no src fix required.

## Step 3 — Dedicated exact regression
Added `test_missing_drill_hole_exact_kind_severity_detail_and_message` in
`tests/test_check4.py` (after the existing exact drill/gerber tests). It asserts:
- exactly one finding, and `result["findings"] == [hit]`
- exact `kind == "DRILL_HOLE_MISSING"`
- no `severity` key and `normalize_level(hit) == "HARD"`
- `net is None`, `x == 5.08`, `y == -4.699`
- exact `detail` dict (`designator`, `pad`, `source_center_mm`, `nearest_drill_distance_mm`)
- exact `message` string

Runner: `__main__` auto-discovers sorted `test_*` globals, so the new test is
listed automatically; count updated from 21 to 22 (`22 check4 tests passed`, rc=0).

## Step 4 — Results and counts
- Touched test script: `python3 tests/test_check4.py` → 22 check4 tests passed, rc=0.
- Full test suite not run (left to coordinator).
- Code+test commit: `86ae139` (author caiminqian/caiminqian@gmail.com).
- Report commit: this separate commit.
- Files changed: `tests/test_check4.py` (new exact regression), this report.
  `src/geotruth/check4.py` unchanged.

## Next queue
Next thin kind lacking exact-kind regression: `GERBER_PAD_EXTRA`
(emitter in `src/geotruth/check4.py`; tests cover presence/layer only, no exact
detail/message assertion). Suggested next round: Round AE on `GERBER_PAD_EXTRA`.
