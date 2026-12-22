# Round CJ Report

## Baseline

- Baseline HEAD: `8e1a79a` (docs: add Round CI report).
- Dispatch history: Round CJ was dispatched five times via opencode
  (original pack1, retry pack2, retry2 pack2, retry3 code-only pack2,
  retry4 code-only pack1-first/pack2-fallback). All five processes died
  silently with no commit and no report; retry4 log stayed 0 bytes and its
  wrapper wrote no rc line. Pack1 was at 0% and pack2 at about 70%
  (2026-12-22 09:28 balance check), so this was not a both-packs-low stop.
- Per the small-task escape rule after repeated subordinate deaths, the
  coordinator completed this round directly with independent verification,
  and Round CK is dispatched on the pi chain instead of opencode.

## Task

Harden `tests/test_pour_semantics.py::test_line_crossing_pour_boundary_stays_hard`
(CI audit site): it pinned len, level HARD, exact key set
`HARD_DETAIL_KEYS`, and selected fields only. Add one exact
`assert findings[0].detail == {...}` pinning the full detail dict.

## Probe

Replicated the fixture (`_pour()`,
`Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1, "line", "LINE", (1,), width=4.0)`,
`scan_elements([_pour(), line], 6, 6)`) in two separate Python processes;
sorted-JSON detail output was byte-identical (`cmp` clean):
`FOREIGN_NET_SHORT HARD`, 33 detail keys, clearance -2.0,
containment_margin null, disposition
`multi_label_island__pour_outline_review`, disposition_rule
`MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`,
pour_outline_unresolved true. Programmatic comparison against the CI
report JSON block: 33 keys vs 33 keys, dicts equal.

## Change

- `tests/test_pour_semantics.py` only (+47/-6): replaced the selected-field
  asserts with one exact full-dict assert (33 keys, nested
  disposition_predicate included); kept len, level, and exact key-set pins.
- Code commit: `819b61d` test(pour): pin line-crossing hard detail dict exactly.
  No push from the round itself; GitHub sync via push_github.py by coordinator.

## Verification

- `pytest tests/test_pour_semantics.py -q`: 6 passed.
- Full suite `pytest tests/ -q`: 188 passed in 367.83s.
- Tracked diff before commit: only `tests/test_pour_semantics.py`.

## Audit for Round CK

Remaining subset-of-detail pinning (from CI audit, still open):
`tests/test_disposition.py` selected-field tests
(`test_multi_label_island_is_evidence_not_exoneration`,
`test_multi_label_label_count_is_recomputed_from_current_labels`,
`test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`,
`test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`,
`test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`,
`test_keepout_boundary_mutation_does_not_loosen_the_threshold`,
`test_combined_tags_preserve_the_level_when_both_predicates_fire`), plus
selected detail-field asserts in `tests/test_check3.py`,
`tests/test_kicad.py`, `tests/test_pad_hole_geometry.py`,
`tests/test_pad_zero_copper.py`, `tests/test_sixlayer_v2.py`.

## Proposal for Round CK

Concrete site: `tests/test_disposition.py::test_multi_label_island_is_evidence_not_exoneration`
(lines 43-56). It pins level HARD plus selected fields (co_island,
island_n_labels, island_size, multi_label_island, disposition,
disposition_predicate.island_distinct_labels). Add one exact
`assert detail == {...}` full-dict pin (may replace selected-field asserts;
keep level pins).

Probed exact detail (two separate processes, byte-identical;
`FOREIGN_NET_SHORT HARD`, 29 keys), fixture
`Circle("NET_A", (0.0, 0.0), 3.0, 1, "a", "PAD", (1,))` +
`Circle("NET_B", (6.0, 0.0), 3.0, 1, "b", "PAD", (1,))`,
`scan_elements([first, second], 6.0, 6.0)` then
`annotate_dispositions(findings, [first, second])`:

```json
{
  "center_a": [0.0, 0.0], "center_b": [6.0, 0.0], "clearance": 0.0,
  "co_island": true, "disposition": "multi_label_island_review",
  "disposition_changed": false,
  "disposition_predicate": {
    "containment_margin": null, "contains_pour": false,
    "foreign_fully_inside_pour": false, "foreign_kind": "",
    "island_connected": true, "island_distinct_labels": 2,
    "island_size": 2, "pour_id": null, "pour_keepout": 6.0,
    "spacing_threshold": 6.0
  },
  "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
  "disposition_tag": "multi_label_island_review",
  "evidence_tags": ["multi_label_copper_island"],
  "island_n_labels": 2, "island_size": 2, "kind_a": "PAD", "kind_b": "PAD",
  "layer_a": 1, "layer_b": 1, "layers_a": [1], "layers_b": [1],
  "level": "HARD", "level_after": "HARD", "level_before": "HARD",
  "multi_label_island": true, "net_a": "NET_A", "net_b": "NET_B",
  "pour_clearance": 6.0, "pour_outline_unresolved": false,
  "primitive_id_a": "a", "primitive_id_b": "b", "threshold": 6.0
}
```
