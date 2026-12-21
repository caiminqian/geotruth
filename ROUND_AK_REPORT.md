# Round AK — SAME_NET_DISCONNECTED_ISLANDS exact-message round

Baseline: `87cb2cf`. Scope: tighten the existing
`SAME_NET_DISCONNECTED_ISLANDS` regression message assertion in
`tests/test_check1.py` to exact equality (emitter `src/geotruth/check1.py:238`).
No source change was needed.

## Step 1 — baseline
- Read `tests/test_check1.py` lines 1-60 and 85-140 plus
  `src/geotruth/check1.py` lines 200-245.
- `python3 tests/test_check1.py` -> `10 check1 tests passed`, rc=0.

## Step 2 — mutation evidence
Temp script `/tmp/ak_mutation.py` (repo/src/fixtures untouched), reusing the
existing test's clone-flag construction:
- 2-island (clone VCC flag at x=400 on main wire): exact message
  `网络 VCC 的标号落在 2 个互不相连的导线分量上（同名异岛）`, detail
  `{"components": [0, 1]}`. Matches emitter f-string prediction.
- 3-island broken variant (also clone VCC flag at x=650 on new far-away LINE):
  message count changes to 3, detail components length 3
  (`{"components": [0, 1, 3]}`).
- Connected variant (clone at x=260 on same VCC stub segment): 0
  `SAME_NET_DISCONNECTED_ISLANDS` findings.
- Output: `MUTATION_EVIDENCE_OK` (rc=0). No defect in emitter.

## Step 3 — regression tightened
In `tests/test_check1.py` (`test_same_net_disconnected_islands_detail`):
- Replaced `assert "2 个互不相连" in hit.message` with exact full-message
  equality:
  `assert hit.message == "网络 VCC 的标号落在 2 个互不相连的导线分量上（同名异岛）"`.
- Kept exact `hit.kind == "SAME_NET_DISCONNECTED_ISLANDS"`, `hit.net == "VCC"`,
  and `hit.detail == {"components": [0, 1]}`.
- Test count unchanged at 10 (no test added, runner count unchanged).
- `python3 tests/test_check1.py` -> `10 check1 tests passed`, rc=0.
- Full suite not run (coordinator verifies). Commit: `cd3eb30`
  (author `caiminqian <caiminqian@gmail.com>`).

## Next queue
- Audited remaining substring-only message assertions across `tests/test_*.py`
  via `grep -rn "in hit.message\|in f.message"` and broader
  `grep -rnE 'in [A-Za-z_][A-Za-z0-9_]*\.message' tests/test_*.py`: none remain
  (rc=1 / no output). Remaining `.message` checks in `test_disposition.py` and
  `test_check1.py` are all exact `==` equality.
- Proposed next free-mining target: audit other finding kinds' assertions for
  partial-detail checks (e.g. subset/field-only or substring detail dicts) and
  tighten to full exact `detail` dicts where practical.

Counts: check1 tests 10 -> 10 (unchanged); exact-message assertions tightened 1.
