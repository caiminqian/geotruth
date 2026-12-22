# Round CQ Report

## Baseline

Commit: `308adcb` (docs: add Round CP report)
Test: `tests/test_disposition.py::test_keepout_boundary_mutation_does_not_loosen_the_threshold`, just_below branch only.

Note: the pi-chain dispatch (12:43 CST, pid 34460) died silently after bohrium pack1 three models returned 402 plan_exhausted; no rc line, no commit, process gone at 12:55 CST check. Coordinator completed this small round directly, as in CK/CL/CM/CN/CP.

## Probe

Two separate processes produced byte-identical sorted JSON:

- just_below: 1 finding, FOREIGN_NET_SHORT, HARD, **33 detail keys**, `center_b` [50.0, 7.999], `clearance` -2.0, `containment_margin` 5.999, `disposition` multi_label_island_review, `disposition_changed` false, `disposition_rule` MULTI_LABEL_CO_ISLAND_NOT_SAME_NET, predicate has no `keepout_satisfied` key, `island_distinct_labels` 2, `pour_id` "pour". No top-level `tag` key (unlike the at_threshold WARN branch pinned in CP).

Matches the coordinator probe recorded in the CQ dispatch prompt exactly.

## Change

Edited `tests/test_disposition.py`: replaced the just_below selected-field asserts (`containment_margin`, `disposition`) with one exact `assert findings[0].detail == {...}` full-dict pin of all 33 keys. `disposition` and `disposition_tag` use `check3.DISPOSITION_MULTI_LABEL_REVIEW` (verified equal to the probed string). Len and level pins kept; at_threshold branch untouched. The keepout boundary test now pins both branches exactly (36-key WARN at threshold, 33-key HARD just below).

## Verification

- Single test: 1 passed.
- Full file `tests/test_disposition.py`: 16 passed.

## Commit

`eb53265` test(disposition): pin keepout just-below hard detail dict exactly

## Audit for Round CR

1. `test_combined_tags_preserve_the_level_when_both_predicates_fire` — still subset pinning (pour_outline_unresolved, multi_label_island, disposition). Coordinator probed: 1 finding, HARD, **33 detail keys**, `center_b` [40.0, 10.0], `containment_margin` null, `disposition` multi_label_island__pour_outline_review, `disposition_rule` MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE, `evidence_tags` ["multi_label_copper_island", "pour_outline_unresolved"], predicate `foreign_fully_inside_pour` false. Concrete CR site, same file.
2. `tests/test_check3.py` selected detail-field asserts (net_a/net_b/clearance groupings) — multi-finding groupings, less suited to a single full-dict pin; still needs inspection.

## CR Proposal

Pin the combined-tags finding detail full dict (33 keys) exactly, replacing its selected-field asserts, keeping len and level pins.
