# Round Q Report — PIN_UNCONNECTED thin-kind mutation round

Baseline: `cbff85c`. Scope: check1 `PIN_UNCONNECTED` only. No push, no full suite.

## Step 1: existing test + emitter
- Emitter: `src/geotruth/check1.py` (~L245): `Finding(kind="PIN_UNCONNECTED",
  message="器件 {designator} 有引脚在 ({x},{y}) 未落在任何导线段上",
  x=p[0], y=p[1], detail={designator, part_id, component_id})`.
  check1 Finding has no `severity` field (report_html defaults to HARD).
- Existing test hits: `tests/test_check1.py::test_missing_vcc_stub_flag_unattached`
  and `test_shifted_wire_start_near_miss` (kind membership / partial fields only).
- Ran only `tests/test_check1.py`: baseline 6 tests passed, rc=0.

## Step 2: mutation check (temp copy only)
- Mutated input (temp copy): deleted VCC stub LINE `fa4da7def2e1dcee` ->
  2 findings: `NET_FLAG_UNATTACHED` + 1 `PIN_UNCONNECTED` at (280,300),
  R1 detail `{designator:R1, part_id:0603WAF1002T5E.1,
  component_id:082aed1b23535510}`, message exact.
- Perturbation (temp copy, fixtures/src untouched): restored a LINE clone
  (280,300)->(250,300), unconnected condition no longer holds ->
  findings 0, `PIN_UNCONNECTED` count 0. Finding disappears as expected.
- MUTATION_OK; no src defect, no src edit needed.

## Step 3: dedicated regression test
- Added `test_pin_unconnected_detail_exact_kind_and_fields` in
  `tests/test_check1.py`: exact kind `PIN_UNCONNECTED`, severity field absent
  + `normalize_level == "HARD"`, exact net/x/y/detail/message.
- Added `__main__` runner listing 7 tests; count `7 check1 tests passed`.
- Touched script rerun only: `python3 tests/test_check1.py` -> 7 passed, rc=0.
- Commit (test only; src unchanged): `ebba452`, author
  `caiminqian <caiminqian@gmail.com>`. No push.

## Step 4: report commit
- This report committed separately.

## Next queue
- `NET_FLAG_UNATTACHED` (check1 kind; existing
  `test_missing_vcc_stub_flag_unattached` asserts only net/x/y, no dedicated
  exact-kind detail/message regression; also no exact field/severity-level
  assertion).
