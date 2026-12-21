# Round AR Report

Baseline: commit 38eba92 (`docs(round-aq): report spacing assertion tightening`).
Target: `tests/test_check3.py` -> `test_line_to_pad_distance_uses_the_line_half_width`
(around line 248; clearance tolerance via `detail.get("clearance", 0.0)` at old L260).

Baseline command: `python3 tests/test_check3.py` -> `17 check3 tests passed`, rc=0.

Repo state before work had many pre-existing untracked logs/briefs; none were staged or modified.
Only `tests/test_check3.py` and `ROUND_AR_REPORT.md` are part of this round's commits.

## Probe evidence (`/tmp/ar_probe.py`)

Target case: `pad = Polygon("BUS", ...)`, `line = Segment("NET", (5,15)-(5,20), width=4.0)`,
`scan_elements([pad, line], min_spacing=6.0)`.
- total: 1
- kinds: `["SPACING_VIOLATION"]`
- kind: `SPACING_VIOLATION`; level: `HARD`; severity: `HARD`
- net: `BUS`; x: `5.0`; y: `5.0`
- message: `异网间距 3.000 mil 小于阈值 6 mil：'BUS' 的 PAD 与 'NET' 的 LINE`
- detail keys (29): kind_a, primitive_id_a, net_a, layer_a, layers_a, center_a,
  kind_b, primitive_id_b, net_b, layer_b, layers_b, center_b, clearance, threshold,
  level, level_before, pour_clearance, co_island, island_n_labels, island_size,
  multi_label_island, pour_outline_unresolved, evidence_tags, disposition,
  disposition_tag, disposition_rule, disposition_predicate, disposition_changed,
  level_after.
- key values: clearance 3.0; threshold 6.0; center_a [5.0, 5.0]; center_b [5.0, 17.5];
  disposition `foreign_net_hard`; disposition_rule
  `FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING`; predicate pour_keepout 6.0,
  spacing_threshold 6.0.
- to_dict keys: kind, message, net, x, y, detail, level (severity absent).

## Counter-case / farther-line variant

Farther line control: `Segment("NET", (5,19)-(5,24), width=4.0)` against the same pad,
`min_spacing=6.0`.
- FARTHER total: 0
- FARTHER kinds: `[]`

The observed numbers matched the expected 1 target finding with clearance 3.0 and
0 findings for the farther line; nothing was forced or adjusted. `to_dict()` contains
7 top-level keys (`kind`, `message`, `net`, `x`, `y`, `detail`, `level`) and no `severity`.

## Assertions tightened

Replaced the clearance-only `detail.get(...)` tolerance with exact assertions:
- total: `len(findings) == 1`
- exact kinds list: `[f.kind for f in findings] == ["SPACING_VIOLATION"]`
- exact scalar fields: kind, level, net (`BUS`), x (`5.0`), y (`5.0`)
- exact full `detail` dict equality (all 29 keys, including nested
  `disposition_predicate` with `pour_keepout: 6.0`, `spacing_threshold: 6.0`)
- exact message string
- kept the farther-line empty-result assertion unchanged.

Verification: `python3 tests/test_check3.py` -> `17 check3 tests passed`, rc=0.
Test count unchanged at 17. Full suite was not run. No src/fixture changes.

## Queue: remaining `detail.get` across tests (`grep -rn "detail\.get" tests/`)

- `tests/test_check1.py`: 3 (L79 designator, L149 target, L235 wire_ids)
- `tests/test_sixlayer_v2.py`: 6 (L116/117/146/171/172/190 tag & pour_clearance_assumed)
- `tests/test_kicad.py`: 2 (L180, L194 clearance via `abs(...) < 1e-3` / `<= 1e-9`)
- `tests/test_pour_semantics.py`: 10 (L42/45/55/56/65/66/74/77/78/79 containment_margin/tag/layers)
- `tests/test_disposition.py`: 1 (L109 tag)
- `tests/test_check3.py`: 0 after this round.

Proposed next: `tests/test_kicad.py` clearance tolerances at L180 and L194 — replace
`abs(f.detail.get("clearance", ...) - expected)` approximations with exact/actual-value
assertions after probing the exact emitted detail dicts.
