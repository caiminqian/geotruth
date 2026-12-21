# Round AP — Tighten partial-detail assertion in test_check3

Baseline commit: `f494b3d` (docs: finalize Round AO report details).
Command: `python3 tests/test_check3.py` -> `17 check3 tests passed` (rc=0).
Target: `tests/test_check3.py::test_larger_threshold_reports_real_spacing_violation`
(threshold 10.0; real corpus clearance 9.569 mil VIA-PAD; previously any()
tolerance check on `detail.get("clearance")`).
## Probe evidence (/tmp/ap_probe.py, imports test helpers)

Threshold 10.0 on fixture: total=1, kinds=["SPACING_VIOLATION"].
- kind=SPACING_VIOLATION, level=HARD, net=$1N1, x=200.0, y=-185.0
- message: 异网间距 9.569 mil 小于阈值 10 mil：'$1N1' 的 VIA 与 'GND' 的 PAD
- detail: kind_a=VIA, primitive_id_a=521e6f62e8a0c5d3, net_a=$1N1,
  layer_a=None, layers_a=[1,2,15..46], center_a=[200.0,-185.0],
  kind_b=PAD, primitive_id_b=e15, net_b=GND, layer_b=1, layers_b=[1],
  center_b=[177.148,-229.451], clearance=9.569, threshold=10.0,
  level/level_before/level_after=HARD, pour_clearance=6.0,
  disposition=disposition_tag=foreign_net_hard, disposition_changed=False,
  disposition_rule=FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING,
  disposition_predicate={contains_pour:false, foreign_fully_inside_pour:false,
  foreign_kind:"", pour_id:null, pour_keepout:6.0, spacing_threshold:10.0,
  containment_margin:null, island_connected:false, island_distinct_labels:null,
  island_size:null}, co_island=false, evidence_tags=[],
  island_n_labels=null, island_size=null, multi_label_island=false,
  pour_outline_unresolved=false.
## Broken variant (threshold below 9.569)

Threshold 9.0 on clean fixture: total=0, kinds=[] (9.569 is not reported).
Mutated 3 mil parallel GND track at threshold 9.0: total=1,
kinds=["SPACING_VIOLATION"], net=
## Broken variant
- threshold=9.0 (below the real 9.569 mil clearance): total=0, kinds=[] — no SPACING_VIOLATION emitted.

## Assertions added
- Exact total count: `len(findings) == 1`.
- Exact kinds list: `["SPACING_VIOLATION"]`; single `hits` entry.
- Exact fields: `kind == "SPACING_VIOLATION"`, `level == "HARD"`, `net == "$1N1"`,
  `(x, y) == (200.0, -185.0)`.
- Exact full `detail` dict equality (clearance=9.569, threshold=10.0,
  pour_clearance=6.0, 46-layer tuple list, centers, disposition fields).
- Exact `message` string equality.
- Removed loose `any(abs(clearance-9.569)<1e-3)` and `FOREIGN_NET_SHORT` filter.

## Next queue
Remaining `detail.get` in `tests/test_check3.py` (grep -n):
- L207: `test_spacing_clearance_is_reduced_by_half_widths` — clearance 5.0.
- L223: `test_line_to_pad_distance_uses_the_line_half_width` — clearance 3.0.
Proposed next: L207 `test_spacing_clearance_is_reduced_by_half_widths` (synthetic two-line Segment case; tighten to exact total/kinds/fields/detail/message).

## Repo-wide remaining `detail.get` (grep -rn)
- `tests/test_check3.py`: L207 clearance 5.0, L223 clearance 3.0.
- `tests/test_kicad.py`: L180 clearance tolerance, L194 abs clearance.
- `tests/test_check1.py`: L79/149/235 single-field `.get` equality.
- `tests/test_sixlayer_v2.py`: L116/117/146/171/172/190 tag/pour flags.
- `tests/test_pour_semantics.py`: L42-79 containment_margin/tag/layers.
- `tests/test_disposition.py`: L109 tag None.

Proposal: next tighten test_check3 L207/223 to exact dict/message; then test_kicad clearance tolerances.
