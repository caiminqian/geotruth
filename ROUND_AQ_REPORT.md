# Round AQ — Tighten partial-detail assertion in test_check3

Baseline: requested `508226f`, actual working HEAD `4e9644a` (tree difference is only ROUND_AP_REPORT.md; tests identical).
Command: `python3 tests/test_check3.py` -> `17 check3 tests passed` (rc=0).
Target: `tests/test_check3.py::test_spacing_clearance_is_reduced_by_half_widths` (~L194; synthetic two-line Segment case, clearance 5.0; previously loose `detail.get("clearance")` tolerance plus `FOREIGN_NET_SHORT` absence check).

## Probe evidence (`/tmp/aq_probe.py`, imports test helpers)
Target case (line widths 2.0, centerline 7.0, min_spacing 6.0): total=1, kinds=["SPACING_VIOLATION"].
- kind=SPACING_VIOLATION, severity/level=HARD, net=A, x=5.0, y=0.0
- message: `异网间距 5.000 mil 小于阈值 6 mil：'A' 的 LINE 与 'B' 的 LINE`
- detail (16 keys): kind_a=LINE, primitive_id_a=a, net_a=A, layer_a=1, layers_a=[1], center_a=[5.0,0.0], kind_b=LINE, primitive_id_b=b, net_b=B, layer_b=1, layers_b=[1], center_b=[5.0,7.0], clearance=5.0, threshold=6.0, level=HARD, level_before=HARD, pour_clearance=6.0.
- to_dict keys: `['detail', 'kind', 'level', 'message', 'net', 'x', 'y']`.

## Broken variant
- Move `b_line` to y=9.0 (centerline 9.0, copper gap 7.0 > 6.0): total=0, kinds=[].
- Move `b_line` to y=8.0 (centerline 8.0, copper gap 6.0 == threshold): total=0, kinds=[].

## Assertions added
- Exact total count: `len(findings) == 1`.
- Exact kinds list: `["SPACING_VIOLATION"]`.
- Exact hit fields: kind/severity/level `SPACING_VIOLATION`/`HARD`/`HARD`, net `A`, x `5.0`, y `0.0`; serialized dict excludes `severity`; `normalize_level(...) == "HARD"`.
- Exact full `detail` dict equality (16 keys, clearance 5.0, threshold 6.0, pour_clearance 6.0, centers, primitive ids).
- Exact `message` equality.
- Broken variant: moved-apart y=9.0 lines return `[]`.
- Test count unchanged: 17. Ran only `python3 tests/test_check3.py`, rc=0.

## Next queue: remaining `detail.get` via grep -n
- `tests/test_check3.py`: L260 `test_line_to_pad_distance_uses_the_line_half_width` clearance 3.0 (still loose tolerance).
- `tests/test_kicad.py`: L180, L194 clearance tolerances.
- `tests/test_check1.py`: L79, L149, L235 single-field `.get` equality.
- `tests/test_sixlayer_v2.py`: L116, L117, L146, L171, L172, L190 tag/pour flags.
- `tests/test_pour_semantics.py`: L42, L45, L55, L56, L65, L66, L74, L77, L78, L79.
- `tests/test_disposition.py`: L109 tag None.
Proposed next: tighten `tests/test_check3.py` L260 (`test_line_to_pad_distance_uses_the_line_half_width`, clearance 3.0) to exact total/kinds/fields/detail/message, keeping its farther-line empty assertion; then `tests/test_kicad.py` clearance tolerances.
