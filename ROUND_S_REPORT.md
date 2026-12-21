# Round S Report — thin-kind mutation: FLOATING_WIRE

Baseline: 2969db1. Scope: FLOATING_WIRE only. Commit before report; no push.

## Step 1 — Existing hit and emitter
- Emitter: `src/geotruth/check1.py` (check_connectivity §5 floating-wire loop:
  wire component root not in `attached_roots` -> `Finding(kind="FLOATING_WIRE", ...)`).
- Existing test hit in `tests/test_check1.py`:
  `test_floating_wire_detected` (clones WIRE `502da926e2406f5c` + a LINE as
  isolated `lineGroup="floatwire0000001"` at (900,900)-(950,900); asserts one hit
  and `wire_ids` only).
- Ran `python3 tests/test_check1.py` -> `8 check1 tests passed`, rc=0.

## Step 2 — Mutation check (temp copy only; fixtures/src untouched)
Input: demo fixture copy plus the same cloned WIRE (`floatwire0000001`) and
LINE (`floatline0000001`, lineGroup floatwire0000001) at (900,900)-(950,900).
Baseline kinds: `['FLOATING_WIRE']` (count 1).
Perturbation: moved the cloned LINE start from (900,900) to (480,300), touching
the attached main wire endpoint (480,300), so the floating condition no longer
holds (component merges with the attached main wire).
Mutated kinds: `[]`; FLOATING_WIRE count 1 -> 0: finding disappears as expected.
No source defect found; no src change required.

## Step 3 — Dedicated regression test
Added `test_floating_wire_detail_exact_kind_and_fields` to
`tests/test_check1.py` (registered in `__main__`, count 8 -> 9). Asserts:
- exactly one hit, `kind == "FLOATING_WIRE"`
- no `severity` key (check1 has none), `normalize_level(...) == "HARD"`
- net/x/y are None, `detail == {"wire_ids": ["floatwire0000001"]}`
- exact message: `导线分量上既无器件引脚也无网络标号（悬空导线）`
Ran `python3 tests/test_check1.py` -> `9 check1 tests passed`, rc=0.
Code+test commit: 5d05277 (author caiminqian/caiminqian@gmail.com).

## Step 4 — Counts and next queue
- check1 tests: 8 -> 9 (this script rc=0). Full suite NOT run (coordinator verifies).
- Mutation: FLOATING_WIRE 1 -> 0, rc=0. No other files changed.
- Next queue: `WIRE_ENDPOINT_NEAR_MISS` in `src/geotruth/check1.py` — has a
  partial test (`test_shifted_wire_start_near_miss`) but lacks exact
  kind/severity/full-detail/message regression assertions.
