# Round BA Report (baseline 7aecb3e)

## Baseline
- `tests/test_inject.py` + `tests/test_sixlayer_v2.py` via
  `/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest ... -q`:
  19 passed (11 + 8), rc=0.
- Direct `python3 tests/test_inject.py`: 11 PASS lines, rc=0.
- `tests/test_sixlayer_v2.py` has 8 `test_*` functions (pytest runs all 8;
  direct invocation defines them without a built-in runner).
- Loose assertions targeted (the last 2 `any(` matches in `tests/*.py`):
  - `tests/test_inject.py:365`: `assert not any(line.split("\t")[3] == "D1" for line in mutated[1:])`
  - `tests/test_sixlayer_v2.py:39`: `assert not any(e.net == "" for e in elements)`

## Probe evidence (/tmp/ba_probe.py)
Imported both test modules via `importlib` and reused their fixtures/helpers
(`inject.inject_all`, `load_elements`); no values guessed.
- inject `delete_bom_row` (1 case, `case_id=package_drift-01`):
  - `mutated` rows = 2, data rows `mutated[1:]` = 1.
  - column-3 values = `["R1"]` (set `{"R1"}`, D1 count 0, R1 count 1).
- sixlayer fixture `fixed-node-6l.epru`:
  - total elements = 68, kinds = `{"PAD": 64, "POUR": 4}`.
  - 22 distinct nets, exact counts:
    `3V3:9, 5V:14, GND:21, GPIO2:1, GPIO6:1, GPIO10:1, GPIO11:1, GPIO12:1,
    GPIO13:1, GPIO14:1, GPIO15:1, GPIO16:1, GPIO17:1, GPIO18:1, GPIO21:1,
    LED_CHAIN1:2, LED_CHAIN2:2, LED_DIN:2, SCL:2, SDA:2, SPK_N:1, SPK_P:1`.
  - empty-net count = 0 (no `""` key).
- No unexpected probe values.

## Changes (commit 777d856)
- `tests/test_inject.py` (`test_package_drift_cases_copy_full_package_and_mutate_one_file`,
  `delete_bom_row` branch): replaced `not any(...)` with explicit data-row
  count `assert len(data_rows) == 1` and exact designator list
  `assert designators == ["R1"]`, both with failure messages.
- `tests/test_sixlayer_v2.py` (`test_sixlayer_loads_all_connected_pads_and_pour_polys`):
  added `Counter` import; replaced `not any(e.net == "")` with
  `assert len(elements) == 68` and exact `net_counts == expected_net_counts`
  (22 nets, full counts above), with failure messages.

## Verification
- `tests/test_inject.py`: 11 passed, rc=0 (direct runner 11 PASS, rc=0).
- `tests/test_sixlayer_v2.py`: 8 passed, rc=0.
- Combined: 19 passed, rc=0 (counts unchanged from baseline).
- `grep -rn "any(" tests/*.py`: 0 matches (rc=1).
- Diff scope: only `tests/test_inject.py` and `tests/test_sixlayer_v2.py`
  (25 insertions, 2 deletions); no `src/` or other tests touched; no push.

## Commits
- `777d856` Tighten last loose any() assertions in inject and sixlayer tests
  (author caiminqian <caiminqian@gmail.com>; two test files only).
- ROUND_BA_REPORT.md committed separately (author caiminqian <caiminqian@gmail.com>).

## Propose next
- `tests/*.py` now has zero `any(` matches; next small scoped round could
  audit remaining existence-only assertions or `detail.get` usages, with
  probe-based exact values and no changes outside named files/assertions.


