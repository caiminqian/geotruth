"""电镀孔焊盘的铜环语义回归测试。

PAD 的 ``hole`` 是钻孔，不是“镀铜实心圆盘”。一条异网走线完全穿过
孔洞时不构成短路；只有落在铜环（外径与内径之间）才应报
``FOREIGN_NET_SHORT``。本文件同时覆盖直接构造的几何基元，以及从
``.epru`` 记录解析 ``PAD`` 时把孔径带入 ``Circle`` 的路径。

运行：python3 tests/test_pad_hole_geometry.py 或 pytest。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import Circle, Polygon, Segment, check_spacing, load_elements, scan_elements


def _record(kind, body, head=None):
    the_head = {"type": kind, "ticket": 1}
    if head:
        the_head.update(head)
    return json.dumps(the_head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _pad_body(hole=None):
    body = {
        "num": "1",
        "centerX": 0.0,
        "centerY": 0.0,
        "padAngle": 0,
        "layerId": 12,
        "plated": True,
        "defaultPad": {"padType": "ELLIPSE", "width": 40.0,
                       "height": 40.0},
    }
    if hole is not None:
        body["hole"] = hole
    return body


def _pad_with_line(hole=None, line_start=(98.0, 100.0),
                   line_end=(102.0, 100.0)):
    lines = [
        _record("DOCHEAD", {"docType": "PCB"}),
        _record("LAYER", {"layerType": "TOP", "layerName": "Top"},
                {"id": '["LAYER",1]'}),
        _record("COMPONENT", {"x": 100.0, "y": 100.0, "angle": 0},
                {"id": "e1"}),
        _record("ATTR", {"parentId": "e1", "layerId": 3, "key": "Footprint",
                         "value": "fp1"}, {"id": "attr1"}),
        _record("DOCHEAD", {"docType": "FOOTPRINT", "uuid": "fp1"}),
        _record("PAD", _pad_body(hole), {"id": "p0"}),
        _record("DOCHEAD", {"docType": "PCB"}),
        _record("PAD_NET", {"padNet": "GND"},
                {"id": '["PAD_NET","e1","1","p0"]'}),
        _record("LINE", {**_line_body(line_start, line_end)},
                {"id": "line0"}),
    ]
    tmp = tempfile.NamedTemporaryFile("w", suffix=".epru", delete=False,
                                      encoding="utf-8")
    tmp.write("\n".join(lines))
    tmp.close()
    return Path(tmp.name)


def _line_body(start, end):
    return {
        "netName": "SIG",
        "layerId": 1,
        "startX": start[0],
        "startY": start[1],
        "endX": end[0],
        "endY": end[1],
        "width": 4.0,
    }


def test_line_through_drill_hole_is_not_a_short():
    line = Segment("SIG", (-2.0, 0.0), (2.0, 0.0), 1, "line", "LINE",
                   (1,), width=4.0)
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,),
                 hole_radius=10.0)
    assert scan_elements([pad, line], 6, 6) == []


def test_line_crossing_annular_copper_is_a_short():
    line = Segment("SIG", (-5.0, 10.5), (5.0, 10.5), 1, "line", "LINE",
                   (1,), width=4.0)
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,),
                 hole_radius=10.0)
    findings = scan_elements([pad, line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].kind == "FOREIGN_NET_SHORT", findings
    assert findings[0].to_dict() == {
        "kind": "FOREIGN_NET_SHORT",
        "message": "异网元素 PAD 'GND' 与 LINE 'SIG' 接触/重叠（间距 -2 mil）",
        "net": "GND",
        "x": 0.0,
        "y": 0.0,
        "detail": {
            "kind_a": "PAD",
            "primitive_id_a": "pad",
            "net_a": "GND",
            "layer_a": 1,
            "layers_a": [1],
            "center_a": [0.0, 0.0],
            "kind_b": "LINE",
            "primitive_id_b": "line",
            "net_b": "SIG",
            "layer_b": 1,
            "layers_b": [1],
            "center_b": [0.0, 10.5],
            "clearance": -2.0,
            "threshold": 6.0,
            "level": "HARD",
            "level_before": "HARD",
            "pour_clearance": 6.0,
            "co_island": True,
            "island_n_labels": 2,
            "island_size": 2,
            "multi_label_island": True,
            "pour_outline_unresolved": False,
            "evidence_tags": ["multi_label_copper_island"],
            "disposition": "multi_label_island_review",
            "disposition_tag": "multi_label_island_review",
            "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
            "disposition_predicate": {
                "island_connected": True,
                "island_distinct_labels": 2,
                "island_size": 2,
                "contains_pour": False,
                "pour_id": None,
                "foreign_kind": "",
                "foreign_fully_inside_pour": False,
                "containment_margin": None,
                "pour_keepout": 6.0,
                "spacing_threshold": 6.0,
            },
            "disposition_changed": False,
            "level_after": "HARD",
        },
        "level": "HARD",
    }, findings


def test_line_in_hole_close_to_copper_is_spacing_not_short():
    # The whole line envelope (centreline plus 2 mil half-width) stays
    # inside the 10 mil drill hole. The remaining copper-ring gap is below
    # the 6 mil threshold, but it is still a real spacing violation.
    line = Segment("SIG", (-0.5, 7.9), (0.5, 7.9), 1, "line", "LINE",
                   (1,), width=4.0)
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,),
                 hole_radius=10.0)
    findings = scan_elements([pad, line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].kind == "SPACING_VIOLATION", findings
    assert findings[0].detail["clearance"] == 0.084, findings
    assert findings[0].to_dict() == {
        "kind": "SPACING_VIOLATION",
        "message": "异网间距 0.084 mil 小于阈值 6 mil：'GND' 的 PAD 与 'SIG' 的 LINE",
        "net": "GND",
        "x": 0.0,
        "y": 0.0,
        "detail": {
            "kind_a": "PAD",
            "primitive_id_a": "pad",
            "net_a": "GND",
            "layer_a": 1,
            "layers_a": [1],
            "center_a": [0.0, 0.0],
            "kind_b": "LINE",
            "primitive_id_b": "line",
            "net_b": "SIG",
            "layer_b": 1,
            "layers_b": [1],
            "center_b": [0.0, 7.9],
            "clearance": 0.084,
            "threshold": 6.0,
            "level": "HARD",
            "level_before": "HARD",
            "pour_clearance": 6.0,
            "co_island": False,
            "island_n_labels": None,
            "island_size": None,
            "multi_label_island": False,
            "pour_outline_unresolved": False,
            "evidence_tags": [],
            "disposition": "foreign_net_hard",
            "disposition_tag": "foreign_net_hard",
            "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
            "disposition_predicate": {
                "island_connected": False,
                "island_distinct_labels": None,
                "island_size": None,
                "contains_pour": False,
                "pour_id": None,
                "foreign_kind": "",
                "foreign_fully_inside_pour": False,
                "containment_margin": None,
                "pour_keepout": 6.0,
                "spacing_threshold": 6.0,
            },
            "disposition_changed": False,
            "level_after": "HARD",
        },
        "level": "HARD",
    }, findings


def test_line_envelope_crossing_inner_copper_ring_is_a_short():
    # At y=9.9 the centreline is only 0.1 mil from the inner ring, but a
    # 4 mil line has 2 mil of copper on each side; its copper obviously
    # overlaps the annulus. This is a hard contact, not clearance 0.087.
    line = Segment("SIG", (-0.5, 9.9), (0.5, 9.9), 1, "line", "LINE",
                   (1,), width=4.0)
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,),
                 hole_radius=10.0)
    findings = scan_elements([pad, line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].kind == "FOREIGN_NET_SHORT", findings
    assert findings[0].detail["clearance"] == -1.913, findings


def test_polygon_wholly_inside_drill_hole_is_not_a_short():
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,),
                 hole_radius=10.0)
    foreign = Polygon("SIG", ((-5.0, -5.0), (5.0, -5.0),
                              (5.0, 5.0), (-5.0, 5.0)),
                      1, "foreign", "PAD", (1,))
    findings = scan_elements([pad, foreign], 6, 6)
    assert len(findings) == 1, findings
    assert [f.kind for f in findings] == ["SPACING_VIOLATION"], findings
    # 间隙 2.93 mil < 6 mil，仍属真实间距问题，不等于“无发现”。
    spacings = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert len(spacings) == 1, findings
    assert spacings[0].kind == "SPACING_VIOLATION", findings
    assert spacings[0].level == "HARD", findings
    assert spacings[0].detail["kind_a"] == "PAD", findings
    assert spacings[0].detail["kind_b"] == "PAD", findings
    assert spacings[0].detail["primitive_id_a"] == "pad", findings
    assert spacings[0].detail["primitive_id_b"] == "foreign", findings
    assert spacings[0].detail["clearance"] == 2.929, findings


def test_polygon_crossing_annular_copper_is_a_short():
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,),
                 hole_radius=10.0)
    foreign = Polygon("SIG", ((-15.0, -5.0), (15.0, -5.0),
                              (15.0, 5.0), (-15.0, 5.0)),
                      1, "foreign", "PAD", (1,))
    findings = scan_elements([pad, foreign], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].kind == "FOREIGN_NET_SHORT", findings


def test_solid_pad_still_reports_line_through_center():
    line = Segment("SIG", (-5.0, 0.0), (5.0, 0.0), 1, "line", "LINE",
                   (1,), width=4.0)
    pad = Circle("GND", (0.0, 0.0), 20.0, 1, "pad", "PAD", (1,))
    findings = scan_elements([line, pad], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].kind == "FOREIGN_NET_SHORT", findings


def test_parsed_plated_pad_carries_drill_radius():
    path = _pad_with_line({"holeType": "ROUND", "width": 20.0,
                           "height": 20.0})
    try:
        elements = load_elements(path)
        assert len(elements) == 2, elements
        pad = next(e for e in elements if e.kind == "PAD")
        assert isinstance(pad, Circle), pad
        assert round(pad.hole_radius, 6) == 10.0, pad
        assert check_spacing(path) == []
    finally:
        path.unlink()


def test_parsed_solid_pad_has_no_drill_radius():
    path = _pad_with_line(hole=None)
    try:
        elements = load_elements(path)
        pad = next(e for e in elements if e.kind == "PAD")
        assert isinstance(pad, Circle), pad
        assert round(pad.hole_radius, 6) == 0.0, pad
        findings = check_spacing(path)
        assert len(findings) == 1, findings
        assert findings[0].kind == "FOREIGN_NET_SHORT", findings
    finally:
        path.unlink()


if __name__ == "__main__":
    test_line_through_drill_hole_is_not_a_short()
    test_line_crossing_annular_copper_is_a_short()
    test_line_in_hole_close_to_copper_is_spacing_not_short()
    # Round ZA 附注处置：本函数此前定
    # 义 9 个只跑 8 个（本行缺失），
    # 现补跑、计数口径与定义一致。
    test_line_envelope_crossing_inner_copper_ring_is_a_short()
    test_polygon_wholly_inside_drill_hole_is_not_a_short()
    test_polygon_crossing_annular_copper_is_a_short()
    test_solid_pad_still_reports_line_through_center()
    test_parsed_plated_pad_carries_drill_radius()
    test_parsed_solid_pad_has_no_drill_radius()
    print("9 pad-hole geometry tests passed")
