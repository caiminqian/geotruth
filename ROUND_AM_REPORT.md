# Round AM Report — tighten partial-detail assertion

- Baseline: e8fadf5
- Test commit: 201844d `test(check3): tighten GND/$1N1 foreign short assertions`
- Changed: `tests/test_check3.py::test_overlapping_gnd_track_is_foreign_short`
- Test run: `python3 tests/test_check3.py` -> `17 check3 tests passed`, rc=0
- No full suite run; no push.

## Mutation evidence (`/tmp/am_mutation.py`)

Mutated GND line: `startX=95 startY=-185 endX=115 endY=-185`.
- `total_count=2`, `short_count=2`, `gnd_1n1_short_count=2`
- sorted `(net_a, net_b, clearance)`: `[("$1N1", "GND", -10.0), ("$1N1", "GND", -2.2)]`

Broken variant: `startX=95 startY=-400 endX=115 endY=-400` (same X range, far away).
- `total_count=0`, `short_count=0`, `gnd_1n1_short_count=0`
- No `FOREIGN_NET_SHORT` with `GND`/`$1N1` pair.
- Script output concluded `MUTATION_EVIDENCE_OK`.

## Exact short assertions added

Short clearance `-2.2`:
- `kind="FOREIGN_NET_SHORT"`, `level="HARD"`, `net="$1N1"`, `x=87.2`, `y=-207.2`
- `message="异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -2.2 mil）"`
- `detail` exact equality:
```json
{"center_a":[87.2,-207.2],"center_b":[105.0,-185.0],"clearance":-2.2,"co_island":true,"disposition":"multi_label_island_review","disposition_changed":false,"disposition_predicate":{"containment_margin":null,"contains_pour":false,"foreign_fully_inside_pour":false,"foreign_kind":"","island_connected":true,"island_distinct_labels":2,"island_size":9,"pour_id":null,"pour_keepout":6.0,"spacing_threshold":6.0},"disposition_rule":"MULTI_LABEL_CO_ISLAND_NOT_SAME_NET","disposition_tag":"multi_label_island_review","evidence_tags":["multi_label_copper_island"],"island_n_labels":2,"island_size":9,"kind_a":"LINE","kind_b":"LINE","layer_a":1,"layer_b":1,"layers_a":[1],"layers_b":[1],"level":"HARD","level_after":"HARD","level_before":"HARD","multi_label_island":true,"net_a":"$1N1","net_b":"GND","pour_clearance":6.0,"pour_outline_unresolved":false,"primitive_id_a":"41e89457aba326d9","primitive_id_b":"7a3077466510ddd9","threshold":6.0}
```

Short clearance `-10.0`:
- `kind="FOREIGN_NET_SHORT"`, `level="HARD"`, `net="$1N1"`, `x=143.6`, `y=-185.0`
- `message="异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -10 mil）"`
- `detail` exact equality:
```json
{"center_a":[143.6,-185.0],"center_b":[105.0,-185.0],"clearance":-10.0,"co_island":true,"disposition":"multi_label_island_review","disposition_changed":false,"disposition_predicate":{"containment_margin":null,"contains_pour":false,"foreign_fully_inside_pour":false,"foreign_kind":"","island_connected":true,"island_distinct_labels":2,"island_size":9,"pour_id":null,"pour_keepout":6.0,"spacing_threshold":6.0},"disposition_rule":"MULTI_LABEL_CO_ISLAND_NOT_SAME_NET","disposition_tag":"multi_label_island_review","evidence_tags":["multi_label_copper_island"],"island_n_labels":2,"island_size":9,"kind_a":"LINE","kind_b":"LINE","layer_a":1,"layer_b":1,"layers_a":[1],"layers_b":[1],"level":"HARD","level_after":"HARD","level_before":"HARD","multi_label_island":true,"net_a":"$1N1","net_b":"GND","pour_clearance":6.0,"pour_outline_unresolved":false,"primitive_id_a":"eac46fcae6f8a8f5","primitive_id_b":"7a3077466510ddd9","threshold":6.0}
```

## Next queue: remaining partial-detail assertions

`grep -n 'detail\.get' tests/test_check3.py`:
- L97: `test_larger_threshold_reports_real_spacing_violation` — `any(abs(clearance-9.569)<1e-3)`
- L156: `test_spacing_clearance_is_reduced_by_half_widths` — `abs(clearance-5.0)<1e-9`
- L172: `test_line_to_pad_distance_uses_the_line_half_width` — `abs(clearance-3.0)<1e-9`
- L305: `test_near_parallel_wide_tracks_are_short_at_three_mil_centerline` — `any({net_a,net_b}=={"GND","$1N1"})`
- L322: `test_near_parallel_track_envelope_is_spacing_violation_not_short` — `any(abs(clearance-3.0)<1e-6)`

Proposed next target: L305 (near-parallel GND mutation to 3 mil), tightening short count + exact detail/message like this round; then L322/L97/L172 clearance-only checks.
