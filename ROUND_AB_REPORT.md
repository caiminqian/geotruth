# Round AB Report — thin-kind mutation: DRILL_HOLE_EXTRA

Baseline: be700ca. Scope: DRILL_HOLE_EXTRA only (emitter in
`src/geotruth/check4.py:1409`). Small steps, commit before report, no push.
No fixture or src edits; full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1409` (`"DRILL_HOLE_EXTRA"`), triggered
  when a drill point's nearest source hole distance `> tolerance`; detail
  has `source`, `center_mm`, `diameter_mm`, `nearest_source_distance_mm`.
- Existing test hit: `tests/test_check4.py:510`
  `test_extra_drill_hole_is_reported` (presence plus `center_mm` only;
  no exact kind/severity/detail/message regression).
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  `19 check4 tests passed`.

## Step 2 — Mutation check (temp copies only)
- In a temp copy of production fixtures, add `X1.0Y1.0` to
  `Drill_PTH_Through.DRL` -> 1 `DRILL_HOLE_EXTRA` finding: detail
  `source "drill"`, `center_mm [1.0, 1.0]`, `diameter_mm 0.508`,
  `nearest_source_distance_mm 7.008923`; `"severity" not in hit`,
  `normalize_level == "HARD"`; baseline 0 findings.
- Perturbation: remove that added hole from the same temp copy -> extras
  1 -> 0, total findings 0. Condition no longer holds and the finding
  disappears.
- MUTATION_CHECK=PASS; no defect, no src change needed.

## Step 3 — Dedicated exact regression
- Added `test_extra_drill_hole_exact_kind_severity_detail_and_message`
  to `tests/test_check4.py`, asserting: exactly 1 hit and it is the only
  finding; `kind` == `DRILL_HOLE_EXTRA`; `"severity" not in hit` and
  `normalize_level == "HARD"`; `net`/`x`/`y` are None; exact `detail`
  dict `{source: "drill", center_mm: [1.0, 1.0], diameter_mm: 0.508,
  nearest_source_distance_mm: 7.008923}`; exact message
  `钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔`.
- The script's `__main__` runner discovers `test_*` via
  `sorted(globals())`; the new test is auto-listed and count is updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `20 check4 tests passed`.
- Commit (test only; src unchanged): 7b649f7, author
  caiminqian/caiminqian@gmail.com. No push.

## Step 4 — Counts and next queue
- `tests/test_check4.py`: 19 -> 20 tests; touched script rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: `GERBER_PAD_MISSING` in `src/geotruth/check4.py`; existing
  tests only check presence/layer prefix, lacking an exact
  kind/severity/detail/message regression.
