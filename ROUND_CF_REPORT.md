# Round CF Report

## Baseline

- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- HEAD confirmed: `d2804eec7959fa5ce88e34b8d696a55683d9cc3c` — `Add Round CE report`
- Target: `tests/test_pour_semantics.py::test_fully_enclosed_line_with_keepout_margin_is_warn` (lines 56–66)
- Baseline command:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py::test_fully_enclosed_line_with_keepout_margin_is_warn -q`
- Baseline result: `1 passed in 0.07s`

## Probe (two separate Python processes)

Replicated the test fixture exactly (`_pour()` polygon GND 100×100 layer 1, plus `Segment("NET", (10.0, 10.0), (90.0, 10.0), 1, "line", "LINE", (1,), width=4.0)`, `scan_elements([_pour(), line], 6, 6)`), printed `finding.kind`, `finding.level`, and `json.dumps(finding.detail, sort_keys=True)`.

- Both processes produced byte-identical output (`cmp` exit 0): `FOREIGN_NET_SHORT WARN`, 36 detail keys.
- Parsed probe JSON was compared programmatically with the exact `finding.detail` JSON block in `ROUND_CE_REPORT.md`: `MATCH_REPORT: True`.
- No discrepancy; safe to edit the test.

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

File edited: `tests/test_pour_semantics.py` only (test `test_fully_enclosed_line_with_keepout_margin_is_warn`).

Kept `len(findings) == 1`, kind/level pins, and `set(finding.detail) == WARN_DETAIL_KEYS`. Replaced the four selected-value asserts (`containment_margin`, `tag`, `clearance`, `disposition`) with one exact full-dict assert `assert finding.detail == {...}` using the probed dict above (JSON `true`/`false` written as Python `True`/`False`; lists kept as lists). The existing comment about keepout margin/half-width was kept above the new assert.

## Verification

- Single test:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py::test_fully_enclosed_line_with_keepout_margin_is_warn -q`
  → `1 passed in 0.07s`
- Full pour semantics file:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_pour_semantics.py -q`
  → `6 passed in 0.11s`

## Commits

- `cb5bec77bec297866835f70a99e4d372d9ade952` — author `caiminqian <caiminqian@gmail.com>`
  `test(pour): pin full detail dict exactly`
  (only `tests/test_pour_semantics.py`, 1 file changed, 50 insertions(+), 4 deletions(-); untracked files not staged)
- Report commit: separate commit containing only `ROUND_CF_REPORT.md` (no push).

## Audit for Round CG

Scanned `tests/test_*.py` for subset-of-detail pinning and remaining weak assertion forms.

Findings:

- Same-file subset pinning remains in three other tests in `tests/test_pour_semantics.py`:
  - `test_line_width_consumes_keepout_margin` (lines 116–126): `len(findings) == 1`, `level == "HARD"`, `set(detail) == HARD_DETAIL_KEYS`, and only `containment_margin`, absence of `tag`, `clearance`, `disposition`.
  - `test_line_crossing_pour_boundary_stays_hard`: exact key set plus selected fields only.
  - `test_via_inside_pour_is_treated_like_pad`: exact key set plus selected fields only.
- `tests/test_disposition.py` pins selected detail fields (some tests without any key-set pin), e.g. `test_full_enclosure_keepout_is_the_only_warn_transition` checks only `tag`, `disposition`, `disposition_predicate["keepout_satisfied"]`, `multi_label_island`; several other tests check one or two detail fields.
- Bare truthiness asserts remain as guards in a few places: `tests/test_kicad.py` (`assert findings`, `assert shorts` before exact length/list pins), `tests/test_disposition.py` (`assert relevant` immediately followed by exact `len(relevant) == expected_counts[...]`), `tests/test_check4.py` (`assert changed` after `assert hit == 1` in a helper). These are followed by stronger asserts, not standalone weak gates.
- `all(...)` loops on findings in `tests/test_sixlayer_v2.py` are preceded by `assert len(findings) == 64`; `tests/test_disposition.py` `all(...)` loops follow exact per-case counts.

## Proposal for Round CG

Concrete site: `tests/test_pour_semantics.py::test_line_width_consumes_keepout_margin`.

Current asserts:

```python
assert len(findings) == 1, findings
assert findings[0].level == "HARD"
assert set(findings[0].detail) == HARD_DETAIL_KEYS
assert findings[0].detail["containment_margin"] == 4.0
assert "tag" not in findings[0].detail
assert findings[0].detail["clearance"] == -6.0
assert findings[0].detail["disposition"] == "multi_label_island_review"
```

Hardening: add one exact `assert findings[0].detail == {...}` pin (can replace the selected-value asserts; keep len/level pins). Probed exact value below, identical in two separate Python processes (`cmp` byte-identical; `FOREIGN_NET_SHORT HARD`, 35 detail keys).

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
