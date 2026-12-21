# Round Y Report — thin-kind mutation: BOM_DEVICE_EXTRA

Baseline: 5ed6361. Scope: BOM_DEVICE_EXTRA only (emitter in
`src/geotruth/check4.py` around line 1306). Small steps, commit before
report, no push. No fixture or src edits; full suite not run.

## Step 1 — Existing hits, emitter, baseline test
- Emitter: `src/geotruth/check4.py:1306` (`"BOM_DEVICE_EXTRA"`),
  message `BOM 中有 {designator}，但源工程 PCB 没有该器件`, detail
  `{"designator": designator, "source": "bom"}`.
- Existing test hit: `tests/test_check4.py:173`
  `test_deleting_bom_line_reports_missing_device` (absence assertion
  only); no positive exact-kind regression.
- Baseline run: `python3 tests/test_check4.py` -> rc=0,
  `16 check4 tests passed`.

## Step 2 — Mutation check (temp copies only)
- In a temp copy of production, append a fake BOM row for designator
  U99 -> 1 finding: `BOM_DEVICE_EXTRA`, detail
  `{"designator": "U99", "source": "bom"}`, message
  `BOM 中有 U99，但源工程 PCB 没有该器件`.
- Perturbation: restore the original BOM (remove the extra U99 entry)
  in the same temp copy -> `BOM_DEVICE_EXTRA` count 1 -> 0, total
  findings 0. Condition no longer holds and finding disappears.
- MUTATION_OK; no defect, no src change needed.

## Step 3 — Dedicated exact regression
- Added `_mutate_bom_add_fake` and
  `test_bom_device_extra_detail_exact_kind_and_fields` to
  `tests/test_check4.py`, asserting: exactly 1 hit; `kind` ==
  `BOM_DEVICE_EXTRA`; `"severity" not in hit` (check4/check1 Finding
  has no severity field) and `normalize_level == "HARD"`;
  `net`/`x`/`y` are None; exact `detail` ==
  `{"designator": "U99", "source": "bom"}`; exact message
  `BOM 中有 U99，但源工程 PCB 没有该器件`.
- The script's `__main__` runner discovers `test_*` via
  `sorted(globals())`; the new test is auto-listed and printed count is
  updated.
- Touched script only: `python3 tests/test_check4.py` -> rc=0,
  `17 check4 tests passed`.
- Commit (test only; src unchanged): ea5a11e, author
  caiminqian/caiminqian@gmail.com. No push.

## Step 4 — Counts and next queue
- `tests/test_check4.py`: 16 -> 17 tests; touched script rc=0.
- Full test suite not run (coordinator verifies).
- Next queue: `PICKPLACE_DEVICE_EXTRA` in `src/geotruth/check4.py`
  (emitter around L1335); existing test
  `test_extra_pick_place_designator_is_reported` only checks presence
  and detail designator, no exact kind/severity/detail/message
  regression yet.
