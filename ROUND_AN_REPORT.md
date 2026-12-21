# Round AN Report (baseline e1e5528)

## Scope
- Note: pack1 attempt died silently; this retry reused the already-known
  mutation evidence (not redone conceptually) and tightened the test/report.
- Tightened partial-detail assertion in `tests/test_check3.py`:
  `test_near_parallel_wide_tracks_are_short_at_three_mil_centerline`.
- Test count unchanged: `python3 tests/test_check3.py` -> `17 check3 tests passed`, rc=0.
- No src/fixture changes; no full suite run.

## Step 1 baseline
- `python3 tests/test_check3.py`: 17 passed, rc=0.

## Step 2 mutation evidence (`/tmp/an_mutation.py` only)
- Mutation: GND line -> startX=95 startY=-188 endX=115 endY=-188.
- total findings = 2; FOREIGN_NET_SHORT count = 2.
- sorted (net_a, net_b, clearance):
  `[["$1N1", "GND", -7.0], ["$1N1", "GND", -2.2]]`.
- Copper-overlap expectation confirmed: near-parallel pair clearance = -7.0
  (10 mil tracks, 3 mil centerlines). No src defect.

## Short 1 (near-parallel pair, clearance -7.0)
- kind=`FOREIGN_NET_SHORT`, level=`HARD`, net=`$1N1`, (x, y)=(143.6, -185.0).
- detail: kind_a/b=`LINE`, primitive_id_a=`eac46fcae6f8a8f5`,
  primitive_id_b=`7a3077466510ddd9`, net_a/b=`$1N1`/`GND`, layer_a/b=1,
  layers_a/b=[1], center_a=[143.6, -185.0], center_b=[105.0, -188.0],
  clearance=-7.0, threshold=6.0, level=HARD, level_before/after=HARD,
  pour_clearance=6.0, co_island=true, island_n_labels=2, island_size=9,
  multi_label_island=true, pour_outline_unresolved=false,
  evidence_tags=["multi_label_copper_island"],
  disposition=disposition_tag=`multi_label_island_review`,
  disposition_rule=`MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`,
  disposition_changed=false.
- disposition_predicate: island_connected=true, island_distinct_labels=2,
  island_size=9, contains_pour=false, pour_id=null, foreign_kind="",
  foreign_fully_inside_pour=false, containment_margin=null,
  pour_keepout=6.0, spacing_threshold=6.0.
- message: `异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -7 mil）`.

## Short 2 (clearance -2.2)
- kind=`FOREIGN_NET_SHORT`, level=`HARD`, net=`$1N1`, (x, y)=(87.2, -207.2).
- detail: same shape/values as Short 1 except primitive_id_a=`41e89457aba326d9`,
  center_a=[87.2, -207.2], clearance=-2.2.
- message: `异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -2.2 mil）`.

## Broken variant (GND moved away: startY=endY=-400, X 95..115)
- total findings = 0; FOREIGN_NET_SHORT count = 0;
  GND/$1N1 short pairs = 0.
- Output ended with `MUTATION_EVIDENCE_OK`.

## Assertions added
- Exact total count = 2, exact short count = 2.
- Exact sorted (net_a, net_b, clearance) list.
- For both GND/$1N1 shorts: exact kind, level, net, x, y, full detail dict
  equality (via `_expected_gnd_short_detail`), exact message.

## Next queue
- Remaining partial `detail.get` assertions in `tests/test_check3.py` (grep):
  - L97: `test_larger_threshold_reports_real_spacing_violation` clearance 9.569
  - L156 and L172: clearance 5.0 / 3.0 assertions
  - L390: envelope spacing test clearance 3.0 (`detail.get`)
- Propose next target: baseline L322 envelope spacing test
  (`test_near_parallel_track_envelope_is_spacing_violation_not_short`,
  current ~L389-391), tighten its partial `detail.get("clearance")` any()
  assertion to exact finding fields/detail/message.
