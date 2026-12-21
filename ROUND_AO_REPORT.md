# Round AO Report (baseline 8c0ead8)

## Scope
- Tightened partial-detail assertion in `tests/test_check3.py`:
  `test_near_parallel_track_envelope_is_spacing_violation_not_short`.
- Test count unchanged: `python3 tests/test_check3.py` -> `17 check3 tests passed`, rc=0.
- No src/fixture changes; no full suite run.
- Commit: `ba810e8` (caiminqian <caiminqian@gmail.com>).

## Step 1 baseline
- `python3 tests/test_check3.py`: 17 passed expected.
- Read lines 335-395 for Round AN exact-dict style.

## Step 2 mutation evidence (`/tmp/ao_mutation.py` only)
- Mutated GND: startX=110 startY=-198 endX=130 endY=-198.
- total findings = 1; kinds = `['SPACING_VIOLATION']`; count = 1.
- Finding: kind=`SPACING_VIOLATION`, level=`HARD`, net=`$1N1`,
  (x, y)=(143.6, -185.0).
- message: `异网间距 3.000 mil 小于阈值 6 mil：'$1N1' 的 LINE 与 'GND' 的 LINE`.
- detail key values: kind_a/b=`LINE`, primitive_id_a=`eac46fcae6f8a8f5`,
  primitive_id_b=`7a3077466510ddd9`, net_a/b=`$1N1`/`GND`, layer_a/b=1,
  layers_a/b=[1], center_a=[143.6, -185.0], center_b=[120.0, -198.0],
  clearance=3.0, threshold=6.0, pour_clearance=6.0, level/before/after=`HARD`,
  disposition=disposition_tag=`foreign_net_hard`,
  disposition_rule=`FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING`,
  disposition_changed=false, co_island=false, evidence_tags=[],
  island_n_labels=null, island_size=null, multi_label_island=false,
  pour_outline_unresolved=false.
- disposition_predicate: contains_pour=false, foreign_fully_inside_pour=false,
  foreign_kind="", pour_id=null, pour_keepout=6.0, spacing_threshold=6.0,
  containment_margin=null, island_connected=false,
  island_distinct_labels=null, island_size=null.
- Clearance 3.0 spacing violation confirmed; no FOREIGN_NET_SHORT.

## Broken variant
- GND moved far away: startX=110 startY=-400 endX=130 endY=-400.
- total findings = 0; kinds = `[]` (no short, no spacing violation).

## Assertions added
- Exact total count == 1, exact kinds list `["SPACING_VIOLATION"]`,
  exact SPACING_VIOLATION count == 1.
- Exact kind/level/net/(x, y) for the clearance-3.0 hit.
- Full `detail` dict equality (Round AN style) and exact `message`.

## Next queue (remaining partial detail.get assertions)
- `tests/test_check3.py:97` `test_larger_threshold_reports_real_spacing_violation`
  (uses `any(abs(f.detail.get("clearance") - 9.569) < 1e-3)`).
- `tests/test_check3.py:156` `test_spacing_clearance_is_reduced_by_half_widths`
  (uses `abs(hits[0].detail.get("clearance") - 5.0) < 1e-9`).
- `tests/test_check3.py:172` `test_line_to_pad_distance_uses_the_line_half_width`
  (uses `abs(findings[0].detail.get("clearance") - 3.0) < 1e-9`).
- Proposed next target: `tests/test_check3.py:97` threshold-10.0 fixture case
  (real corpus 9.569 mil via-pad clearance), tighten via mutation evidence
  first, same exact count/kinds/detail/message pattern.
