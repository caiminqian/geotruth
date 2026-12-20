# Round P Report — NO_REFERENCE thin-kind mutation round

Baseline: `9257a9d`. Scope: check2 `NO_REFERENCE` only. No push, no full suite.

## Step 1: existing test + emitter
- Emitter: `src/geotruth/check2.py` (Finding("NO_REFERENCE", ...,
  severity="info", detail={designator, model, schematic_part_id})).
- Existing test hit: `tests/test_check2.py::test_missing_reference_is_info_not_error`
  (kinds/counts only, no detail/message assertions).
- Ran only `python3 tests/test_check2.py` -> `17 check2 tests passed`, rc=0.

## Step 2: mutation check (temp copy only)
- Baseline input `references=[]`: 2 findings, both `NO_REFERENCE`
  (D1 model KT-0603R, R1 model 0603WAF1002T5E), summary `no_reference=2`.
- Mutation: copied `src/geotruth/pin_refs.json` to a temp file and passed it
  via `reference_path` (fixture/src untouched); no-reference condition no
  longer holds -> `NO_REFERENCE` count 2 -> 0, findings `[]`,
  `summary.no_reference=0`. Finding disappears as expected.
- MUTATION_OK; no src defect, no src edit needed.

## Step 3: dedicated regression test
- Added `test_no_reference_detail_exact_kind_and_fields` in
  `tests/test_check2.py`: asserts both findings exact kind `NO_REFERENCE`,
  severity `info`, exact detail dicts (designator/model/schematic_part_id),
  exact messages ("...不在 pins.json 参照表中，未启用功能/极性判定"),
  by_kind/no_reference/info_findings == 2, error_findings == 0.
- Runner lists new test; count updated 17 -> 18.
- Touched script rerun only: `python3 tests/test_check2.py` -> 18 passed, rc=0.
- Commit (test only; src unchanged): `1eaefdc`, author
  `caiminqian <caiminqian@gmail.com>`. No push.

## Step 4: report commit
- This report committed separately.

## Next queue
- `PIN_UNCONNECTED` (check1 error kind; tests/test_check1.py checks kind
  membership/partial fields only, no dedicated exact-kind detail/message
  regression).
