# Round CH Report

## Baseline

- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- HEAD confirmed: `c322f38` — `docs: add Round CG report`
- Target: `tests/test_disposition.py::test_full_enclosure_keepout_is_the_only_warn_transition`
- Baseline command:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_disposition.py::test_full_enclosure_keepout_is_the_only_warn_transition -q`
- Baseline result: `1 passed in 0.07s`

## Probe (two separate Python processes)

Replicated the test fixture exactly (`_pour()` polygon GND 100×100 layer 1,
`Segment("NET", (10.0, 10.0), (90.0, 10.0), 1, "line", "LINE", (1,), width=4.0)`,
`scan_elements([pour, line], 6.0, 6.0)`, `annotate_dispositions(findings, [pour, line])`),
printed `finding.kind`, `finding.level`, `len(finding.detail)`, and
`json.dumps(finding.detail, sort_keys=True)`.

- Both processes produced byte-identical output (`cmp` exit 0):
  `FOREIGN_NET_SHORT WARN 36`.
- Parsed probe JSON was compared programmatically with the exact `finding.detail`
  JSON block in `ROUND_CG_REPORT.md`: `MATCH_REPORT: True` (36 keys in both).
- No discrepancy with the CG JSON block; safe to edit the test.

Probed exact `finding.detail` (identical in both processes):

```json
{
  "assumed_keepout_mil": 6.0,
  "center_a": [50.0, 50.0],
  "center_b": [50.0, 10.0],
  "clearance": -2.0,
  "co_island": true,
  "containment_margin": 8.0,
  "disposition": "pour_clearance_assumed_warn",
  "disposition_changed": true,
  "disposition_predicate": {
    "containment_margin": 8.0,
    "contains_pour": true,
    "foreign_fully_inside_pour": true,
    "foreign_kind": "LINE",
    "island_connected": true,
    "island_distinct_labels": 2,
    "island_size": 2,
    "keepout_satisfied": true,
    "pour_id": "pour",
    "pour_keepout": 6.0,
    "spacing_threshold": 6.0
  },
  "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
  "disposition_tag": "pour_clearance_assumed_warn",
  "evidence_tags": ["multi_label_copper_island"],
  "foreign_kind": "LINE",
  "island_n_labels": 2,
  "island_size": 2,
  "kind_a": "POUR",
  "kind_b": "LINE",
  "layer_a": 1,
  "layer_b": 1,
  "layers_a": [1],
  "layers_b": [1],
  "level": "WARN",
  "level_after": "WARN",
  "level_before": "HARD",
  "multi_label_island": true,
  "net_a": "GND",
  "net_b": "NET",
  "pour_clearance": 6.0,
  "pour_clearance_assumed": true,
  "pour_id": "pour",
  "pour_net": "GND",
  "pour_outline_unresolved": false,
  "primitive_id_a": "pour",
  "primitive_id_b": "line",
  "tag": "pour-clearance-assumed",
  "threshold": 6.0
}
```

## Changes

File edited: `tests/test_disposition.py` only (test
`test_full_enclosure_keepout_is_the_only_warn_transition`).

Kept `len(findings) == 1` and `finding.level == "WARN"`. Replaced the four
selected-field asserts (`tag`, `disposition`, `disposition_predicate["keepout_satisfied"]`,
`multi_label_island`) with one exact full-dict assert
`assert finding.detail == {...}` using the probed dict above (JSON `true`/`false`
written as Python `True`/`False`; lists kept as lists; retained the multi-label
island comment).

## Verification

- Single test:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_disposition.py::test_full_enclosure_keepout_is_the_only_warn_transition -q`
  → `1 passed in 0.12s`
