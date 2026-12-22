# Round CE Report

## Baseline

- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- HEAD confirmed: `b6e50e13bfdaecf00251a7f6ead1a3ef6b1ebffc` — `Add Round CD report`
- Baseline command:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py::test_duplicate_vcc_flag_creates_islands -q`
- Baseline result: `1 passed in 0.16s`

## Probe (two separate Python processes)

Replicated the test mutation exactly (clone VCC flag at x=400 + 15 ATTRs, `len(extra) == 16 and n_attr == 15`) and called `check_connectivity` in two independent processes.

Both processes returned byte-identical output:

- `len_findings`: `1`
- `kinds`: `['SAME_NET_DISCONNECTED_ISLANDS']`
- `len_hits`: `1`
- `hit_nets`: `['VCC']`
- `hit_details`: `[{'components': [0, 1]}]`
- `hit_messages`: `['网络 VCC 的标号落在 2 个互不相连的导线分量上（同名异岛）']`

No discrepancy; safe to edit the test.

## Changes

File edited: `tests/test_check1.py` only (test `test_duplicate_vcc_flag_creates_islands`).

Replaced the truthiness guard:

```python
assert hits and hits[0].net == "VCC", f"实际发现：{findings}"
```

with exact pins:

```python
assert _kinds(findings) == ["SAME_NET_DISCONNECTED_ISLANDS"], f"实际发现：{findings}"
hits = [f for f in findings
        if f.kind == "SAME_NET_DISCONNECTED_ISLANDS"]
assert len(hits) == 1, f"实际发现：{findings}"
assert hits[0].net == "VCC", f"实际发现：{findings}"
```

All other asserts in the test were kept unchanged.

## Verification

- Single test:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py::test_duplicate_vcc_flag_creates_islands -q`
  → `1 passed in 0.12s`
- Full check1 file:
  `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check1.py -q`
  → `10 passed in 0.17s`

## Commits

- `f57631369ec2011c4443da9462cc73a60afa313e` — author `caiminqian <caiminqian@gmail.com>`
  `test(check1): pin duplicate VCC island hit count exactly`
  (only `tests/test_check1.py`, 1 file changed, 3 insertions(+), 1 deletion(-); untracked files not staged)
- Report commit: separate commit containing only `ROUND_CE_REPORT.md` (no push).

## New Audit (assertion-strength scan)

Scanned `tests/test_arc_polyline.py`, `test_check2.py`, `test_check3.py`, `test_demo_fixture.py`, `test_golden.py`, `test_pad_geometry.py`, `test_pad_hole_geometry.py`, `test_pad_zero_copper.py`, `test_pour_semantics.py`, `test_transform_matrix.py` (plus AST scan of all `tests/test_*.py` for bare truthiness / `any`/`all` / `len()>0` / subset-only patterns).

Findings:

- Zero bare truthiness or `len()>0` asserts on findings/hits in the ten named files; every hit collection uses exact `len(...) == N`, exact kind list, or exact tuple/dict comparison.
- Zero vacuous `all()` on findings in the named files. Across the wider suite, every `all(... for f in findings)` is preceded by an exact length pin (e.g. `test_sixlayer_v2.py` `len(findings) == 64`, `test_kicad.py` `len(shorts) == 1`, `test_disposition.py` `len(relevant) == expected_counts`).
- Remaining weak spot is subset-of-values detail pinning rather than assertion form: several tests check exact detail key set plus selected fields, not the full detail dict.

## Proposal for Round CF

Concrete site: `tests/test_pour_semantics.py::test_fully_enclosed_line_with_keepout_margin_is_warn` (lines 56–66).

Current asserts pin `len(findings) == 1`, kind/level, `set(finding.detail) == WARN_DETAIL_KEYS`, and only 4 detail values (`containment_margin`, `tag`, `clearance`, `disposition`). Other detail values (centers, net names, disposition predicate, evidence tags, etc.) are unpinned; a regression changing any of them would still pass.

Hardening: add one exact `assert finding.detail == {...}` pin (can replace the 4 selected-value asserts). Probed exact value below, identical in two separate Python processes.

Exact `finding.detail` (part 1):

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

Both probe runs produced this exact dict; `len(findings) == 1`, kind `FOREIGN_NET_SHORT`, level `WARN`.
