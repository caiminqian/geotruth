# Round AL — tighten partial-detail assertion (baseline e92ab9b)

Target: `tests/test_check3.py::test_thick_foreign_line_is_copper_contact_not_wider_spacing`
(~line 101; synthetic A/B segments, width 4, centerline spacing 3, min_spacing 6).

## Mutation evidence (`/tmp/al_mutation.py` only; src/fixtures untouched)

- BASE y_b=3.0: count=1, kind=FOREIGN_NET_SHORT, level=HARD, net=A,
  x=5.0, y=0.0, clearance=-1.0 (copper envelopes overlap: 3 - 2 - 2 = -1).
  detail: {"kind_a":"LINE","primitive_id_a":"a","net_a":"A","layer_a":1,
  "layers_a":[1],"center_a":[5.0,0.0],"kind_b":"LINE","primitive_id_b":"b",
  "net_b":"B","layer_b":1,"layers_b":[1],"center_b":[5.0,3.0],
  "clearance":-1.0,"threshold":6.0,"level":"HARD","level_before":"HARD",
  "pour_clearance":6.0}
  message: `异网元素 LINE 'A' 与 LINE 'B' 接触/重叠（间距 -1 mil）`
- BROKEN y_b=5.0: count=1, kind=SPACING_VIOLATION (clearance=+1.0 < 6.0),
  no FOREIGN_NET_SHORT. Message: `异网间距 1.000 mil 小于阈值 6 mil：'A' 的 LINE 与 'B' 的 LINE`.
- FARTHER y_b=12.0: count=0 (clearance=8.0 >= 6.0).
- Script ended `MUTATION_EVIDENCE_OK`, rc=0. Values match geometry prediction;
  no src fix needed.

## Test change

Tightened `test_thick_foreign_line_is_copper_contact_not_wider_spacing`:
- asserts `len(findings) == 1` and `len(short) == 1` (exact count, no extras)
- asserts kind/level/net/x=5.0/y=0.0 and full `detail` dict equality
  (clearance -1.0 kept inside detail; threshold/pour_clearance 6.0)
- asserts exact message string above
Test count unchanged: `python3 tests/test_check3.py` -> 17 check3 tests passed, rc=0
(full suite NOT run by design; coordinator verifies).

## Next queue: remaining partial-detail assertions in tests/test_check3.py

`grep -n 'detail\.get\|detail\[' tests/test_check3.py`:
- 97: `test_larger_threshold_reports_real_spacing_violation` (clearance approx 9.569)
- 156: `test_spacing_clearance_is_reduced_by_half_widths` (clearance approx 5.0)
- 172: `test_line_to_pad_distance_uses_the_line_half_width` (clearance approx 3.0)
- 190-192: `test_overlapping_gnd_track_is_foreign_short` (any net_a/net_b match)
- 207: `test_near_parallel_wide_tracks_are_short_at_three_mil_centerline`
  (any net_a/net_b match)
- 224: `test_near_parallel_track_envelope_is_spacing_violation_not_short`
  (clearance approx 3.0)

Proposed next target: `test_overlapping_gnd_track_is_foreign_short` (L182,
assertions L190-192) — currently only `any(...)` net-membership checks;
tighten to exact count/kind/level/net/x/y/full detail/message like this round.
