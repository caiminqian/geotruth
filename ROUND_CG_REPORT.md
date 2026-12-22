# Round CG Report

## Baseline

- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- HEAD confirmed: `df9c3e4` — `docs: add Round CF report`
- Target: `tests/test_pour_semantics.py::test_line_width_consumes_keepout_margin`
- Baseline command:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py::test_line_width_consumes_keepout_margin -q`
- Baseline result: `1 passed in 0.08s`

## Probe (two separate Python processes)

Replicated the test fixture exactly (`_pour()` polygon GND 100×100 layer 1, plus
`Segment("NET", (10.0, 10.0), (90.0, 10.0), 1, "line", "LINE", (1,), width=12.0)`,
`scan_elements([_pour(), line], 6, 6)`), printed `finding.kind`, `finding.level`,
and `json.dumps(finding.detail, sort_keys=True)`.

- Both processes produced byte-identical output (`cmp` exit 0): `FOREIGN_NET_SHORT HARD`, 33 detail keys.
- Parsed probe JSON was compared programmatically with the exact `finding.detail` JSON block in
  `ROUND_CF_REPORT.md`: `MATCH_REPORT: True`.
- Discrepancy note: the CF report prose says "35 detail keys", but the CF JSON block itself has
  33 keys and matches the probe exactly (33 keys); `len(finding.detail) == 33`. The dict agrees
  completely, so safe to edit the test. The "35" was a prose count typo in the CF report.

Probed exact `finding.detail` (identical in both processes):

```json
{
  "center_a": [50.0, 50.0],
  "center_b": [50.0, 10.0],
  "clearance": -6.0,
  "co_island": true,
  "containment_margin": 4.0,
  "disposition": "multi_label_island_review",
  "disposition_changed": false,
  "disposition_predicate": {
    "containment_margin": 4.0,
    "contains_pour": true,
    "foreign_fully_inside_pour": true,
    "foreign_kind": "LINE",
    "island_connected": true,
    "island_distinct_labels": 2,
    "island_size": 2,
    "pour_id": "pour",
    "pour_keepout": 6.0,
    "spacing_threshold": 6.0
  },
  "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
  "disposition_tag": "multi_label_island_review",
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
  "level": "HARD",
  "level_after": "HARD",
  "level_before": "HARD",
  "multi_label_island": true,
  "net_a": "GND",
  "net_b": "NET",
  "pour_clearance": 6.0,
  "pour_id": "pour",
  "pour_net": "GND",
  "pour_outline_unresolved": false,
  "primitive_id_a": "pour",
  "primitive_id_b": "line",
  "threshold": 6.0
}
```

## Changes

File edited: `tests/test_pour_semantics.py` only (test
`test_line_width_consumes_keepout_margin`).

Kept `len(findings) == 1`, `findings[0].level == "HARD"`, and
`set(findings[0].detail) == HARD_DETAIL_KEYS`. Replaced the four selected-value
asserts (`containment_margin`, absence of `tag`, `clearance`, `disposition`)
with one exact full-dict assert `assert findings[0].detail == {...}` using the
probed dict above (JSON `true`/`false` written as Python `True`/`False`; lists
kept as lists).

## Verification

- Single test:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py::test_line_width_consumes_keepout_margin -q`
  → `1 passed in 0.09s`
- Full pour semantics file:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py -q`
  → `6 passed in 0.06s`

## Commits

- `8c99d0ea9d3f64d18e79fdb26d062283f0182357` — author `caiminqian <caiminqian@gmail.com>`
  `test(pour): pin hard detail dict exactly`
  (only `tests/test_pour_semantics.py`, 1 file changed, 46 insertions(+), 4 deletions(-); untracked files not staged)
- Report commit: separate commit containing only `ROUND_CG_REPORT.md` (no push).

## Audit for Round CH

Scanned `tests/test_*.py` for subset-of-detail pinning. Findings:

- `tests/test_pour_semantics.py::test_line_crossing_pour_boundary_stays_hard`
  (lines 140–152): exact key set + selected fields (`containment_margin is None`,
  `"tag" not in detail`, `disposition == "multi_label_island__pour_outline_review"`,
  `pour_outline_unresolved is True`), no full-dict pin.
- `tests/test_pour_semantics.py::test_via_inside_pour_is_treated_like_pad`
  (lines 155–168): exact key set + selected fields (`containment_margin == 47.0`,
  `layer_b is None`, `layers_b == [1]`, `layer_a == 1`,
  `tag == "pour-clearance-assumed"`), no full-dict pin.
- `tests/test_disposition.py`: several tests pin only selected detail fields.
  Strongest candidate is `test_full_enclosure_keepout_is_the_only_warn_transition`
  (lines 116–130), which checks only `tag`, `disposition`,
  `disposition_predicate["keepout_satisfied"]`, and `multi_label_island` (no
  exact-dict or key-set pin). Other selected-field tests:
  `test_multi_label_island_is_evidence_not_exoneration`,
  `test_inside_pour_margin_below_keepout_stays_hard_without_a_false_gap_tag`,
  `test_keepout_boundary_mutation_does_not_loosen_the_threshold`, etc. The
  `*_exact_kind_severity_detail_and_message` tests already pin full detail dicts.
- Other files (`test_check3.py`, `test_kicad.py`, `test_pad_hole_geometry.py`,
  `test_pad_zero_copper.py`, `test_sixlayer_v2.py`) also assert selected detail
  fields on fixture-derived findings, while `test_check1.py`/`test_check3.py`
  exact-detail tests already compare full `detail` dicts.

## Proposal for Round CH

Concrete site: `tests/test_disposition.py::test_full_enclosure_keepout_is_the_only_warn_transition`
(lines 116–130).

Current asserts (selected fields only):

```python
assert len(findings) == 1, findings
annotate_dispositions(findings, [pour, line])
finding = findings[0]
assert finding.level == "WARN", finding
assert finding.detail["tag"] == "pour-clearance-assumed"
assert finding.detail["disposition"] == check3.DISPOSITION_POUR_ASSUMED_WARN
assert finding.detail["disposition_predicate"]["keepout_satisfied"] is True
assert finding.detail["multi_label_island"] is True
```

Probed exact `finding.detail` (two separate Python processes, `cmp`
byte-identical; `FOREIGN_NET_SHORT WARN`, 36 detail keys), replicating the test
fixture (`_pour()`, `Segment` width 4.0 at y=10, `scan_elements([pour, line], 6.0, 6.0)`,
`annotate_dispositions(findings, [pour, line])`):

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

Hardening: add one exact `assert finding.detail == {...}` pin (can replace the
selected-field asserts; keep `len`/`level`/`kind` pins).
