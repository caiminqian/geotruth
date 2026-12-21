# Round U Report — thin-kind mutation: FOREIGN_NET_SHORT

Baseline: 2f6713e. Scope: FOREIGN_NET_SHORT only (emitter in
`src/geotruth/check3.py`). Small steps, commit before report, no push.

## Step 1 — Existing hits and emitter
- Emitter: `src/geotruth/check3.py:1611` (`kind = "FOREIGN_NET_SHORT"`),
  message branch at `:1664`.
- Existing test script: `tests/test_check3.py` (15 `test_*` functions;
  file had no `__main__` runner, so the runner was added as part of Step 3).
- Pre-change run: `python3 tests/test_check3.py` -> rc=0; in-process call
  of all 15 existing tests passed.

## Step 2 — Mutation check (temp copies only)
All mutations were applied to temp copies via `_mutate_gnd_line` /
`_write_tmp`; no fixture or src file was edited.
- Start: GND track moved to overlap `$1N1` (start 95,-185 end 115,-185):
  `FOREIGN_NET_SHORT` count = 2.
- Mutation A (move condition away): GND track moved to y=400:
  `FOREIGN_NET_SHORT` count = 0 -> finding disappears.
- Mutation B (foreign condition removed): overlap track renamed to `$1N1`:
  `FOREIGN_NET_SHORT` count = 0 -> finding disappears.
No defect found; src unchanged.

## Step 3 — Dedicated exact regression
Added `test_foreign_net_short_detail_exact_kind_and_fields` to
`tests/test_check3.py` and listed it in the new `__main__` runner
(15 -> 16 tests, prints `16 check3 tests passed`).
Asserts on two 4 mil foreign LINEs 3 mil apart (min_spacing 6,
`attach_dispositions=False`):
- one hit, `kind == "FOREIGN_NET_SHORT"`, `severity == "HARD"`,
  `level == "HARD"`, `"severity" not in to_dict()`,
  `normalize_level(serialized) == "HARD"`;
- `net == "A"`, `x == 5.0`, `y == 0.0`;
- full exact `detail` dict (18 keys incl. `clearance == -1.0`,
  `threshold == 6.0`, `pour_clearance == 6.0`, level fields);
- exact message `异网元素 LINE 'A' 与 LINE 'B' 接触/重叠（间距 -1 mil）`.
Run: `python3 tests/test_check3.py` -> rc=0, `16 check3 tests passed`.
Code+test commit: 76f5c65 (author caiminqian/caiminqian@gmail.com).

## Step 4 — Counts and next queue
- tests/test_check3.py: 15 -> 16 tests; touched script only rc=0.
- Full suite not run (coordinator verifies).
- Next thin kind lacking exact-kind regression: `SPACING_VIOLATION` in
  `src/geotruth/check3.py` (behavioral assertions exist, no full
  kind/level/detail/message exact regression yet).