- Full disposition file:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_disposition.py -q`
  → `16 passed in 0.27s`

## Commits

- `e3f825f8af09b6a504d886962b9461c7f548594f` — author `caiminqian <caiminqian@gmail.com>`
  `test(disposition): pin warn detail dict exactly`
  (only `tests/test_disposition.py`, 1 file changed, 50 insertions(+), 4 deletions(-);
  untracked files not staged)
- Report commit: separate commit containing only `ROUND_CH_REPORT.md` (no push).

## Audit for Round CI

Scanned `tests/test_*.py` for remaining subset-of-detail pinning. Findings:

- `tests/test_pour_semantics.py::test_line_crossing_pour_boundary_stays_hard`
  (lines 171–183): exact key set `HARD_DETAIL_KEYS` + selected fields
  (`containment_margin is None`, `"tag" not in detail`,
  `disposition == "multi_label_island__pour_outline_review"`,
  `pour_outline_unresolved is True`), no full-dict pin.
- `tests/test_pour_semantics.py::test_via_inside_pour_is_treated_like_pad`
  (lines 186–199): exact key set `WARN_DETAIL_KEYS` + selected fields
  (`containment_margin == 47.0`, `layer_b is None`, `layers_b == [1]`,
  `layer_a == 1`, `tag == "pour-clearance-assumed"`), no full-dict pin.
- `tests/test_disposition.py`: remaining selected-field-only tests include
  `test_multi_label_island_is_evidence_not_exoneration`,
  `test_multi_label_label_count_is_recomputed_from_current_labels`,
  `test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`,
  `test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`,
  `test_pour_spacing_is_not_falsely_reported_as_an_outline_gap`,
  `test_keepout_boundary_mutation_does_not_loosen_the_threshold`,
  `test_combined_tags_preserve_the_level_when_both_predicates_fire`.
  The `*_exact_kind_severity_detail_and_message` tests already pin full
  detail dicts.
- Other files with selected detail-field asserts:
  `tests/test_check3.py` (`net_a`/`net_b`/`clearance` tuples),
  `tests/test_kicad.py`,
  `tests/test_pad_hole_geometry.py`,
  `tests/test_pad_zero_copper.py`,
  `tests/test_sixlayer_v2.py`; `test_check1.py`/`test_check3.py` exact-detail
  tests already compare full `detail` dicts.

## Proposal for Round CI

Concrete site: `tests/test_pour_semantics.py::test_via_inside_pour_is_treated_like_pad`
(lines 186–199).

Current asserts (selected fields only):

```python
assert len(findings) == 1, findings
assert findings[0].level == "WARN"
assert set(findings[0].detail) == WARN_DETAIL_KEYS
assert findings[0].detail["containment_margin"] == 47.0
assert "layer_b" in findings[0].detail
assert findings[0].detail["layer_b"] is None
assert findings[0].detail["layers_b"] == [1]
assert findings[0].detail["layer_a"] == 1
assert findings[0].detail["tag"] == "pour-clearance-assumed"
```

Probed exact `finding.detail` (two separate Python processes, `cmp`
byte-identical; `FOREIGN_NET_SHORT WARN`, 36 detail keys), replicating the test
fixture (`_pour()`, `Circle("NET", (50.0, 50.0), 3.0, None, "via", "VIA", (1,))`,
`scan_elements([_pour(), via], 6, 6)` with no explicit `annotate_dispositions`
call):

```json
{
  "assumed_keepout_mil": 6.0,
  "center_a": [50.0, 50.0],
  "center_b": [50.0, 50.0],
  "clearance": -3.0,
  "co_island": true,
  "containment_margin": 47.0,
  "disposition": "pour_clearance_assumed_warn",
  "disposition_changed": true,
  "disposition_predicate": {
    "containment_margin": 47.0,
    "contains_pour": true,
    "foreign_fully_inside_pour": true,
    "foreign_kind": "VIA",
    "island_connected": true,
    "island_distinct_labels": 2,
    "island_size": 2,
    "keepout_satisfied": true,
    "pour_id": "pour",
    "pour_keepout": 6.0,
    "spacing_threshold": 6.0
  },
  "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
  "disposition_tag": "pour_clearance_assumed_warn",
  "evidence_tags": ["multi_label_copper_island"],
  "foreign_kind": "VIA",
  "island_n_labels": 2,
  "island_size": 2,
  "kind_a": "POUR",
  "kind_b": "VIA",
  "layer_a": 1,
  "layer_b": null,
  "layers_a": [1],
  "layers_b": [1],
  "level": "WARN",
  "level_after": "WARN",
  "level_before": "HARD",
  "multi_label_island": true,
  "net_a": "GND",
  "net_b": "NET",
  "pour_clearance": 6.0,
  "pour_clearance_assumed": true,
  "pour_id": "pour",
  "pour_net": "GND",
  "pour_outline_unresolved": false,
  "primitive_id_a": "pour",
  "primitive_id_b": "via",
  "tag": "pour-clearance-assumed",
  "threshold": 6.0
}
```

Hardening: add one exact `assert findings[0].detail == {...}` pin (can replace
the selected-field asserts; keep `len`/`level` pins).
