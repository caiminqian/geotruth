# Round CP Report

## Baseline

Commit: `9a69d1b` (docs: add Round CO report)
Test: `tests/test_disposition.py::test_keepout_boundary_mutation_does_not_loosen_the_threshold`, at_threshold branch only.

Note: the pi-chain dispatch (12:27 CST) died silently after bohrium pack1 three models returned 402 plan_exhausted and exaone returned 403; no rc, no commit. Coordinator completed this small round directly, as in CK/CL/CM/CN.

## Probe

Two separate processes produced byte-identical sorted JSON:

- at_threshold: 1 finding, FOREIGN_NET_SHORT, WARN, **36 detail keys** (correcting the CO report's 38), `assumed_keepout_mil` 6.0, `center_b` [50.0, 8.0], `clearance` -2.0, `containment_margin` 6.0, `disposition` pour_clearance_assumed_warn, `disposition_changed` true, predicate `keepout_satisfied` true.
- just_below (CQ candidate, unchanged this round): 1 finding, HARD, 33 keys, `containment_margin` 5.999, `disposition` multi_label_island_review, `center_b` [50.0, 7.999].

## Change

Edited `tests/test_disposition.py`: replaced the at_threshold selected-field asserts (`containment_margin`, `disposition`) with one exact `assert findings[0].detail == {...}` full-dict pin of all 36 keys. `disposition` and `disposition_tag` use `check3.DISPOSITION_POUR_ASSUMED_WARN` (verified equal to the probed string). Len and level pins kept; just_below branch untouched.

## Verification

- Single test: 1 passed.
- Full file `tests/test_disposition.py`: 16 passed.

## Commit

`24babc5` test(disposition): pin keepout boundary warn detail dict exactly

## Audit for Round CQ

1. just_below branch of the same test — probed 33 keys above; concrete CQ site, same file.
2. `test_combined_tags_preserve_the_level_when_both_predicates_fire` — still subset pinning (pour_outline_unresolved, multi_label_island, disposition).
3. `tests/test_check3.py` selected detail-field asserts (net_a/net_b/clearance groupings) — needs inspection; these are multi-finding groupings, less suited to a single full-dict pin.

## CQ Proposal

Pin the just_below branch detail full dict (33 keys) exactly, replacing its selected-field asserts, keeping len and level pins.
