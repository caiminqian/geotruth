# Round CN Report

## Baseline

- Baseline HEAD: `ddc5855` (docs: add Round CM report).
- Dispatch history: Round CN dispatched via pi chain
  (`run_round_cn.sh`, started 2026-12-22T03:43:39Z); all three bohrium
  models returned 402 `plan_exhausted` (pack 1 exhausted), pi fallback
  exaone returned 403, then the chain died silently: wrapper wrote no rc
  line, no commit, no report. Same pattern as CK/CL/CM.
- Per the small-task escape rule pre-stated in the CK/CL/CM reports, the
  coordinator completed this round directly with independent
  verification.

## Task

Harden
`tests/test_disposition.py::test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`
(CM audit site): it pinned detail level HARD, containment_margin 5.999,
pour_outline_unresolved False, no "tag" key, disposition
multi_label_island_review, evidence_tags, level HARD. Add one exact
`assert detail == {...}` full-dict pin.

## Probe

Replicated the fixture in two separate Python processes; sorted-JSON
output was byte-identical (`cmp` clean) and matches the CM report probe
exactly: 1 finding, `FOREIGN_NET_SHORT HARD`, 33 detail keys,
clearance -2.0, center_a [50.0, 50.0], center_b [50.0, 7.999],
co_island true, containment_margin 5.999, disposition
multi_label_island_review, disposition_rule
MULTI_LABEL_CO_ISLAND_NOT_SAME_NET, pour_outline_unresolved false;
predicate: containment_margin 5.999, contains_pour true,
foreign_fully_inside_pour true, island_distinct_labels 2,
island_size 2, pour_id pour.

## Change

- `tests/test_disposition.py` only (+46/-6): replaced the six
  selected-field asserts (the no-"tag" pin is subsumed by the exact
  dict) with one exact full-dict assert (33 keys, nested
  disposition_predicate included; disposition value via
  `check3.DISPOSITION_MULTI_LABEL_REVIEW` constant); kept the level pin.
- Code commit: `9c53cc3` test(disposition): pin inside-pour margin hard
  detail dict exactly. No push from the round itself; GitHub sync via
  push_github.py by coordinator.

## Verification

- Single test + whole file in one run: 17 passed
  (`test_inside_pour_margin...` plus `tests/test_disposition.py`, i.e.
  the 16-test file with the target counted twice).
- Tracked diff before commit: only `tests/test_disposition.py`.

## Audit for Round CO

Remaining subset-of-detail pinning (from CM audit, still open):
`tests/test_disposition.py` selected-field tests
(`test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`,
`test_keepout_boundary_mutation_does_not_loosen_the_threshold`,
`test_combined_tags_preserve_the_level_when_both_predicates_fire`),
plus selected detail-field asserts in `tests/test_check3.py`,
`tests/test_kicad.py`, `tests/test_pad_hole_geometry.py`,
`tests/test_pad_zero_copper.py`, `tests/test_sixlayer_v2.py`.

## Proposal for Round CO

Concrete site:
`tests/test_disposition.py::test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`.
It pins len 1, kind SPACING_VIOLATION, containment_margin None,
pour_outline_unresolved False, level HARD. Add one exact
`assert detail == {...}` full-dict pin (may replace selected-field
asserts; keep kind and level pins).

Probed exact detail (two separate processes, byte-identical):
1 finding, `SPACING_VIOLATION HARD`, 33 detail keys, clearance 3.0,
center_a [50.0, 50.0], center_b [107.5, 10.0], co_island false,
containment_margin null, disposition foreign_net_hard
(`check3.DISPOSITION_FOREIGN_NET_HARD`), disposition_rule
FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING, evidence_tags [],
foreign_kind LINE, island_n_labels null, island_size null,
kind_a POUR, kind_b LINE, multi_label_island false, net_a GND,
net_b NET, pour_id pour, pour_net GND, pour_outline_unresolved false,
primitive_id_a pour, primitive_id_b line, threshold 6.0; predicate:
containment_margin null, contains_pour true,
foreign_fully_inside_pour false, island_connected false,
island_distinct_labels null, island_size null, pour_id pour.
Fixture: `_pour()` GND polygon plus
Segment("NET", (105.0, 10.0), (110.0, 10.0), 1, "line", "LINE", (1,),
width=4.0), scan/annotate at 6.0/6.0.
