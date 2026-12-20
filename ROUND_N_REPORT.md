# Round N Report (baseline a573e3b)

## Scope
Thin-kind mutation round for `PIN_PAD_NUMBER_MISMATCH` in check2.

## Step 1: existing hit and emitter
- Emitter: `src/geotruth/check2.py` `_detect_errors` (Finding kind
  `PIN_PAD_NUMBER_MISMATCH`, detail designator/symbol_pins/pad_numbers/
  symbol_only/pad_only), triggered when `set(pins) != set(pads)`.
- Existing test: `tests/test_check2.py::test_mutated_pad_number_breaks_number_set`
  mutates D1 pad `e15` num `2` -> `3`; asserts membership only and
  `pad_only == ["3"]`; no dedicated exact-kind/detail regression.
- `python3 tests/test_check2.py` pre-change: 15/15 PASS, rc=0.

## Step 2: mutation check (temp copies only)
- Copied fixtures to `/tmp/opencode/mutn`; never edited fixtures or src.
- Control: temp PCB with D1 pad `e15` num `2` -> `3` yields exactly
  `PIN_PAD_NUMBER_MISMATCH` with detail
  `{"designator":"D1","symbol_pins":["1","2"],"pad_numbers":["1","3"],
  "symbol_only":["2"],"pad_only":["3"]}`.
- Perturbation: temp PCB swaps D1 pad nums `e15` -> `1` and `e16` -> `2`
  so pin set `{1,2}` equals pad set `{1,2}`; `PIN_PAD_NUMBER_MISMATCH`
  disappears (0 hits; remaining kind `POLARITY_NET_SUSPECT`).
- Baseline unmutated fixtures: 0 hits. MUTATION_OK; no src defect, no src
  edit needed.

## Step 3: dedicated regression test
- Added `test_pin_pad_number_mismatch_detail_exact_kind_and_fields` in
  `tests/test_check2.py`: temp PCB D1 pad `e15` -> `3`; asserts exact error
  kinds `["PIN_PAD_NUMBER_MISMATCH"]`, severity `error`, exact detail dict,
  exact message, `error_findings == 1`.
- Runner lists new test; count updated 15 -> 16.
- Touched script rerun: 16/16 PASS, rc=0. Full suite not run.
- Commit (test only, no src change): `8c4ea90`
  author `caiminqian <caiminqian@gmail.com>`. No push.

## Step 4: report commit
- This report committed separately.

## Next queue
- `DUPLICATE_DESIGNATOR` (thin check2 kind lacking an exact-kind/detail/message
  regression; existing test asserts only partial detail fields).
