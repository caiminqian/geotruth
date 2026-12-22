# Round CM Report

## Baseline

- Baseline HEAD: `055d7a9` (docs: add Round CL report).
- Dispatch history: Round CM dispatched via pi chain
  (`run_round_cm.sh`, started 2026-12-22T03:36:08Z); all three bohrium
  models returned 402 `plan_exhausted` (pack 1 exhausted), the pi
  fallback chain then died silently: wrapper wrote no rc line, no
  commit, no report. This follows the CL pack-1 402 + pack-2 opencode
  silent death and the CK silent pi death.
- Per the small-task escape rule pre-stated in the CK/CL reports, the
  coordinator completed this round directly with independent
  verification.

## Task

Harden
`tests/test_disposition.py::test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`
(CL audit site): it pinned containment_margin None,
pour_outline_unresolved True, evidence_tags, disposition, level HARD.
Add one exact `assert detail == {...}` full-dict pin.

## Probe

Replicated the fixture in two separate Python processes; sorted-JSON
output was byte-identical (`cmp` clean) and matches the CL report probe
exactly: 1 finding, `FOREIGN_NET_SHORT HARD`, 33 detail keys,
clearance -2.0, center_a [50.0, 50.0], center_b [40.0, 10.0],
co_island true, containment_margin null, disposition
multi_label_island__pour_outline_review, disposition_rule
MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE, pour_outline_unresolved
true; predicate: contains_pour true, foreign_fully_inside_pour false,
island_distinct_labels 2, island_size 2, pour_id pour.

## Change

- `tests/test_disposition.py` only (+49/-8): replaced the four
  selected-field asserts with one exact full-dict assert (33 keys,
  nested disposition_predicate included; disposition value via
  `check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW` constant); kept
  the level pin.
- Code commit: `7cea78a` test(disposition): pin pour outline gap hard
  detail dict exactly. No push from the round itself; GitHub sync via
  push_github.py by coordinator.

## Verification

- Single test: 1 passed.
- `pytest tests/test_disposition.py -q`: 16 passed.
- Tracked diff before commit: only `tests/test_disposition.py`.

## Audit for Round CN

Remaining subset-of-detail pinning (from CL audit, still open):
`tests/test_disposition.py` selected-field tests
(`test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`,
`test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`,
`test_keepout_boundary_mutation_does_not_loosen_the_threshold`,
`test_combined_tags_preserve_the_level_when_both_predicates_fire`),
plus selected detail-field asserts in `tests/test_check3.py`,
`tests/test_kicad.py`, `tests/test_pad_hole_geometry.py`,
`tests/test_pad_zero_copper.py`, `tests/test_sixlayer_v2.py`.

## Proposal for Round CN

Concrete site:
`tests/test_disposition.py::test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`.
It pins detail level HARD, containment_margin 5.999,
pour_outline_unresolved False, no "tag" key, disposition
multi_label_island_review, evidence_tags [multi_label_copper_island],
level HARD. Add one exact `assert detail == {...}` full-dict pin (may
replace selected-field asserts; keep level pin and the no-"tag" pin is
subsumed by the exact dict).

Probed exact detail (two separate processes, byte-identical):
1 finding, `FOREIGN_NET_SHORT HARD`, 33 detail keys, clearance -2.0,
center_a [50.0, 50.0], center_b [50.0, 7.999], co_island true,
containment_margin 5.999, disposition multi_label_island_review,
disposition_rule MULTI_LABEL_CO_ISLAND_NOT_SAME_NET, foreign_kind LINE,
island_n_labels 2, island_size 2, kind_a POUR, kind_b LINE, net_a GND,
net_b NET, pour_id pour, pour_net GND, pour_outline_unresolved false,
primitive_id_a pour, primitive_id_b line, threshold 6.0; predicate:
containment_margin 5.999, contains_pour true,
foreign_fully_inside_pour true, island_distinct_labels 2,
island_size 2, pour_id pour. Fixture: `_pour()` GND polygon plus
Segment("NET", (10.0, 7.999), (90.0, 7.999), 1, "line", "LINE", (1,),
width=4.0), scan/annotate at 6.0/6.0.
