# Round AA Report — thin-kind mutation: PICKPLACE_POSITION_DEVIATION

Baseline: 6809541. Scope: PICKPLACE_POSITION_DEVIATION only (emitter in
`src/geotruth/check4.py` around line 1350). Small steps, commit before
report, no push. No fixture or src edits; full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1350`
  (`"PICKPLACE_POSITION_DEVIATION"`), triggered when
  `deviation > tolerance` (`hypot(delta_x, delta_y)`), detail has
  `designator`, `source_mm`, `file_mm`, `delta_x_mm`, `delta_y_mm`,
  `deviation_mm`, `tolerance_mm`.
- Existing test hit: `tests/test_check4.py:237`
  `test_small_pick_place_deviation_is_reported` (presence plus
  `deviation_mm` ~0.5 only; no exact kind/severity/detail/message
  regression).
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  `18 check4 tests passed`.

## Step 2 — Mutation check (temp copies only)
- In a temp copy of production fixtures, mutate PnP D1 X from
  `5.25mm` to `5.75mm` -> 1 finding `PICKPLACE_POSITION_DEVIATION`,
  detail `source_mm [5.24957, -5.828015]`, `file_mm [5.75, -5.828]`,
  `deviation_mm 0.50043`, `tolerance_mm 0.01` (baseline 0 hits).
- Perturbation: restore the pick-place D1 X to the source PCB value
  `5.25mm` in the same temp copy -> `PICKPLACE_POSITION_DEVIATION`
  count 1 -> 0, total findings 0. Condition no longer holds and the
  finding disappears.
- MUTATION_CHECK=PASS; no defect, no src change needed.

## Step 3 — Dedicated exact regression
- Added `test_pick_place_position_deviation_detail_exact_kind_and_fields`
  to `tests/test_check4.py`, asserting: exactly 1 hit; `kind` ==
  `PICKPLACE_POSITION_DEVIATION`; `"severity" not in hit` and
  `normalize_level == "HARD"`; `net` is None; exact `x`/`y`; exact
  `detail` dict with all seven fields; exact message
  `坐标文件中 D1 的位置偏离源工程（5.250,-5.828 mm → 5.750,-5.828 mm）`.
- The script's `__main__` runner discovers `test_*` via
  `sorted(globals())`; the new test is auto-listed and printed count
  is updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `19 check4 tests passed`.
- Commit (test only; src unchanged): bd29241, author
  caiminqian/caiminqian@gmail.com. No push.

## Step 4 — Counts and next queue
- `tests/test_check4.py`: 18 -> 19 tests; touched script rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: `DRILL_HOLE_EXTRA` in `src/geotruth/check4.py`; existing
  test `test_extra_drill_hole_is_reported` only checks `center_mm` and
  absence of `DRILL_HOLE_MISSING`, lacking an exact
  kind/severity/detail/message regression.
