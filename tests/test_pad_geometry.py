"""PAD 外形语义回归测试。

``relativeAngle`` 在真实源文件里同时出现在 ``90`` 和 ``null`` 的焊盘上；
两者在同一封装内宽高完全一致。把它当作绝对旋转叠加到 ``padAngle`` 会把
0.5 mm 间距、0.2 mm 宽脚的矩形焊盘旋转成 0.67 mm 宽，与相邻焊盘真正
重叠，从而产生根本不存在的 FOREIGN_NET_SHORT。`padAngle` 仍须生效。
运行：python3 tests/test_pad_geometry.py 或 pytest。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import check_spacing, load_elements


def _record(kind, body, head=None):
    the_head = {"type": kind, "ticket": 1}
    if head:
        the_head.update(head)
    return json.dumps(the_head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _pad_body(num, center_x, width, height, pad_angle=0,
              relative_angle=None):
    body = {
        "num": num,
        "centerX": center_x,
        "centerY": 0.0,
        "padAngle": pad_angle,
        "layerId": 1,
        "plated": True,
        "defaultPad": {"padType": "RECT", "width": width,
                       "height": height},
    }
    if relative_angle is not None:
        body["relativeAngle"] = relative_angle
    return body


def _build(body_pads, nets):
    lines = [
        _record("DOCHEAD", {"docType": "PCB"}),
        _record("LAYER", {"layerType": "TOP", "layerName": "Top"},
                {"id": '["LAYER",1]'}),
        _record("COMPONENT", {"x": 100.0, "y": 100.0, "angle": 0},
                {"id": "e1"}),
        _record("ATTR",
                {"parentId": "e1", "layerId": 3, "key": "Footprint",
                 "value": "fp1"},
                {"id": "attr1"}),
        _record("DOCHEAD", {"docType": "FOOTPRINT", "uuid": "fp1"}),
    ]
    for i, pad in enumerate(body_pads):
        lines.append(_record("PAD", pad, {"id": f"p{i}"}))
    lines.append(_record("DOCHEAD", {"docType": "PCB"}))
    for i, net in enumerate(nets):
        lines.append(_record("PAD_NET", {"padNet": net},
                             {"id": f'["PAD_NET","e1","{i + 1}",'
                              f'"p{i}"]'}))
    tmp = tempfile.NamedTemporaryFile("w", suffix=".epru", delete=False,
                                      encoding="utf-8")
    tmp.write("\n".join(lines))
    tmp.close()
    return Path(tmp.name)


def test_relative_angle_is_not_an_absolute_rotation():
    """0.5 mm pitch 的两脚：相邻焊盘不能仅因 relativeAngle=90 而重叠。"""
    path = _build([
        _pad_body("1", 0.0, 7.874, 30.0, relative_angle=90),
        _pad_body("2", 19.685, 7.874, 30.0, relative_angle=90),
    ], ["NET_A", "NET_B"])
    try:
        findings = check_spacing(path)
        assert findings == [], findings
    finally:
        path.unlink()


def test_pad_angle_is_applied():
    """只有 padAngle 才负责绝对旋转：10×30 在 90° 下必须变为 30×10。"""
    path = _build([
        _pad_body("1", 0.0, 10.0, 30.0, pad_angle=90),
    ], ["NET_A"])
    try:
        elements = load_elements(path)
        assert len(elements) == 1
        points = elements[0].points
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        assert round(max(xs) - min(xs), 3) == 30.0, points
        assert round(max(ys) - min(ys), 3) == 10.0, points
        assert points == ((115.0, 95.0), (115.0, 105.0),
                          (85.0, 105.0), (85.0, 95.0)), points
    finally:
        path.unlink()


def test_relative_angle_does_not_double_pad_angle():
    """padAngle=90 + relativeAngle=90 仍应是 90°，不能叠加成 180°。"""
    path = _build([
        _pad_body("1", 0.0, 10.0, 30.0, pad_angle=90, relative_angle=90),
    ], ["NET_A"])
    try:
        elements = load_elements(path)
        points = elements[0].points
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        assert round(max(xs) - min(xs), 3) == 30.0, points
        assert round(max(ys) - min(ys), 3) == 10.0, points
        assert points == ((115.0, 95.0), (115.0, 105.0),
                          (85.0, 105.0), (85.0, 95.0)), points
    finally:
        path.unlink()


if __name__ == "__main__":
    test_relative_angle_is_not_an_absolute_rotation()
    test_pad_angle_is_applied()
    test_relative_angle_does_not_double_pad_angle()
    print("3 pad-geometry tests passed")
