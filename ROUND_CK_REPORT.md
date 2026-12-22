# Round CK Report

## Baseline

- Baseline HEAD: `2485360` (docs: add Round CJ report).
- Dispatch history: Round CK was dispatched once via the pi chain
  (`run_round_ck.sh`, pi-free bohrium/kimi-k3.1-pro, started
  2026-12-22T02:50:40Z). The process died silently: log stayed 0 bytes,
  wrapper wrote no rc line, no commit, no report, no pi-free call log entry.
  This follows five silent opencode deaths on Round CJ.
- Per the small-task escape rule after repeated subordinate deaths, the
  coordinator completed this round directly with independent verification.
  Round CL is dispatched on the pi chain again; if it also dies silently,
  the coordinator hand-completes it the same way.

## Task

Harden `tests/test_disposition.py::test_multi_label_island_is_evidence_not_exoneration`
(CJ audit site): it pinned level HARD plus selected fields only. Add one
exact `assert detail == {...}` pinning the full detail dict.

## Probe

Replicated the fixture (`Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))`
+ `Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))`,
`scan_elements([first, second], 6.0, 6.0)`, then
`annotate_dispositions(findings, [first, second])`) in two separate Python
processes; sorted-JSON detail output was byte-identical (`cmp` clean):
`FOREIGN_NET_SHORT HARD`, 29 detail keys, clearance 0.0, co_island true,
island_n_labels 2, island_size 2, disposition `multi_label_island_review`,
disposition_rule `MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`. Matches the CJ report
JSON block exactly.

## Change

- `tests/test_disposition.py` only (+42/-6): replaced the six selected-field
  asserts with one exact full-dict assert (29 keys, nested
  disposition_predicate included; disposition value via
  `check3.DISPOSITION_MULTI_LABEL_REVIEW` constant); kept both level pins.
- Code commit: `00dcc43` test(disposition): pin multi-label island hard
  detail dict exactly. No push from the round itself; GitHub sync via
  push_github.py by coordinator.

## Verification

- `pytest tests/test_disposition.py -q`: 16 passed in 2.42s.
- Tracked diff before commit: only `tests/test_disposition.py`.

## Audit for Round CL

Remaining subset-of-detail pinning (from CJ audit, still open):
`tests/test_disposition.py` selected-field tests
(`test_multi_label_label_count_is_recomputed_from_current_labels`,
`test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`,
`test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`,
`test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`,
`test_keepout_boundary_mutation_does_not_loosen_the_threshold`,
`test_combined_tags_preserve_the_level_when_both_predicates_fire`), plus
selected detail-field asserts in `tests/test_check3.py`,
`tests/test_kicad.py`, `tests/test_pad_hole_geometry.py`,
`tests/test_pad_zero_copper.py`, `tests/test_sixlayer_v2.py`.

## Proposal for Round CL

Concrete site:
`tests/test_disposition.py::test_multi_label_label_count_is_recomputed_from_current_labels`.
It pins island_n_labels/island_size before (2/3) and after relabel (3/3)
plus level HARD. Add exact `assert detail == {...}` full-dict pins for both
states (may replace selected-field asserts; keep level pin).

Probed exact details (two separate processes, byte-identical; both
`FOREIGN_NET_SHORT HARD`, 29 keys; before: 1 finding, island_size 3,
island_n_labels 2; after relabel NET_C: 2 findings, findings[0]
island_n_labels 3, island_size 3). Fixture: CK fixture plus
`Circle("NET_A", (-6.0, 0.0), 3.0, 1, "c", "PAD", (1,))`, then
`replace(extra, net="NET_C")`. Both dicts equal the CK dict except
island_size 3 (both), and after-state island_n_labels 3 /
disposition_predicate.island_distinct_labels 3.
