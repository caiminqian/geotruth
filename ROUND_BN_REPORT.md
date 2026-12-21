# Round BN Report — tighten check4 kinds assertion

Baseline: `d125689` (Add Round BM report).

## Baseline
Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
Result: **23 passed**, rc=0 (baseline before edit).

## Audit
Grep of `tests/test_check4.py` found only one remaining loose kinds
membership site: `test_moved_drill_holes_reports_missing_and_extra`
L554-555 (`assert "DRILL_HOLE_MISSING" in kinds` and
`assert "DRILL_HOLE_EXTRA" in kinds`, `kinds = _kinds(result)`).
No other loose kinds asserts in this file.

## Probe evidence
Script `/dev/shm/probe_bn.py` imports `tests/test_check4.py` helpers,
applies the same two `X5.08Y-4.699` -> `X15.08Y-4.699` rewrites in both
DRL members, runs `check_production(pack, PCB)`, and dumps JSON
(kinds + findings). Ran twice in fresh processes:
- rc1=0, rc2=0, `diff` of outputs empty (byte-identical).
- Exact ordered kinds: `["DRILL_HOLE_MISSING", "DRILL_HOLE_EXTRA"]`.
- Findings: 1 DRILL_HOLE_MISSING (source_center_mm [5.08,-4.699]) then
  1 DRILL_HOLE_EXTRA (center_mm [15.08,-4.699]).
Deterministic exact ordered list confirmed; safe to tighten.

## Changes
`tests/test_check4.py` L554-555 replaced with single exact-list assert:
`assert kinds == ["DRILL_HOLE_MISSING", "DRILL_HOLE_EXTRA"], result["findings"]`
(failure message preserved). Only file touched.

## Verification
Re-ran same command on `tests/test_check4.py`: **23 passed**, rc=0
(count unchanged). No src/ or other tests modified.

## Commits
- `713891f` — test(check4): tighten drill-hole kinds assertion to
  exact ordered list (only tests/test_check4.py, 1 insertion, 2 deletions).
- Report commit follows separately (ROUND_BN_REPORT.md only). No push.

## Propose next
Round BO: audit remaining test files (`tests/test_check*.py`, others)
for loose kinds membership assertions and tighten deterministically
where exact lists/sets are probe-confirmed; leave non-deterministic
sites unchanged with explanation.
