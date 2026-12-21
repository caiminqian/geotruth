# Round BX Report

Baseline HEAD: 87a6e08 (Add Round BW report).

## Baseline
- `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q`: 11 passed (before edit).

## Probe
- Two separate Python processes ran `inject.inject_all` into temp workspaces with the tests' args/seeds:
  - same-seed test: seeds 1234/1234 -> len(cases_a)=25, len(cases_b)=25.
  - different-seed test: seeds 10/11 -> len(cases_a)=25, len(cases_b)=25.
- Both runs produced identical stdout (diff empty), including the 25 case ids per side; counts deterministic, so both sites pinned.

## Changes
- Only `tests/test_inject.py` modified (4 insertions).
- `test_same_seed_manifest_and_artifacts_are_deterministic`: added before the `zip(cases_a, cases_b)` loop:
  - `assert len(cases_a) == 25, f"cases_a: expected 25, got {len(cases_a)}"`
  - `assert len(cases_b) == 25, f"cases_b: expected 25, got {len(cases_b)}"`
- `test_different_seed_is_recorded_without_changing_artifacts`: added the same two exact-count asserts before its `zip` loop.
- Failure messages report the actual length, so an empty/truncated list fails explicitly instead of passing vacuously or silently truncating zip.

## Verification
- Post-edit pytest (same command): `11 passed in 1.11s` (count unchanged, all pass).

## Commits
- `1aba4f5` — `test(inject): pin zip case counts exactly` (author `caiminqian <caiminqian@gmail.com>`; only `tests/test_inject.py`).
- Report committed separately (`Add Round BX report`); no push; unrelated untracked files left unstaged.

## New Audit (Step 7)
AST-scanned `tests/test_*.py` for `for` loops over filtered/derived lists, `zip`, or `range(len(...))` containing asserts without a non-empty guard or exact-count pin. Excluding BU/BV/BW/BX-fixed sites:
- `tests/test_report_html.py` L210 `test_findings_table_exposes_attribution_candidates_evidence_and_action`: `for idx in range(len(result["findings"]))` asserts row attribution markers; no exact count pin in this test (empty findings would make the loop vacuous). Confirms BW candidate.
- `tests/test_attribute.py` L140 `test_all_cause_evidence_ids_are_from_the_same_finding`: loops `tree.candidate_leaves()` with asserts, no non-empty guard; an empty candidate iterator would pass vacuously.
- Literal-constant loops (`test_transform_matrix.py` ROTATIONS/MIRRORS/POINTS/cases) and fixture-line/runner loops are not filtered/derived lists and were not flagged.

## Proposal for Round BY
- Next concrete site: `tests/test_report_html.py`
  `test_findings_table_exposes_attribution_candidates_evidence_and_action` (L210).
  Probe `len(result["findings"])` for `build_report(SIXLAYER)` in two separate processes; if deterministic (expected 64 based on table counts), pin `assert len(result["findings"]) == 64` with actual in message before the `range(len(...))` loop.
- Then consider `tests/test_attribute.py` L140: pin `len(list(tree.candidate_leaves()))` or assert non-empty before looping, after probing candidate count.
- If only these remain after BY, audit axis is nearly exhausted; new axis could cover conditional asserts / try-except-pass / vacuous subset assertions across tests/.
