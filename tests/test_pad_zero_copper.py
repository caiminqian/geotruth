"""孔洞吞掉整块铜面的 PAD 不能再按实心铜盘判短路。

``PAD.hole`` 是真实钻孔。圆形电镀 PAD 的孔径等于外径（例如 40 × 40 mil
的外形配 40.2 × 40 的槽孔）时，外圈铜环宽度为零，几何上没有铜面；矩形
PAD 的孔在两个方向都盖住外轮廓时同样如此。旧实现只把这样的 PAD 还原成
实心圆盘 / 矩形，walking through drilling void 被误判为 FOREIGN_NET_SHORT。
本文件先锁住“零铜 PAD 不参与判定”，再用一条很薄但非零的环防止后来者
把整个 PAD 都按孔洞丢弃。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import check_spacing, load_elements, Circle, Polygon


def _record(kind, body, head=None):
    the_head = {"type": kind, "ticket": 1}
    if head:
        the_head.update(head)
    return json.dumps(the_head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _line_body(start, end):
    return {
        "netName": "SIG",
        "layerId": 1,
        "startX": start[0],
        "startY": start[1],
        "endX": end[0],
        "endY": end[1],
        "width": 2.0,
    }


def _pad_body(shape, width, height, hole=None, num="1", layer_id=12):
    body = {
        "num": num,
        "centerX": 0.0,
        "centerY": 0.0,
        "padAngle": 0,
        "layerId": layer_id,
        "plated": True,
        "defaultPad": {"padType": shape, "width": width,
                       "height": height},
    }
    if hole is not None:
        body["hole"] = hole
    return body


def _pad_with_line(shape, width, height, hole=None,
                   line_start=(100.0, 100.0), line_end=(130.0, 100.0)):
    lines = [
        _record("DOCHEAD", {"docType": "PCB"}),
        _record("LAYER", {"layerType": "TOP", "layerName": "Top"},
                {"id": '["LAYER",1]'}),
        _record("COMPONENT", {"x": 100.0, "y": 100.0, "angle": 0},
                {"id": "e1"}),
        _record("ATTR", {"parentId": "e1", "layerId": 3, "key": "Footprint",
                         "value": "fp1"}, {"id": "attr1"}),
        _record("DOCHEAD", {"docType": "FOOTPRINT", "uuid": "fp1"}),
        _record("PAD", _pad_body(shape, width, height, hole),
                 {"id": "p0"}),
        _record("DOCHEAD", {"docType": "PCB"}),
        _record("PAD_NET", {"padNet": "GND"},
                {"id": '["PAD_NET","e1","1","p0"]'}),
        _record("LINE", _line_body(line_start, line_end), {"id": "line0"}),
    ]
    handle = tempfile.NamedTemporaryFile("w", suffix=".epru", delete=False,
                                         encoding="utf-8")
    handle.write("\n".join(lines))
    handle.close()
    return Path(handle.name)


def test_solid_pad_still_reports_line_through_center():
    path = _pad_with_line("ELLIPSE", 40.0, 40.0, None)
    try:
        findings = check_spacing(path)
        assert len(findings) == 1, findings
        assert findings[0].kind == "FOREIGN_NET_SHORT", findings
        assert findings[0].to_dict() == {
            "kind": "FOREIGN_NET_SHORT",
            "message": "异网元素 LINE 'SIG' 与 PAD 'GND' 接触/重叠（间距 -21 mil）",
            "net": "SIG",
            "x": 115.0,
            "y": 100.0,
            "detail": {
                "kind_a": "LINE",
                "primitive_id_a": "line0",
                "net_a": "SIG",
                "layer_a": 1,
                "layers_a": [1],
                "center_a": [115.0, 100.0],
                "kind_b": "PAD",
                "primitive_id_b": "p0",
                "net_b": "GND",
                "layer_b": 12,
                "layers_b": [1],
                "center_b": [100.0, 100.0],
                "clearance": -21.0,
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
    finally:
        path.unlink()


def test_zero_width_annular_ring_is_not_copper():
    # 40 × 40 mil pad, 40.2 × 40 mil slot: short axis equals the outer
    # diameter, so the copper annulus has zero width.
    path = _pad_with_line("ELLIPSE", 40.0, 40.0,
                          {"holeType": "SLOT", "width": 40.2, "height": 40.0})
    try:
        assert [e for e in load_elements(path) if e.kind == "PAD"] == []
        assert check_spacing(path) == []
        findings = check_spacing(path)
        assert findings == [], findings
    finally:
        path.unlink()


def test_partially_covered_circle_keeps_the_wedge_of_copper():
    # Keep a 2 mil annulus: this is not an exemption, the real copper edge
    # is still there.
    path = _pad_with_line("ELLIPSE", 40.0, 40.0,
                          {"holeType": "ROUND", "width": 36.0,
                           "height": 36.0})
    try:
        elements = load_elements(path)
        pads = [e for e in elements if e.kind == "PAD"]
        assert len(pads) == 1 and isinstance(pads[0], Circle), elements
        assert pads[0].hole_radius == 18.0, pads[0]
        findings = check_spacing(path)
        assert len(findings) == 1, findings
        shorts = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
        assert len(shorts) == 1, findings
        assert shorts[0].kind == "FOREIGN_NET_SHORT", findings
        assert shorts[0].level == "HARD", findings
        assert shorts[0].detail["kind_a"] == "LINE", findings
        assert shorts[0].detail["kind_b"] == "PAD", findings
        assert shorts[0].detail["primitive_id_a"] == "line0", findings
        assert shorts[0].detail["primitive_id_b"] == "p0", findings
        assert shorts[0].detail["clearance"] == -1.0, findings
    finally:
        path.unlink()


def test_rect_pad_swallowed_by_hole_is_not_copper():
    # A rectangular outline whose two drilled openings cover both axes has no
    # copper left; it must not create a line contact.
    path = _pad_with_line("RECT", 40.0, 40.0,
                          {"holeType": "SLOT", "width": 40.0,
                           "height": 40.0})
    try:
        assert [e for e in load_elements(path) if e.kind == "PAD"] == []
        assert check_spacing(path) == []
    finally:
        path.unlink()


def test_rect_pad_covered_in_one_axis_only_is_kept():
    # The remaining two copper lugs are still real copper; only treating the
    # whole outline as empty would throw them away.
    path = _pad_with_line("RECT", 40.0, 40.0,
                          {"holeType": "SLOT", "width": 40.0,
                           "height": 20.0})
    try:
        pads = [e for e in load_elements(path) if e.kind == "PAD"]
        assert len(pads) == 1 and isinstance(pads[0], Polygon), pads
    finally:
        path.unlink()


def _main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for test in tests:
        test()
    print(f"{len(tests)} zero-copper pad tests passed")


if __name__ == "__main__":
    _main()
