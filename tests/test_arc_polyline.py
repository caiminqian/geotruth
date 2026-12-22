"""`ARC` / `CARC` path segments in polygon copper geometry.

The native PCB path stores an arc as ``startX startY ARC angle endX endY``;
the angle is a signed sweep (counter-clockwise positive), not a radius.  A
loader that stops at the first arc silently drops the rest of the outline.
The six-layer fixture does not exercise this branch, so these tests keep it
available for real boards.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import _arc_samples, _parse_polyline, load_elements


def _record(kind, body, head=None):
    the_head = {"type": kind, "ticket": 1}
    if head:
        the_head.update(head)
    return json.dumps(the_head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def test_quarter_arc_preserves_endpoints_and_midpoint():
    points = _parse_polyline([0.0, 0.0, "ARC", 90.0, 10.0, 10.0])
    assert points is not None, points
    assert len(points) == 19, points
    assert points[0] == (0.0, 0.0)
    assert points[-1] == (10.0, 10.0)
    midpoint = points[len(points) // 2]
    distance = ((midpoint[0] - 7.0710678118654755) ** 2
                + (midpoint[1] - 2.9289321881345245) ** 2) ** 0.5
    assert distance < 1e-6, points
    assert points == [
        (0.0, 0.0),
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
        (10.0, 10.0),
    ], points


def test_negative_sweep_uses_the_clockwise_side_of_the_chord():
    points = _parse_polyline([0.0, 0.0, "ARC", -90.0, 10.0, -10.0])
    assert points is not None and len(points) == 19, points
    midpoint = points[len(points) // 2]
    # The arc starts at (0,0), heads east, turns clockwise and ends at
    # (10,-10); its centre is below the chord, so the sampled midpoint lies
    # above the chord midpoint (5,-5).
    assert midpoint == (7.071067811865477, -2.9289321881345263), midpoint
    assert points == [
        (0.0, 0.0),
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
        (10.0, -10.0),
    ], points


def test_consecutive_arcs_turn_by_their_declared_angles():
    # Four corners of the skystar AGND pour.  The loader must keep every arc
    # segment; truncating at the first one leaves only a two-point stub which
    # load_elements rejects.
    path = [
        -351.694, 300.3537, "L", -287.6662, 300.3537,
        "ARC", -45.0, -279.3146, 296.8943,
        "L", -214.8568, 232.4365,
        "ARC", 45.0, -206.5052, 228.9772,
        "L", -188.4824, 228.9772,
        "ARC", -45.0, -180.1307, 225.5178,
        "L", -122.8496, 168.2367, -122.8496, 168.0088,
        -360.0665, 168.0088, -363.505, 171.4474,
        -363.505, 288.5427,
        "ARC", -90.0, -351.694, 300.3537,
    ]
    points = _parse_polyline(path)
    assert points is not None
    assert len(points) == 53, len(points)
    assert points[0] == (-351.694, 300.3537)
    assert points[-1] == (-352.7233964775926, 300.3087555791616), points[-1]
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    assert (min(xs), max(xs)) == (-363.505, -122.8496)
    assert (min(ys), max(ys)) == (168.0088, 300.3537)


def test_load_elements_keeps_a_polyline_with_arcs():
    lines = [
        _record("DOCHEAD", {"docType": "PCB"}),
        _record("LAYER", {"layerType": "TOP", "layerName": "Top"},
                {"id": '["LAYER",1]'}),
        _record("POUR", {"netName": "GND", "layerId": 1,
                         "path": [0, 0, "ARC", 90, 10, 10]},
                {"id": "arc-pour"}),
    ]
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".epru", delete=False, encoding="utf-8")
    handle.write("\n".join(lines))
    handle.close()
    path = Path(handle.name)
    try:
        elements = load_elements(path)
        assert len(elements) == 1, elements
        element = elements[0]
        assert element.kind == "POUR" and element.primitive_id == "arc-pour"
        assert len(element.points) == 19, len(element.points)
    finally:
        path.unlink()


def test_skystar_arc_pour_is_loaded_when_the_corpus_is_available():
    # e1995 is the AGND pour whose outline uses four ARC segments.  The test
    # is corpus-optional so the repository's synthetic fixture suite remains
    # runnable without the large external corpus.
    board = Path(__file__).resolve().parents[2] / "corpus-files" / "liangshanpai-skystar.epru"
    if not board.is_file():
        return
    elements = load_elements(board)
    pours = [element for element in elements
             if element.kind == "POUR" and element.primitive_id == "e1995"]
    assert len(pours) == 1, [(e.net, e.primitive_id, e.kind) for e in elements]
    pour = pours[0]
    assert pour.net == "AGND"
    assert pour.layer == 2
    assert len(pour.points) == 53, len(pour.points)


if __name__ == "__main__":
    test_quarter_arc_preserves_endpoints_and_midpoint()
    test_negative_sweep_uses_the_clockwise_side_of_the_chord()
    test_consecutive_arcs_turn_by_their_declared_angles()
    test_load_elements_keeps_a_polyline_with_arcs()
    test_skystar_arc_pour_is_loaded_when_the_corpus_is_available()
    print("5 ARC/polyline tests passed")