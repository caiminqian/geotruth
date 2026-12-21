# Round BO Report (TAIL)

## Baseline
- Baseline commit: `16a052c` (Add Round BN report).
- Baseline test: `pytest tests/test_inject.py -q` => 11 passed, rc=0.

## Probe evidence (from first BO attempt)
- Probe run twice, diff empty.
- `rename_bom_designator` produced designators `["D1X", "R1"]`
  (case `package_drift-02`), confirming the exact expected list.

## Change
- `tests/test_inject.py` (~L394), `rename_bom_designator` branch:
  replaced loose membership asserts (`assert "D1" not in designators`,
  `assert "D1X" in designators`) with:
  `assert designators == ["D1X", "R1"], (f"expected ['D1X', 'R1'] after renaming D1 to D1X, got {designators}")`.

## Note on first attempt
- First BO attempt died after applying the edit, with no report.
- At tail start, `git diff 16a052c HEAD` showed only the exact edit above,
  and it was already committed as `c8eafeb` with author
  `caiminqian <caiminqian@gmail.com>` and message
  `test(inject): tighten rename_bom_designator designators assertion`.
- Working tree had no further changes to `tests/test_inject.py`; the diff
  matched the described state, so no re-edit or duplicate commit was made.

## Probe evidence
Script `/dev/shm/geotruth-probe-bo.py` imports `tests/test_inject.py`
helpers/fixtures (`inject.inject_all`), selects the single
`FAILURE_PACKAGE_DRIFT` + `rename_bom_designator` case, reads its mutated
BOM (`utf-16`), and dumps JSON: case_id, data-row designators, row count.
Ran twice in fresh processes:
- Both outputs byte-identical, `diff` empty.
- `case_id`: `package_drift-02`; `rows`: 2;
  exact ordered `designators`: `["D1X", "R1"]`.
Deterministic exact ordered list confirmed; tightened assertion is safe.

## Verification
- Command:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q`
- Result: `11 passed in 1.17s`, rc=0.

## Commits
- Code commit (pre-existing at tail start): `c8eafeb`
  `test(inject): tighten rename_bom_designator designators assertion`
  (author `caiminqian <caiminqian@gmail.com>`, only `tests/test_inject.py`).
- Report commit: separate commit adding `ROUND_BO_REPORT.md` (see `git log`).
- No push. No unrelated untracked files staged. `src/` and other tests untouched.

## Proposed next step
- Grepped `tests/` for remaining loose membership asserts (`assert X in Y`).
  `tests/test_inject.py` has none left of the list-membership kind; remaining
  `in` checks there are dict/set membership or `path.parts`.
- Next concrete site: `tests/test_sixlayer_v2.py` L183-184 and L206-207
  (`assert "e1" in (finding.detail["primitive_id_a"], finding.detail["primitive_id_b"])`)
  — tuple membership; candidate for exact ordered pair assert once the
  primitive ordering is confirmed stable (also L153 `(a, b) in EXPECTED_NET_PAIRS`
  is a set-membership check against a constant set, likely fine as-is).
