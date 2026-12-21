# Round T Report — thin-kind mutation: WIRE_ENDPOINT_NEAR_MISS

Baseline: dbd676d. Scope: WIRE_ENDPOINT_NEAR_MISS only. Commit before report; no push.

## Step 1 — Prior run death and recovery
The prior round-T run died right after editing `tests/test_check1.py`
(added `test_wire_endpoint_near_miss_detail_exact_kind_and_fields`, bumped
the `__main__` count from 9 to 10) while the change was still uncommitted.
Working-tree check (`git diff --stat`) showed only `tests/test_check1.py`
modified (+35/-1); no other tracked file changed.

## Step 2 — Coordinator verification
- `python3 tests/test_check1.py` -> rc=0, `10 check1 tests passed`.
- Full 18-script test suite -> all rc=0.
Code+test commit: 02f82ca (author caiminqian/caiminqian@gmail.com),
message `test(round-t): add exact WIRE_ENDPOINT_NEAR_MISS regression`.

## Step 3 — Exact assertions in the new regression
Mutation: fixture copy with main wire `502da926e2406f5c` startX moved 320 -> 325
(new endpoint (325,300), 5.0 units from connection point (320,300)); line count
asserted unchanged before running `check_connectivity`.
Asserts:
- exactly one hit with `kind == "WIRE_ENDPOINT_NEAR_MISS"`
- `"severity" not in hit.to_dict()` (check1 findings have no severity field)
- `normalize_level(serialized) == "HARD"`
- `serialized["net"] is None`, `x == 325.0`, `y == 300.0`
- `detail == {"wire_id": "502da926e2406f5c", "target": [320.0, 300.0], "distance": 5.0}`
- exact message: `导线端点 (325,300) 距连接点 (320,300) 仅 5.0 单位却未接上（疑似差一点没连上）`

## Step 4 — Counts and next queue
- check1 tests: 9 -> 10 (this script rc=0; full 18-script suite verified rc=0).
- All five check1 kinds now have exact-kind/fields/message regressions:
  NET_FLAG_UNATTACHED, SAME_NET_DISCONNECTED_ISLANDS, PIN_UNCONNECTED,
  FLOATING_WIRE, WIRE_ENDPOINT_NEAR_MISS.
- Next queue: grep of finding kinds in `src/geotruth` shows check1 covered;
  check3 emits `FOREIGN_NET_SHORT` and `SPACING_VIOLATION` with behavioral
  tests only. Next thin kind lacking an exact-kind regression:
  `FOREIGN_NET_SHORT` in `src/geotruth/check3.py` (assert exact kind, no/severity,
  normalize level, full detail dict, exact message).
