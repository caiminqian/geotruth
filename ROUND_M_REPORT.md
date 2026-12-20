# Round M Report (baseline 1138bba)

## Scope
Thin-kind mutation round for `PIN_FUNCTION_MISMATCH` in check2.

## Step 1: existing hit and emitter
- Emitter: `src/geotruth/check2.py` `_detect_errors` (Finding kind
  `PIN_FUNCTION_MISMATCH`, detail designator/number/symbol_name/reference).
- Existing tests: `tests/test_check2.py` covers the kind via membership
  (`test_swapping_d1_pin_numbers_is_found`) and a combined sequence check
  (`test_polarity_net_suspect_detail_exact_kind_and_fields`), with no
  dedicated exact-kind/detail regression.
- `python3 tests/test_check2.py` pre-change: 14/14 PASS, rc=0.

## Step 3: dedicated regression test
- Added `test_pin_function_mismatch_detail_exact_kind_and_fields` plus helper
  `_replace_pin_name` in `tests/test_check2.py`. Temp copy changes D1 pin 1
  Pin Name `A` -> `Z`; asserts exact error kinds `["PIN_FUNCTION_MISMATCH"]`,
  severity `error`, net `$1N1`, exact detail dict
  `{"designator": "D1", "number": "1", "symbol_name": "Z", "reference": "A"}`,
  exact message, error_findings == 1.
- Runner lists new test; count updated 14 -> 15.
- Touched script rerun: 15/15 PASS, rc=0. Full suite not run.
- Commit (test only, no src change needed): `7e0b919`
  author `caiminqian <caiminqian@gmail.com>`. No push.

## Step 2: mutation check (temp copies only)
- Temp schematic copy with D1 pin-number swap `1`<->`2` (via
  `_swap_pin_numbers`/`_write_tmp`, fixture never edited) yields kinds
  `[PIN_FUNCTION_MISMATCH x2, POLARITY_NET_SUSPECT]`; mismatch details:
  - number 1: symbol_name `K`, reference `A`, net `$1N1`
  - number 2: symbol_name `A`, reference `K`, net `GND`
- Further temp mutation swapping D1 Pin Name `A`<->`K` makes names match the
  swapped numbers: PIN_FUNCTION_MISMATCH count drops 2 -> 0, kinds `[]`
  (`MUTATION_OK`, no src defect; no fixture/src edited).

## Next queue
- `PIN_PAD_NUMBER_MISMATCH` (thin check2 kind lacking an exact-kind
  regression; existing test asserts only `pad_only` membership).
