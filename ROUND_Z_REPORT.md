# Round Z Report — thin-kind mutation: PICKPLACE_DEVICE_EXTRA

Baseline: 091ed60. Scope: PICKPLACE_DEVICE_EXTRA only (emitter in
`src/geotruth/check4.py` around line 1335). Small steps, commit before
report, no push. No fixture or src edits; full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1335` (`"PICKPLACE_DEVICE_EXTRA"`),
  message `坐标文件中存在 {designator}，但源工程 PCB 没有该器件`,
  detail `{"designator": designator, "source": "pick_and_place"}`.
- Existing test hit: `tests/test_check4.py:271`
  `test_extra_pick_place_designator_is_reported` (presence and detail
  designator only; no exact kind/severity/detail/message regression).
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  `17 check4 tests passed`.

## Step 2 — Mutation check (temp copies only)
- In a temp copy of production fixtures, append a fake PnP row for
  designator U99 -> 1 finding: `PICKPLACE_DEVICE_EXTRA`, detail
  `{"designator": "U99", "source": "pick_and_place"}` (baseline 0 hits).
- Perturbation: remove the extra U99 entry in the same temp copy ->
  `PICKPLACE_DEVICE_EXTRA` count 1 -> 0. Condition no longer holds and
  the finding disappears.
- MUTATION_CHECK=PASS; no defect, no src change needed.

## Step 3 — Dedicated exact regression
- Added `test_pick_place_device_extra_detail_exact_kind_and_fields`
  to `tests/test_check4.py`, asserting: exactly 1 hit; `kind` ==
  `PICKPLACE_DEVICE_EXTRA`; `"severity" not in hit` and
  `normalize_level == "HARD"`; `net`/`x`/`y` are None; exact `detail`
  == `{"designator": "U99", "source": "pick_and_place"}`; exact
  message `坐标文件中存在 U99，但源工程 PCB 没有该器件`.
- The script's `__main__` runner discovers `test_*` via
  `sorted(globals())`; the new test is auto-listed and printed count
  is updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `18 check4 tests passed`.
- Commit (test only; src unchanged): 2dad6e3, author
  caiminqian/caiminqian@gmail.com. No push.

## Step 4 — Counts and next queue
- `tests/test_check4.py`: 17 -> 18 tests; touched script rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: `PICKPLACE_POSITION_DEVIATION` in
  `src/geotruth/check4.py` (emitter around L1350); existing test
  `test_small_pick_place_deviation_is_reported` only checks
  `deviation_mm` ~0.5, lacking an exact kind/severity/detail/message
  regression.
