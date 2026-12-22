# Round CO Report

## Baseline

Commit: `39215c0` (docs: add Round CN report)
Test: `tests/test_disposition.py::test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`

## Probe

Two separate processes produced byte-identical sorted JSON for the detail dict:

- 33 keys
- `center_b`: [107.5, 10.0]
- `clearance`: 3.0
- `containment_margin`: null
- `disposition`: "foreign_net_hard"
- `disposition_rule`: "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING"
- `pour_outline_unresolved`: false
- `level`: "HARD"

## Change

Edited `tests/test_disposition.py` to add an exact full-dict pin for `detail`, replacing the previous two-field asserts (`containment_margin`, `pour_outline_unresolved`) with a single `assert detail == {...}` that pins all 33 keys. Used `check3.DISPOSITION_FOREIGN_NET_HARD` for the disposition value. Python `True/False/None` used instead of JSON `true/false/null`.

## Verification

- Single test: `pytest tests/test_disposition.py::test_pour_spacing_is_not_falsely_reported_as_an_outline_gap -q` → **passed**
- Full file: `pytest tests/test_disposition.py -q` → **16 passed**

## Commit

`4671c5a` test(disposition): pin pour spacing hard detail dict exactly

## Audit for Round CP

Remaining subset-of-detail pinning from CN report:

1. `test_keepout_boundary_mutation_does_not_loosen_the_threshold` — currently asserts only `containment_margin` and `disposition`. Probed full detail (38 keys). Concrete site: `tests/test_disposition.py` L432-L435.
2. `test_combined_tags_preserve_the_level_when_both_predicates_fire` — needs inspection.
3. `tests/test_check3.py` selected detail-field asserts — needs inspection.

## CP Proposal

For `test_keepout_boundary_mutation_does_not_loosen_the_threshold`, add a full-dict pin similar to the pour spacing test. The probed detail has 38 keys including `assumed_keepout_mil`, `clearance: -2.0`, `co_island: true`, `disposition: "pour_clearance_assumed_warn"`, etc.
