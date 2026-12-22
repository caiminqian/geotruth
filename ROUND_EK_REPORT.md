# Round EK Report

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `ebd3cc2` (`docs: add Round EJ report`)
- Scope: pin exact full-result dicts in 2 tests in `tests/test_attribute.py`; no production code change; no existing `ROUND_*_REPORT.md` edited; no push.

## What was pinned
Added `assert tree.to_dict() == {...}` with exact full-result dict literals (all existing assertions kept):
1. `test_contact_candidate_is_bound_to_existing_evidence` (L44): pins the complete `FOREIGN_NET_SHORT` result dict (root/candidate/evidence/actions/evidence_ids).
2. `test_unknown_kind_escalates_instead_of_inventing_a_cause` (L155): pins the complete `unmatched_finding_shape` escalation dict.

## Verification
- Command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q`
- Result: `16 passed in 0.11s` (0 skipped).

## Code commit
- `7e6a9ac` — `test(attribute): pin full result dicts exactly` (only `tests/test_attribute.py`, +2 lines).

## EL proposal (proposal only, no code change)
- Target file: `tests/test_attribute.py` (next 2 tests still without full-result pins).
- At most 2 specific tests to pin next:
  1. `test_spacing_is_not_served_as_contact` — currently checks only `_cause_ids(tree)`, a claim substring, and `tree.to_dict()["actions"]`; add exact full `tree.to_dict()` dict assertion.
  2. `test_pour_and_multiple_labels_are_additive_context_not_exoneration` — currently checks candidate order, individual actions, and serialized `actions`; add exact full `tree.to_dict()` dict assertion.
