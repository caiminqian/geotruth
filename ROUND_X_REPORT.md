# Round X Report — thin-kind mutation: PICKPLACE_DEVICE_MISSING

Baseline: 862b318. Scope: PICKPLACE_DEVICE_MISSING only (emitter in
`src/geotruth/check4.py` around line 1327). Small steps, commit before
report, no push. No fixture or src edits; full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1327` (`"PICKPLACE_DEVICE_MISSING"`),
  message `坐标文件中没有源工程器件 {designator} 的装配位置`, detail
  `{"designator": designator, "source": "pcb"}`.
- Existing test hit: `tests/test_check4.py:204`
  `test_extra_pick_place_designator_is_reported` (absence assertion only);
  no exact-kind regression.
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  `15 check4 tests passed`.
## Step 2 — Mutation check (temp copies only)
- In a temp copy of production, remove the PickAndPlace R1 row -> 1
  finding: `PICKPLACE_DEVICE_MISSING`, detail
  `{"designator": "R1", "source": "pcb"}`.
- Perturbation: supply the missing pick-place entry by restoring the
  original R1 row in the same temp copy -> `PICKPLACE_DEVICE_MISSING`
  count 1 -> 0, total findings 0. Condition no longer holds and finding
  disappears.
- MUTATION_OK; no defect, no src change needed.
## Step 3 — Dedicated exact regression
- Added `_mutate_pnp_deleting` and
  `test_pick_place_device_missing_detail_exact_kind_and_fields` to
  `tests/test_check4.py`, asserting: exactly 1 hit; `kind` ==
  `PICKPLACE_DEVICE_MISSING`; `"severity" not in hit` (check4/check1
  Finding has no severity field) and `normalize_level == "HARD"`;
  `net`/`x`/`y` are None; exact `detail` ==
  `{"designator": "R1", "source": "pcb"}`; exact message
  `坐标文件中没有源工程器件 R1 的装配位置`.
- The script's `__main__` runner discovers `test_*` via `sorted(globals())`;
  the new test is auto-listed and printed count is updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `16 check4 tests passed`.
- Commit (test only; src unchanged): 9293515, author
  caiminqian/caiminqian@gmail.com. No push.
## Step 4 — Counts and next queue
- `tests/test_check4.py`: 15 -> 16 tests; touched script rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: `BOM_DEVICE_EXTRA` in `src/geotruth/check4.py`
  (emitter around L1306); existing test only asserts absence in
  `test_deleting_bom_line_reports_missing_device`, no exact
  kind/severity/detail/message regression yet.
