# Round EF Report

## Baseline and scope
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `e6974c2` (`docs: add Round EE report`)
- Scope: pin exact computed results in `tests/test_arc_polyline.py` only; no production change, no push, no existing `ROUND_*_REPORT.md` edited.
- Values derived by importing `_parse_polyline` from the test module and printing `repr(points)`; no rounding applied (existing tests do not round these point tuples). All existing assertions kept.

## Pinned values

### `test_quarter_arc_preserves_endpoints_and_midpoint`
`_parse_polyline([0.0, 0.0, "ARC", 90.0, 10.0, 10.0])` now pins the full 19-point result exactly:
```python
[(0.0, 0.0),
 (0.8715574274765815, 0.03805301908254499),
 (1.7364817766693044, 0.15192246987792046),
 (2.588190451025208, 0.3407417371093171),
 (3.420201433256689, 0.6030737921409166),
 (4.226182617406995, 0.9369221296335013),
 (5.0, 1.3397459621556127),
 (5.735764363510462, 1.8084795571100827),
 (6.427876096865395, 2.33955556881022),
 (7.071067811865477, 2.9289321881345263),
 (7.660444431189782, 3.5721239031346084),
 (8.191520442889919, 4.26423563648954),
 (8.660254037844387, 5.000000000000001),
 (9.0630778703665, 5.773817382593007),
 (9.396926207859085, 6.579798566743314),
 (9.659258262890685, 7.411809548974794),
 (9.848077530122081, 8.263518223330697),
 (9.961946980917457, 9.128442572523419),
 (10.0, 10.0)]
```

### `test_negative_sweep_uses_the_clockwise_side_of_the_chord`
`_parse_polyline([0.0, 0.0, "ARC", -90.0, 10.0, -10.0])` now pins the full 19-point result exactly:
```python
[(0.0, 0.0),
 (0.8715574274765815, -0.03805301908254499),
 (1.7364817766693044, -0.15192246987792046),
 (2.588190451025208, -0.3407417371093171),
 (3.420201433256689, -0.6030737921409166),
 (4.226182617406995, -0.9369221296335013),
 (5.0, -1.3397459621556127),
 (5.735764363510462, -1.8084795571100827),
 (6.427876096865395, -2.33955556881022),
 (7.071067811865477, -2.9289321881345263),
 (7.660444431189782, -3.5721239031346084),
 (8.191520442889919, -4.26423563648954),
 (8.660254037844387, -5.000000000000001),
 (9.0630778703665, -5.773817382593007),
 (9.396926207859085, -6.579798566743314),
 (9.659258262890685, -7.411809548974794),
 (9.848077530122081, -8.263518223330697),
 (9.961946980917457, -9.128442572523419),
 (10.0, -10.0)]
```

## Verification
- Command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_arc_polyline.py -q`
- Result: `5 passed` (0 failed, 0 skipped) before and after pinning.
- Code commit: `cf4c86c` — `test(arc_polyline): pin arc endpoints and sweep exactly` (only `tests/test_arc_polyline.py`, 42 insertions).

## EG proposal (proposal only, no code change)
- Next file: `tests/test_pad_geometry.py` (3 tests, 0 exact-dict pins per EB audit table; not previously done).
- At most 2 specific tests to pin next:
  1. `test_pad_angle_is_applied` (L84): currently checks only rounded width/height (`round(..., 3)`); add an exact pin of the full computed `elements[0].points` polygon (derived by running the loader), keeping the existing rounded assertions.
  2. `test_relative_angle_does_not_double_pad_angle` (L101): add an exact pin of the full computed `elements[0].points` polygon, confirming the 90° (not 180°) orientation, keeping the existing rounded assertions.
