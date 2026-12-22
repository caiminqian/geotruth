# Round CI Report

## Baseline

- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- HEAD confirmed: `2753be8` — `docs: add Round CH report`
- Target: `tests/test_pour_semantics.py::test_via_inside_pour_is_treated_like_pad`
- Baseline command:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py::test_via_inside_pour_is_treated_like_pad -q`
- Baseline result: `1 passed in 0.05s`

## Probe (two separate Python processes)

Replicated the test fixture exactly (`_pour()` polygon GND 100×100 layer 1,
`Circle("NET", (50.0, 50.0), 3.0, None, "via", "VIA", (1,))`,
`scan_elements([_pour(), via], 6, 6)`, no explicit `annotate_dispositions` call),
printed `finding.kind`, `finding.level`, `len(finding.detail)`, and
`json.dumps(finding.detail, sort_keys=True)`.

- Both processes produced byte-identical output (`cmp` exit 0):
  `FOREIGN_NET_SHORT WARN 36`.
- Parsed probe JSON was compared programmatically with the exact `finding.detail`
  JSON block in `ROUND_CH_REPORT.md`: `MATCH_REPORT: True` (36 keys in both).
- No discrepancy with the CH JSON block; safe to edit the test.

Probed exact `finding.detail` (identical in both processes):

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

## Changes

File edited: `tests/test_pour_semantics.py` only (test
`test_via_inside_pour_is_treated_like_pad`).

Kept `len(findings) == 1`, `findings[0].level == "WARN"`, and the exact key-set
pin `set(findings[0].detail) == WARN_DETAIL_KEYS`. Replaced the selected-field
asserts (`containment_margin == 47.0`, `"layer_b" in detail`,
`layer_b is None`, `layers_b == [1]`, `layer_a == 1`,
`tag == "pour-clearance-assumed"`) with one exact full-dict assert
`assert findings[0].detail == {...}` using the probed dict above (JSON
`true`/`false`/`null` written as Python `True`/`False`/`None`; lists kept as
lists; retained the VIA `layer_b` null comment).

## Verification

- Single test:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py::test_via_inside_pour_is_treated_like_pad -q`
  → `1 passed in 0.07s`
- Full pour-semantics file:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py -q`
  → `6 passed in 0.06s`

## Commits

- `2e07faf25482ddd808f2438adc05c5c41abb7623` — author `caiminqian <caiminqian@gmail.com>`
  `test(pour): pin via warn detail dict exactly`
  (only `tests/test_pour_semantics.py`, 1 file changed, 50 insertions(+), 6 deletions(-);
  untracked files not staged)
- Report commit: separate commit containing only `ROUND_CI_REPORT.md` (no push).

## Audit for Round CJ

Scanned `tests/test_*.py` for remaining subset-of-detail pinning. Findings:

- `tests/test_pour_semantics.py::test_line_crossing_pour_boundary_stays_hard`
  (lines 171–183): exact key set `HARD_DETAIL_KEYS` + selected fields
  (`containment_margin` present and `is None`, `"tag" not in detail`,
  `disposition == "multi_label_island__pour_outline_review"`,
  `pour_outline_unresolved is True`), no full-dict pin. Concrete CJ candidate
  (probed below).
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

## Proposal for Round CJ

Concrete site: `tests/test_pour_semantics.py::test_line_crossing_pour_boundary_stays_hard`
(lines 171–183).

Current asserts (selected fields only):

```python
assert len(findings) == 1, findings
assert findings[0].level == "HARD"
assert set(findings[0].detail) == HARD_DETAIL_KEYS
assert "containment_margin" in findings[0].detail
assert findings[0].detail["containment_margin"] is None
assert "tag" not in findings[0].detail
assert findings[0].detail["disposition"] == (
    "multi_label_island__pour_outline_review")
assert findings[0].detail["pour_outline_unresolved"] is True
```

Probed exact `finding.detail` (two separate Python processes, `cmp`
byte-identical; `FOREIGN_NET_SHORT HARD`, 33 detail keys), replicating the test
fixture (`_pour()`, `Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1, "line",
"LINE", (1,), width=4.0)`, `scan_elements([_pour(), line], 6, 6)`):

```json
{
  "center_a": [50.0, 50.0],
  "center_b": [40.0, 10.0],
  "clearance": -2.0,
  "co_island": true,
  "containment_margin": null,
  "disposition": "multi_label_island__pour_outline_review",
  "disposition_changed": false,
  "disposition_predicate": {
    "containment_margin": null,
    "contains_pour": true,
    "foreign_fully_inside_pour": false,
    "foreign_kind": "LINE",
    "island_connected": true,
    "island_distinct_labels": 2,
    "island_size": 2,
    "pour_id": "pour",
    "pour_keepout": 6.0,
    "spacing_threshold": 6.0
  },
  "disposition_rule": "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE",
  "disposition_tag": "multi_label_island__pour_outline_review",
  "evidence_tags": ["multi_label_copper_island", "pour_outline_unresolved"],
  "foreign_kind": "LINE",
  "island_n_labels": 2,
  "island_size": 2,
  "kind_a": "POUR",
  "kind_b": "LINE",
  "layer_a": 1,
  "layer_b": 1,
  "layers_a": [1],
  "layers_b": [1],
  "level": "HARD",
  "level_after": "HARD",
  "level_before": "HARD",
  "multi_label_island": true,
  "net_a": "GND",
  "net_b": "NET",
  "pour_clearance": 6.0,
  "pour_id": "pour",
  "pour_net": "GND",
  "pour_outline_unresolved": true,
  "primitive_id_a": "pour",
  "primitive_id_b": "line",
  "threshold": 6.0
}
```

Hardening: add one exact `assert findings[0].detail == {...}` pin (can replace
the selected-field asserts; keep `len`/`level` pins).
