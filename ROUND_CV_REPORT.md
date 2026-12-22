# Round CV Report

## Baseline

Commit: `29e1052` (docs: add Round CU report). CV opencode dispatch
(run_round_cv.sh, pack2) died silently after two file reads, no
commit/report; coordinator completed this small round directly.

## Probe

Two separate processes, byte-identical JSON, over the mutated top-pad
pack in `test_top_pad_findings_are_not_duplicated`: exactly 2 findings
total — 1 GERBER_PAD_MISSING (D1 pad 2, GND, nearest_distance_mm
0.100001) and 1 GERBER_PAD_EXTRA (point [4.59956, -5.82807],
nearest_source_distance_mm 0.100001), both layer `TOP:Top Layer`.

## Change

Edited `tests/test_check4.py` only: replaced the grouping assert
`all(f["detail"]["layer"].startswith("TOP:") ...)` with exact full
finding dict pins for missing and extras, keeping the count asserts.
No production code changed.

## Verification

- `tests/test_check4.py`: 23 passed.

## Commit

`3fdec72` test(check4): pin top-pad missing/extra findings exactly

## Audit for Round CW

- No `all(` grouping asserts remain in `tests/test_check4.py`.
- Remaining `set(` subset asserts: line 151 and 430
  `set(copper) == {"Gerber_TopLayer.GTL", "Gerber_BottomLayer.GBL"}`,
  lines 433 and 539 `set(result["package"]["gerber"]["copper_files"])`
  same pair. Baseline test (line ~146) already pins copper_files as an
  exact ordered list, so the set() forms are weaker duplicates.
- `sorted(` at line 742 is the test runner, not an assert.

## CW Proposal

Queue C next step: probe `result["copper_layers"]` (full list) and
`result["package"]["gerber"]` in two byte-identical processes for the
baseline pack; replace the four `set(` asserts with exact pins
(copper_layers member order / full layer dicts where stable, ordered
copper_files list), keeping surrounding asserts. Then audit remaining
subset asserts (`in` / key-count) in `tests/test_check4.py` for CX.
