# Round CL Report

## Baseline

- Baseline HEAD: `867b03a` (docs: add Round CK report).
- Dispatch history: Round CL first dispatched via pi chain
  (`run_round_cl.sh`, started 2026-12-22T02:58:04Z); all three bohrium
  models returned 402 `plan_exhausted` (pack 1 exhausted), no rc line,
  no commit. Re-dispatched per loop rule on pack 2 via opencode
  (`run_round_cl2.sh`, `BOHRIUM_CRED_NAME=custom.bohrium-coding-plan-2`,
  model bohrium/deepseek-v4.1-flash-1214, started 2026-12-22T03:12:35Z);
  process died silently: log stayed 0 bytes, wrapper wrote no rc line,
  no commit, no report. This follows five silent opencode deaths on CJ
  and one silent pi death on CK.
- Per the small-task escape rule pre-stated in the CK report, the
  coordinator completed this round directly with independent verification.

## Task

Harden
`tests/test_disposition.py::test_multi_label_label_count_is_recomputed_from_current_labels`
(CK audit site): it pinned island_n_labels/island_size before (2/3) and
after relabel (3/3) plus level HARD. Add exact `assert detail == {...}`
full-dict pins for both states.

## Probe

Replicated the fixture in two separate Python processes; sorted-JSON
output was byte-identical (`cmp` clean) and matches the CK report probe
exactly: both states `FOREIGN_NET_SHORT HARD`, 29 detail keys; before:
1 finding, island_size 3, island_n_labels 2,
disposition_predicate.island_distinct_labels 2; after relabel NET_C:
2 findings, findings[0] island_n_labels 3, island_size 3,
island_distinct_labels 3. Both dicts equal the CK dict except
island_size 3 (both states, incl. predicate) and the after-state label
counts above.

## Change

- `tests/test_disposition.py` only (+84/-4): replaced the four
  selected-field asserts with two exact full-dict asserts (29 keys each,
  nested disposition_predicate included; disposition value via
  `check3.DISPOSITION_MULTI_LABEL_REVIEW` constant); kept the level pin.
- Code commit: `a688b90` test(disposition): pin label-count recompute
  detail dicts exactly. No push from the round itself; GitHub sync via
  push_github.py by coordinator.

## Verification

- Single test: 1 passed.
- `pytest tests/test_disposition.py -q`: 16 passed.
- Full suite `pytest -q`: 188 passed in 339.45s.
- Tracked diff before commit: only `tests/test_disposition.py`.

## Audit for Round CM

Remaining subset-of-detail pinning (from CK audit, still open):
`tests/test_disposition.py` selected-field tests
(`test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`,
`test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`,
`test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`,
`test_keepout_boundary_mutation_does_not_loosen_the_threshold`,
`test_combined_tags_preserve_the_level_when_both_predicates_fire`), plus
selected detail-field asserts in `tests/test_check3.py`,
`tests/test_kicad.py`, `tests/test_pad_hole_geometry.py`,
`tests/test_pad_zero_copper.py`, `tests/test_sixlayer_v2.py`.

## Proposal for Round CM

Concrete site:
`tests/test_disposition.py::test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`.
It pins containment_margin None, pour_outline_unresolved True,
evidence_tags [multi_label_copper_island, pour_outline_unresolved],
disposition DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW, level HARD.
Add one exact `assert detail == {...}` full-dict pin (may replace
selected-field asserts; keep level pin).

Probed exact detail (two separate processes, byte-identical):
1 finding, `FOREIGN_NET_SHORT HARD`, 33 detail keys, clearance -2.0,
center_a [50.0, 50.0], center_b [40.0, 10.0], co_island true,
containment_margin null, disposition
multi_label_island__pour_outline_review, disposition_rule
MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE, foreign_kind LINE,
island_n_labels 2, island_size 2, kind_a POUR, kind_b LINE,
net_a GND, net_b NET, pour_id pour, pour_net GND,
pour_outline_unresolved true, primitive_id_a pour, primitive_id_b line,
threshold 6.0; predicate: contains_pour true,
foreign_fully_inside_pour false, island_distinct_labels 2,
pour_id pour. Fixture: `_pour()` GND polygon plus
Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1, "line", "LINE", (1,),
width=4.0), scan/annotate at 6.0/6.0.
