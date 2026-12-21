# Round BX Report

Baseline HEAD: 1aba4f5 (test(inject): pin zip case counts exactly).
Code commit done and verified: full suite 188 passed, GitHub synced (coordinator).

## Baseline
- `git log -1` showed `1aba4f5` — `test(inject): pin zip case counts exactly`.
- `git show --stat HEAD` showed only `tests/test_inject.py` changed (4 insertions).

## Probe (two separate python processes)
- Same filters as the tests, `inject.inject_all` into temp workspaces.
- Run 1 == Run 2 (identical output):
  - `test_same_seed_manifest_and_artifacts_are_deterministic` (seed 1234): len(cases_a)=25, len(cases_b)=25.
  - `test_different_seed_is_recorded_without_changing_artifacts` (seeds 10/11): len(cases_a)=25, len(cases_b)=25.
- Counts deterministic across runs, so both zip loops are pinned at 25.

## Changes
- `tests/test_inject.py` `test_same_seed_manifest_and_artifacts_are_deterministic`:
  added `assert len(cases_a) == 25, f"cases_a: expected 25, got {len(cases_a)}"`
  and `assert len(cases_b) == 25, f"cases_b: expected 25, got {len(cases_b)}"`
  before the `zip(cases_a, cases_b)` loop.
- `tests/test_inject.py` `test_different_seed_is_recorded_without_changing_artifacts`:
  added the same two count pins before its `zip(cases_a, cases_b)` loop.
- An empty result can no longer make both sides compare equal and pass vacuously.

## Verification
- `pytest tests/test_inject.py -q` (TMPDIR=/dev/shm/geotruth-tmp): `11 passed in 0.90s`.
- Full suite: `188 passed` (coordinator run).

## Commits
- `1aba4f5` — `test(inject): pin zip case counts exactly`
  (author `caiminqian <caiminqian@gmail.com>`; only `tests/test_inject.py`, 4 insertions).
- Report committed separately (report-only; no push; unrelated untracked files left unstaged).

## New Audit
- AST-scanned `tests/test_*.py` for `for` loops over filtered/derived lists, `zip(...)`, or `range(len(...))` with asserts lacking a non-empty guard or exact-count pin; BU/BV/BW/BX-fixed sites excluded.
- Remaining unguarded concrete site: `tests/test_report_html.py` L210
  `test_findings_table_exposes_attribution_candidates_evidence_and_action`
  loops `for idx in range(len(result["findings"]))` asserting per-row markers; with empty findings the loop is vacuous and `text.count(...) == len(result["findings"])` is both-zero vacuous without an exact pin.
- All `test_inject.py` derived-list loops are now guarded/pinned (manifest cases == 25; open mechanism list == 5; short_cases == 5; swap_cases == 5; pad_cases == 4; via_cases == 5; delete_cases == 1, drift_cases == 4; drift_cases == 5).
- `tests/test_transform_matrix.py` `range(len(POINTS))` iterates a literal constant, not a filtered/derived list; excluded.

## Proposal for Round BY
- Next concrete site: `tests/test_report_html.py`
  `test_findings_table_exposes_attribution_candidates_evidence_and_action`.
  Probe `len(result["findings"])` for `build_report(SIXLAYER)` in two separate processes; this audit's probe gave 64 in both runs (identical, deterministic).
- If deterministic, pin `assert len(result["findings"]) == 64` (with actual count in the failure message) before the `text.count(...)` checks and the `range(len(...))` loop.
- After that, the filtered-list/zip/range-len vacuity axis is essentially exhausted; next axis: conditional asserts inside loops, `try/except` swallowing assertions, and subset assertions (`a <= b`) that pass on empty sets.
