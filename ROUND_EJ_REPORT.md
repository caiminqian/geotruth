# Round EJ Report

## Baseline and retry note
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `054886a` (`docs: add Round EI report`)
- Previous EJ attempt died silently after adding constants/helpers to `tests/test_inject.py` (+48 uncommitted lines, kept intact).
- Retry attempt lost its transport socket mid-run; this run finished only the remaining test pins and reports.

## What was pinned
Added assertions in `tests/test_inject.py` using the existing constants/helpers:
- `test_same_seed_manifest_and_artifacts_are_deterministic`:
  - `manifest_a["sample_counts"] == _EXPECTED_SAMPLE_COUNTS`
  - `tuple(case.case_id for case in cases_a) == _EXPECTED_CASE_IDS`
  - total artifacts `== _EXPECTED_ARTIFACT_COUNT` (45)
  - `_artifact_digest(first, cases_a) == _EXPECTED_ARTIFACT_DIGEST`
  - `_cases_digest(manifest_a) == _EXPECTED_CASES_DIGEST`
- `test_different_seed_is_recorded_without_changing_artifacts`:
  - same pins for both seeds (`manifest_a`/`manifest_b`, `cases_a`/`cases_b`)
  - artifact digest and cases digest use the same literals; both verified identical by running the tests (no digest mismatch, no literal change needed).
- No production code changed; no existing `ROUND_*_REPORT.md` edited; no push.

## Verification
- Command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q`
- Result: `11 passed in 1.13s` (0 skipped).

## Code commit
- `5cf8909` — `test(inject): pin manifest and artifacts exactly` (only `tests/test_inject.py`).

## EK proposal (proposal only, no code change)
- Target file: `tests/test_attribute.py` (16 tests, 6 exact-dict occurrences; ~10 tests without full-result pins; not in the done list).
- At most 2 specific tests to pin next:
  1. `test_contact_candidate_is_bound_to_existing_evidence` — assert an exact `tree.to_dict()` full-result dict instead of individual fields.
  2. `test_unknown_kind_escalates_instead_of_inventing_a_cause` — assert an exact `tree.to_dict()` full-result dict instead of only cause ids/actions/claim substring.
