# Round CR Report

## Baseline

Commit: `d912393` (docs: add Round CQ report)
Test: `tests/test_disposition.py::test_combined_tags_preserve_the_level_when_both_predicates_fire`.

Note: the opencode pack2 dispatch (12:58 CST, pid 37563, bohrium/deepseek-v4.1-flash-1214) edited the test and ran the audit greps (single test 1 passed, whole file 16 passed in its log), then died silently before committing: no rc line in the wrapper log, no commit, no report, process gone at 13:10 CST check. Coordinator verified the uncommitted diff, committed it, and wrote this report, as in CK/CL/CM/CN/CP/CQ.

## Probe

Coordinator probe (recorded in the CR dispatch prompt): 1 finding, HARD, **33 detail keys**, `center_a` [50.0, 50.0], `center_b` [40.0, 10.0], `clearance` -2.0, `co_island` true, `containment_margin` null, `disposition` multi_label_island__pour_outline_review, `disposition_changed` false, `disposition_rule` MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE, `evidence_tags` ["multi_label_copper_island", "pour_outline_unresolved"], predicate `foreign_fully_inside_pour` false, `island_n_labels` 2, `island_size` 2, `level_before`/`level_after` HARD, `multi_label_island` true, `pour_outline_unresolved` true, `threshold` 6.0. The dispatched edit matches this probe field for field; coordinator re-ran the file green (below).

## Change

Edited `tests/test_disposition.py`: replaced the selected-field detail asserts (`pour_outline_unresolved`, `multi_label_island`, `disposition`) with one exact `assert findings[0].detail == {...}` full-dict pin of all 33 keys. `disposition` and `disposition_tag` use `check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW`. Len and level pins kept.

## Verification

- Dispatched run log: single test 1 passed, whole file 16 passed.
- Coordinator independent re-run: `tests/test_disposition.py` 16 passed.

## Commit

`49fc45d` test(disposition): pin combined-tags hard detail dict exactly

## Audit for Round CS

Remaining subset-pinned disposition tests in `tests/test_disposition.py`:

1. `test_annotation_flag_can_be_separated_from_geometry` — only pins `"co_island" not in detail` before annotation and `detail["co_island"] is True` after. Coordinator probed (two processes, byte-identical): before annotation 17 detail keys, FOREIGN_NET_SHORT HARD, `clearance` 0.0; after `annotate_dispositions` 29 keys, `disposition` multi_label_island_review, `disposition_rule` MULTI_LABEL_CO_ISLAND_NOT_SAME_NET, `evidence_tags` ["multi_label_copper_island"], predicate `pour_id` null, `foreign_kind` "". Concrete CS site, same file.
2. `test_annotation_is_level_preserving` — summary subset pins; probed summary: findings 1, levels {HARD: 1}, raw_hard 1, dispositioned_hard 1, hard_downgrades 0, dispositions {multi_label_island_review: 1}, evidence_tags {co_island: 1, multi_label_island: 1, pour_outline_unresolved: 0}. Could pin the full summary dict in the same round.
3. `test_seeded_foreign_short_is_still_hard` — multi-finding grouping asserts, less suited to a single full-dict pin.

## CS Proposal

Pin the annotation-flag test's before/after detail dicts exactly (17 keys before, 29 keys after), keeping the level pin; optionally pin the full `summarize_dispositions` dict in `test_annotation_is_level_preserving`.
