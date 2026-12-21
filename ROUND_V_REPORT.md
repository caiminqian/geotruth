# Round V Report — thin-kind mutation: SPACING_VIOLATION

Baseline: f41f897. Scope: SPACING_VIOLATION only (emitter in
`src/geotruth/check3.py`). Small steps, commit before report, no push.

## Step 1 — Existing hits and emitter
- Emitter: `src/geotruth/check3.py:1613` (`kind = "SPACING_VIOLATION"`),
  message branch at `:1671`.
- Existing test script: `tests/test_check3.py` (16 `test_*` functions,
  runner already present from Round U).
- Pre-change run: `python3 tests/test_check3.py` -> rc=0,
  `16 check3 tests passed`.

## Step 2 — Mutation check (temp copies only)
No fixture or src file was edited. Baseline:
`check_spacing(FIXTURE, min_spacing=10.0)` -> 1 `SPACING_VIOLATION`
(VIA `$1N1` vs GND PAD `e15`, clearance 9.569 mil).
- Mutation A (move condition away): in a temp .epcb2 copy, move VIA
  `521e6f62e8a0c5d3` center from (200,-185) to (1000,1000):
  `SPACING_VIOLATION` count 1 -> 0, findings `[]`.
- Mutation B (threshold no longer exceeds clearance): same fixture read
  with `min_spacing=6.0`: count 1 -> 0, findings `[]`.
- Mutation C (pure `scan_elements`): two 2 mil LINEs 7 mil centerline
  (5 mil copper gap) at threshold 6 -> `SPACING_VIOLATION`; widen to
  9 mil centerline (7 mil gap) -> `[]`.
All targeted mutations make the finding disappear; no defect found,
src unchanged.

## Step 3 — Dedicated exact regression
Added `test_spacing_violation_detail_exact_kind_and_fields` to
`tests/test_check3.py` and listed it in `__main__`
(16 -> 17 tests, prints `17 check3 tests passed`).
Input: two 2 mil foreign LINEs, centerlines 7 mil apart (5 mil gap),
`min_spacing=6.0`, `attach_dispositions=False`. Asserts:
- one hit, `kind == "SPACING_VIOLATION"`, `severity == "HARD"`,
  `level == "HARD"`, `"severity" not in to_dict()`,
  `normalize_level(serialized) == "HARD"`;
- `net == "A"`, `x == 5.0`, `y == 0.0`;
- full exact `detail` dict (18 keys incl. `clearance == 5.0`,
  `threshold == 6.0`, `pour_clearance == 6.0`, level fields);
- exact message
  `异网间距 5.000 mil 小于阈值 6 mil：'A' 的 LINE 与 'B' 的 LINE`.
Run: `python3 tests/test_check3.py` -> rc=0, `17 check3 tests passed`.
Code+test commit: 1531ee9 (author caiminqian/caiminqian@gmail.com).

## Step 4 — Counts and next queue
- tests/test_check3.py: 16 -> 17 tests; touched script only rc=0.
- Full suite not run (coordinator verifies).
- Next thin kind lacking exact-kind regression: `BOM_DEVICE_MISSING` in
  `src/geotruth/check4.py` (emitter `:1298`; behavioral assertions exist,
  no full kind/severity/detail/message exact regression yet).
