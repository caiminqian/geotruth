# Round R Report — thin-kind mutation: NET_FLAG_UNATTACHED

Baseline: 9898b1c. Scope: NET_FLAG_UNATTACHED only. Commit before report; no push.

## Step 1 — Existing hit and emitter
- Emitter: `src/geotruth/check1.py` (check_connectivity, flag_points loop:
  `attached_seg_idx(p)` empty -> `Finding(kind="NET_FLAG_UNATTACHED", ...)`).
- Existing test hits in `tests/test_check1.py`:
  - `test_missing_vcc_stub_flag_unattached` (asserts kind/net/coords presence)
  - `test_duplicate_vcc_flag_creates_islands` (includes kind in kinds list)
- Ran `python3 tests/test_check1.py` -> `7 check1 tests passed`, rc=0.

## Step 2 — Mutation check (temp copy only; fixtures/src untouched)
Input: demo fixture copy with VCC stub LINE `fa4da7def2e1dcee` removed
(bad input). Baseline kinds: `['NET_FLAG_UNATTACHED', 'PIN_UNCONNECTED']`.
Perturbation: moved VCC flag component `d28a8ade45cd0fed` from (280,300)
to (400,300) on the main wire so the unattached condition no longer holds.
Mutated kinds: `['PIN_UNCONNECTED']`.
NET_FLAG_UNATTACHED count 1 -> 0: finding disappears as expected.
No source defect found; no src change required.

## Step 3 — Dedicated regression test
Added `test_net_flag_unattached_detail_exact_kind_and_fields` to
`tests/test_check1.py` (registered in `__main__`, count 7 -> 8). Asserts:
- kind == "NET_FLAG_UNATTACHED", one hit
- no `severity` key (check1 has none), `normalize_level(...) == "HARD"`
- net == "VCC", x == 280.0, y == 300.0
- detail == `{"component_id": "d28a8ade45cd0fed"}`
- exact message: `网络标号 VCC 在 (280,300) 未落在任何导线段上——仅与引脚坐标重合不构成连接`
Ran `python3 tests/test_check1.py` -> `8 check1 tests passed`, rc=0.
Code+test commit: e07627b (author caiminqian/caiminqian@gmail.com).

## Step 4 — Counts and next queue
- check1 tests: 7 -> 8 (this script rc=0). Full suite NOT run (coordinator verifies).
- Mutation: flag finding 1 -> 0, rc=0. No other files changed.
- Next queue: `FLOATING_WIRE` in `src/geotruth/check1.py` — has a test
  (`test_floating_wire_detected`) but it lacks exact kind/severity/detail/message
  regression assertions (same thin-kind gap closed for NET_FLAG_UNATTACHED).
