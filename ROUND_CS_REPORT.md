# Round CS Report

## Baseline

Commit: `fb10788` (docs: add Round CR report)
Tests: `tests/test_disposition.py::test_annotation_flag_can_be_separated_from_geometry` and `test_annotation_is_level_preserving`.

Note: opencode dispatch failed three times at startup with "A single Bohrium Bearer ... is required" (pack2 twice, pack1 once, 13:13-13:14 CST); surrogate credentials for both packs are present, so this is an upstream/chain auth failure, not a missing key. Coordinator completed this small round directly, as in CK/CL/CM/CN/CP/CQ/CR. The next dispatch should retry the chain once; if it fails the same way, the loop needs a chain fix or a pause decision.

## Probe

Two separate processes, byte-identical sorted JSON (md5 d1bd4b5cfd917c068af64d61ce57fa45):

- Before `annotate_dispositions`: 17 detail keys, FOREIGN_NET_SHORT HARD, `clearance` 0.0, `center_a` [0.0, 0.0], `center_b` [6.0, 0.0], PAD/PAD, NET_A/NET_B, `threshold` 6.0, `pour_clearance` 6.0, `level_before` HARD; no `co_island`/`disposition`/`level_after` keys.
- After: 29 keys, `co_island` true, `disposition` multi_label_island_review, `disposition_changed` false, `disposition_rule` MULTI_LABEL_CO_ISLAND_NOT_SAME_NET, `evidence_tags` ["multi_label_copper_island"], `island_n_labels` 2, `island_size` 2, `level_after` HARD, `multi_label_island` true, `pour_outline_unresolved` false, predicate `pour_id` null, `foreign_kind` "", `contains_pour` false, `island_connected` true.
- Summary: findings 1, levels {HARD: 1}, raw_hard 1, dispositioned_hard 1, hard_downgrades 0, dispositions {multi_label_island_review: 1}, evidence_tags {co_island: 1, multi_label_island: 1, pour_outline_unresolved: 0}.

## Change

Edited `tests/test_disposition.py` only:

1. Annotation-flag test: replaced the two subset asserts with exact full-dict pins before (17 keys) and after (29 keys) annotation; level pin kept. `disposition`/`disposition_tag` via `check3.DISPOSITION_MULTI_LABEL_REVIEW`.
2. Level-preserving test: replaced the five summary subset asserts with one exact full summary-dict pin.

## Verification

- `tests/test_disposition.py`: 16 passed.

## Commit

`643040b` test(disposition): pin annotation before/after detail dicts exactly

## Audit for Round CT

1. `test_seeded_foreign_short_is_still_hard` (same file) — the last subset-pinned disposition test: 5 seeded cases, per-case relevant counts 4/2/3/2/2, all HARD, disposition != DISPOSITION_POUR_ASSUMED_WARN. Multi-finding; a full-dict pin would need one representative finding per case or a sorted disposition multiset per case. Concrete CT site: pin the sorted disposition values (and detail key counts) per case exactly.
2. `tests/test_check3.py` grouping asserts (net_a/net_b/clearance sorts at lines 325, 486) — the individual findings there already have full-dict pins nearby; lower value.

## CT Proposal

In `test_seeded_foreign_short_is_still_hard`, probe each case's relevant findings and pin the exact sorted disposition multiset per case (plus detail key count per finding), keeping counts/level asserts.
