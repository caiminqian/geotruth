# Round EM Report

- Baseline: `b5cc48c` (Round EL done: test_attribute 2 exact full-result dict pins, 16 passed)
- Scope: `tests/test_attribute.py` only; no production code change, no push.

## Pinned (2 tests)

1. `test_all_cause_evidence_ids_are_from_the_same_finding` — added exact full-result pin:
   `assert tree.to_dict() == {...}` (single-line repr literal, all existing assertions kept).
2. `test_missing_supported_fields_escalate_instead_of_unknown_evidence` — added exact full-result pin:
   `assert tree.to_dict() == {...}` (single-line repr literal, all existing assertions kept).

Expected dicts were derived by running the two tests and generating compact single-line `repr()` literals; each literal was inserted via a script after an anchor line verified to occur exactly once.

## Verification

```
TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_attribute.py -q
................                                                         [100%]
16 passed in 0.13s
```

All 16 passed; no skips.

## Code commit

- `c133ae5` — `test(attribute): pin evidence-id and escalation result dicts exactly` (only `tests/test_attribute.py`, 2 insertions).

## EN proposal

Next 2 tests in `tests/test_attribute.py` that still lack exact full-result `to_dict()` pins:

1. `test_network_only_failure_does_not_invent_a_geometry_contact` (line 186)
2. `test_partial_geometry_keeps_the_candidate_but_does_not_claim_nets` (line 194)

Same method: derive compact single-line `repr()` literal from actual run, insert after a unique anchor, keep all existing assertions.
