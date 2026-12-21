# Round BT Report

## Scope / baseline
- Baseline HEAD: `963a33e Add Round BS report` (confirmed via `git log -1`).
- Target: `tests/test_inject.py:207`, `assert case.target["line_id"] in removed_ids` membership-only; the `len(lines) == len(original) - 1` guard does not pin that exactly the target ID (and only it) was removed.
- Baseline pytest: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q` -> `11 passed in 0.91s`.

## Probe evidence
Ran a standalone probe in two separate Python processes, reproducing the `delete_line` cases via `inject.inject_all(FIXTURES, workspace)` and the test's `removed_ids` logic; `diff -u` of the two outputs was empty (identical):
- `open_circuit-01`: `removed_ids=["fa4da7def2e1dcee"]`, `target_line_id="fa4da7def2e1dcee"`
- `open_circuit-02`: `removed_ids=["c864037b41fab945"]`, `target_line_id="c864037b41fab945"`
- `open_circuit-03`: `removed_ids=["2581fcb147c905ca"]`, `target_line_id="2581fcb147c905ca"`

All three cases removed exactly one line, the target ID, identically in both runs; deterministic, so tightening was permitted.

## Changes
- Only `tests/test_inject.py` edited. Replaced the membership assertion with exact list equality and a diagnostic message showing the actual `removed_ids` and target:
```python
assert removed_ids == [case.target["line_id"]], (
    case.case_id, removed_ids, case.target["line_id"])
```
This pins that exactly one line was removed and that its ID is the target `line_id`.

## Verification
- Re-ran the same pytest command after the edit: `11 passed in 0.90s` (count unchanged, all pass).
- `git diff --stat`: 1 file changed, 2 insertions(+), 1 deletion(-).

## Commits
- Code: `6d85eeb test(inject): pin removed_ids exactly`, author `caiminqian <caiminqian@gmail.com>`; only `tests/test_inject.py` staged, unrelated untracked files left untouched. No push.
- Report: committed separately with message `Add Round BT report` (see `git log`).

## Next (Round BU)
Grep of `tests/` for remaining loose assertions:
- `issubset` / `<= set`: only `tests/test_attribute.py:146` (`assert set(node.evidence_ids) <= ids`). It follows exact equality against literal `{"ev-geometry", "ev-nets"}` at L142-145, so it only confirms those IDs exist in `tree.evidence`; lower risk. Slightly worth tightening to exact `ids == {"ev-geometry", "ev-nets"}` for this single-cause tree, which would also reject orphan extra evidence.
- `len(...) >=`: none found.
- Vacuous filter-selected `all(...)`: all sites are guarded by non-empty count/assert (e.g. `test_kicad.py:157`, `test_check4.py:450`, `test_sixlayer_v2.py:141`, `test_disposition.py:322`).
- Other `assert ... in ...` sites are text/marker containment or static set membership, not collection identity.

The assertion-tightening pattern is nearly exhausted. Round BU can take `tests/test_attribute.py:146` (small exact-equality cleanup), or move to a new audit axis: negative assertions (`not in`) and `all()` loops whose subject collections could be empty, checking that each has an explicit non-empty guard.
