# Round BO Report — tighten rename BOM designator assertion

Baseline: `16a052c` (Add Round BN report).

## Baseline
Command:
`TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q`
Result: **11 passed**, rc=0 (before edit).

## Audit
`tests/test_inject.py` `test_package_drift_cases_copy_full_package_and_mutate_one_file`,
`rename_bom_designator` branch (~L390-395):
`designators = [line.split("\t")[3] for line in mutated[1:]]`
followed by loose asserts `assert "D1" not in designators` and
`assert "D1X" in designators`. The sibling `delete_bom_row` branch already
asserts the exact list `["R1"]`.

## 4. Changes

`tests/test_inject.py` (only file changed): replaced the two membership
asserts in the `rename_bom_designator` branch with one exact ordered-list
assertion carrying a failure message that shows `designators`:

```python
assert designators == ["D1X", "R1"], (
    f"expected ['D1X', 'R1'] after renaming D1 to D1X, got {designators}"
)
```

Tightening is strictly stronger (also checks count/order/absence of D1)
and does not weaken anything.

## 5. Verification

Same command as baseline, after edit:
`11 passed in 4.12s`, rc=0. Test count unchanged (11).

## Commits
- `c8eafeb` — test: tighten rename_bom_designator designators assertion (only tests/test_inject.py).
- Report commit follows separately (ROUND_BO_REPORT.md only). No push.
- Note: first BO attempt died after edit; tail committed code then died before report; tail2 wrote report but died before committing it. Coordinator verified 11 passed and committed this report.

## Propose next
Round BP: remaining loose assertion found by grep: `tests/test_check3.py:87`
`assert {"VCC", "GND", "$1N1"}.issubset(nets), nets` — probe exact nets
set/list twice; if deterministic, tighten to exact equality; else leave
with explanation. No other `in kinds`/`in designators`/subset sites remain.
