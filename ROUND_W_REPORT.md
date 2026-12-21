# Round W Report — thin-kind mutation: BOM_DEVICE_MISSING

Baseline: cfcf251. Scope: BOM_DEVICE_MISSING only (emitter in
`src/geotruth/check4.py` around line 1298). Small steps, commit before
report, no push. No fixture or src edits; full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1298` (`"BOM_DEVICE_MISSING"`), message
  `BOM 中没有源工程器件 {designator} 的位号`, detail
  `{"designator": designator, "source": "pcb"}`.
- Existing test hit: `tests/test_check4.py:154`
  `test_deleting_bom_line_reports_missing_device` (behavioral only).
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  `14 check4 tests passed`.
## Step 2 — Mutation check (temp copies only)
- In a temp copy of production, delete the BOM R1 line -> 1 finding:
  `BOM_DEVICE_MISSING`, detail `{"designator": "R1", "source": "pcb"}`,
  message `BOM 中没有源工程器件 R1 的位号`.
- Perturbation: supply the missing device by restoring the original BOM R1
  line in the same temp copy -> `BOM_DEVICE_MISSING` count 1 -> 0,
  total findings 0. Condition no longer holds and finding disappears.
- MUTATION_OK; no defect, no src change needed.
## Step 3 — Dedicated exact regression
- Added `test_bom_device_missing_detail_exact_kind_and_fields` to
  `tests/test_check4.py`, asserting: exactly 1 hit; `kind` ==
  `BOM_DEVICE_MISSING`; `"severity" not in serialized` (check4/check1
  Finding has no severity field) and `normalize_level == "HARD"`;
  `net`/`x`/`y` are None; exact `detail` ==
  `{"designator": "R1", "source": "pcb"}`; exact message
  `BOM 中没有源工程器件 R1 的位号`.
- The script's `__main__` runner discovers `test_*` via `sorted(globals())`;
  the new test is auto-listed and the printed count is updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `15 check4 tests passed`.
- Commit (test only; src unchanged): 49830fa, author
  caiminqian/caiminqian@gmail.com. No push.
## Step 4 — Counts and next queue
- `tests/test_check4.py`: 14 -> 15 tests; touched script rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: `PICKPLACE_DEVICE_MISSING` in `src/geotruth/check4.py`
  (emitter around L1327); existing test only asserts absence/presence in
  `test_small_pick_place_deviation_is_reported`, no exact
  kind/severity/detail/message regression yet.
