# Round AB Report — thin-kind mutation: DRILL_HOLE_EXTRA

Baseline: 7b649f7 (test commit already landed). Scope: DRILL_HOLE_EXTRA
only (emitter in `src/geotruth/check4.py`, ~line 1404). Small steps, report
only, no src/fixture edits, full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1404` (`"DRILL_HOLE_EXTRA"`), triggered
  when a drill point's nearest source hole distance exceeds tolerance.
  detail has `source` ("drill"), `center_mm`, `diameter_mm`,
  `nearest_source_distance_mm`; no `severity` key, `net`/`x`/`y` None.
- Existing test hit: `tests/test_check4.py:510`
  `test_extra_drill_hole_is_reported` (presence plus `center_mm` and
  absence of `DRILL_HOLE_MISSING`; no exact kind/severity/detail/message
  regression before this round).
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  19 -> 20 check4 tests passed.


## Step 2 — Mutation check (temp copies only)
- Copied `tests/fixtures/production` to a temp dir; never edited
  fixtures or src.
- Baseline temp copy: `DRILL_HOLE_EXTRA` count 0.
- Mutation: inserted `X1.0Y1.0` before `M30` in
  `Drill_PTH_Through.DRL` -> count 1 (condition holds, finding
  emitted).
- Perturbation: removed the inserted `X1.0Y1.0` line from the same
  temp copy -> count 0 (condition no longer holds, finding
  disappears).
- Result: baseline_extra 0 -> mutated_extra 1 -> perturbed_extra 0.
- MUTATION_CHECK=PASS; no defect, no src change needed.
## Step 2 — Mutation check (temp copies only)
- In a temp copy, adding `X1.0Y1.0` (hole) before `M30` in
  `Drill_PTH_Through.DRL` yields exactly 1 `DRILL_HOLE_EXTRA`, detail
  `source=drill`, `center_mm=[1.0,1.0]`, `diameter_mm=0.508`,
  `nearest_source_distance_mm=7.008923`; no `severity` key,
  `normalize_level` HARD, `net`/`x`/`y` None, exact message
  `钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔`.
- Baseline pack yields no `DRILL_HOLE_EXTRA`.
- MUTATION_CHECK=PASS; no defect, no src change needed.

## Step 3 — Dedicated exact regression
- `test_extra_drill_hole_exact_kind_severity_detail_and_message` added to
  `tests/test_check4.py` (commit 7b649f7). It mutates a zip copy by
  inserting `X1.0Y1.0\n` before `M30`, asserts exactly 1 finding, exact
  `kind`, `"severity" not in hit`, `normalize_level == "HARD"`,
  `net`/`x`/`y` None, exact `detail` dict with all four fields, and exact
  message.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `20 check4 tests passed`. Coordinator verified 18/18 scripts rc=0.
- Commit (test only; src unchanged): 7b649f7, author
  caiminqian/caiminqian@gmail.com. No push.


## Step 3 — Dedicated exact regression
- Added `test_extra_drill_hole_exact_kind_severity_detail_and_message`
  in `tests/test_check4.py` (commit 7b649f7, test only; src
  unchanged).
- Assertions: exactly 1 finding and it is the only finding; exact
  `kind == "DRILL_HOLE_EXTRA"`; `"severity" not in hit`;
  `normalize_level(hit) == "HARD"`; `net`/`x`/`y` all None; exact
  detail `{source: "drill", center_mm: [1.0, 1.0],
  diameter_mm: 0.508, nearest_source_distance_mm: 7.008923}`; exact
  message `钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔`.
- Runner: `tests/test_check4.py` `__main__` discovers `test_*` via
  `sorted(globals())`; new test is listed and count updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `20 check4 tests passed` (was 19 before new test).

## Step 4 — Counts and next queue
- `tests/test_check4.py`: 19 -> 20 tests; touched script rc=0.
- Commit 7b649f7 (test) author caiminqian <caiminqian@gmail.com>;
  no push. Full suite not run (coordinator verifies).
- Next queue: `DRILL_HOLE_MISSING` in `src/geotruth/check4.py`;
  existing test `test_deleted_drill_holes_reports_missing` checks only
  detail subfields and summary, lacking a dedicated exact
  kind/severity/detail/message regression.
## Step 4 — Counts and next queue
- `tests/test_check4.py`: 19 -> 20 tests; touched script rc=0;
  coordinator verified 18/18 scripts rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: grepped finding kinds in `src/geotruth/check{1,2,3,4}.py`
  against `tests/*.py`. Kinds with no exact-kind regression remain:
  `DRILL_HOLE_MISSING` (existing tests only check count/kind/absence of
  extra; no exact detail/message), and `GERBER_PAD_MISSING` /
  `GERBER_PAD_EXTRA` (tests only check designator/layer and counts).
  Next thin kind: `DRILL_HOLE_MISSING` in `src/geotruth/check4.py`.
