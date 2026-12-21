# Round BM Report

Baseline: `59d79cd` (master). Working dir: `~/workspace/jlceda-ai-competition/geotruth`.

Scope: only `tests/test_check2.py`, at most the 3 loose `kinds` membership assertions at approx L253, L261, L279. Fixture membership asserts at L482/L484 untouched. No `src/` or other test changes; no push.

## 1. Baseline

Command:
`TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q`

Result: `18 passed in 1.88s`, RC=0.

## 2. Audit of sites

- L253 `test_swapping_d1_pin_numbers_is_found`: `assert "PIN_FUNCTION_MISMATCH" in kinds or "POLARITY_NET_SUSPECT" in kinds, kinds`.
- L261 `test_mutated_pad_number_breaks_number_set`: `assert "PIN_PAD_NUMBER_MISMATCH" in kinds, kinds`.
- L279 `test_symmetric_resistor_number_swap_is_not_an_error`: `assert "PIN_FUNCTION_MISMATCH" not in _error_kinds(result)` followed by `assert _error_kinds(result) == []`.

## 3. Probe evidence

Probe script: `/dev/shm/bm_probe.py`, imports `tests/test_check2.py` helpers and calls `check_pin_mapping` on the same three mutations. Run in two fresh processes with `TMPDIR=/dev/shm/geotruth-tmp`; outputs sorted-key JSON, diff empty (`DIFF_EMPTY`), RC=0 both.

Observed exact `_error_kinds` ordered lists:
- swap D1 pins: `["PIN_FUNCTION_MISMATCH", "PIN_FUNCTION_MISMATCH", "POLARITY_NET_SUSPECT"]`
- mutate D1 pad 2→3: `["PIN_PAD_NUMBER_MISMATCH"]`
- swap R1 pins: `[]`

Both runs byte-identical; all three are deterministic ordered lists.

## 4. Changes

All three sites tightened to exact ordered lists; failure messages kept where present (`kinds` / `result["findings"]`).

- L253: replaced or-form with `assert kinds == ["PIN_FUNCTION_MISMATCH", "PIN_FUNCTION_MISMATCH", "POLARITY_NET_SUSPECT"], kinds` (multi-line).
- L261: `assert kinds == ["PIN_PAD_NUMBER_MISMATCH"], kinds`.
- L279: removed the now-redundant `"PIN_FUNCTION_MISMATCH" not in _error_kinds(result)` line; kept the stronger `assert _error_kinds(result) == [], result["findings"]` (exact empty list subsumes the absence check, no weakening).

L482/L484 fixture membership asserts untouched.

## 5. Verification

Re-ran same command after edits:
`18 passed in 2.20s`, RC=0. Count unchanged (18), rc=0.

## 6. Commits

- `e80a054` `test(check2): tighten kinds membership assertions to exact ordered lists` — only `tests/test_check2.py` (author `caiminqian <caiminqian@gmail.com>`).
- Report `ROUND_BM_REPORT.md` committed separately (this commit).

No push. No unrelated untracked files staged.

## 7. Propose next

Remaining module: `tests/test_check3.py` / `tests/test_check4.py` loose `kinds` membership assertions, same tighten-only-if-probe-deterministic workflow (Round BL did check1, BM did check2).

