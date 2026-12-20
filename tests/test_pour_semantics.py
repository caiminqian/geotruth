"""POUR 避让语义在 LINE / VIA / FILL 上的回归测试。

这些测试不依赖大型语料，直接构造 check3 的几何基元，固定“完整包络 +
充分 keepout 余量 ⇒ WARN”和“边界切割 / 余量不足 ⇒ HARD”的边界。
运行：python -m pytest tests/ -q，或 python3 tests/test_pour_semantics.py。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.check3 import (
    Circle,
    Polygon,
    Segment,
    load_elements,
    scan_elements,
)


def _pour() -> Polygon:
    return Polygon("GND", ((0.0, 0.0), (100.0, 0.0), (100.0, 100.0),
                           (0.0, 100.0)), 1, "pour", "POUR", (1,))


def _levels(findings) -> list[str]:
    return [f.level for f in findings]


def test_fully_enclosed_line_with_keepout_margin_is_warn():
    # 线心到形状边界 10 mil，线宽 4 mil；铜包络到边界还有 8 mil，
    # 足以容纳默认 6 mil anti-pad。
    line = Segment("NET", (10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([_pour(), line], 6, 6)
    assert len(findings) == 1, findings
    finding = findings[0]
    assert finding.kind == "FOREIGN_NET_SHORT"
    assert finding.level == "WARN"
    assert finding.detail.get("containment_margin") == 8.0
    # The keepout margin is boundary-to-copper-edge; the line half-width is
    # already subtracted there and must not be subtracted a second time.
    assert finding.detail.get("tag") == "pour-clearance-assumed"


def test_line_width_consumes_keepout_margin():
    # 同样 8 mil 与边界的中心线距离，但 12 mil 宽线的铜包络只剩 4 mil。
    line = Segment("NET", (10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=12.0)
    findings = scan_elements([_pour(), line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].level == "HARD"
    assert findings[0].detail.get("containment_margin") == 4.0
    assert findings[0].detail.get("tag") is None


def test_line_crossing_pour_boundary_stays_hard():
    line = Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([_pour(), line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].level == "HARD"
    assert findings[0].detail.get("containment_margin") is None
    assert findings[0].detail.get("tag") is None


def test_via_inside_pour_is_treated_like_pad():
    via = Circle("NET", (50.0, 50.0), 3.0, None, "via", "VIA", (1,))
    findings = scan_elements([_pour(), via], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].level == "WARN"
    assert findings[0].detail.get("containment_margin") == 47.0
    # VIA records carry no layerId: the finding keeps that null on the VIA
    # side (``layer_b`` here) while exposing the copper layers that are known.
    assert findings[0].detail.get("layer_b") is None
    assert findings[0].detail.get("layers_b") == [1]
    assert findings[0].detail.get("layer_a") == 1


def _epru_record(kind, body, head=None):
    the_head = {"type": kind, "ticket": 1}
    if head:
        the_head.update(head)
    return (json.dumps(the_head, ensure_ascii=False) + "||" +
            json.dumps(body, ensure_ascii=False) + "|")


def test_load_elements_reads_net_bearing_cu_fill_only():
    lines = [
        _epru_record("DOCHEAD", {"docType": "PCB"}),
        _epru_record("LAYER", {"layerType": "TOP", "layerName": "Top"},
                     {"id": '["LAYER",1]'}),
        # Copper fill with a network: should participate.
        _epru_record("FILL", {"netName": "GND", "layerId": 1,
                              "path": [[0, 0, "L", 100, 0, 100, 100, 0, 100]]},
                     {"id": "fill-routed"}),
        # Same-layer fill without a network: not an identifiable conductor.
        _epru_record("FILL", {"netName": "", "layerId": 1,
                              "path": [[0, 0, "L", 10, 0, 10, 10]]},
                     {"id": "fill-blank"}),
        # A non-copper-layer fill (this fixture's soldering/floating dots).
        _epru_record("FILL", {"netName": "VCC", "layerId": 50,
                              "path": [[0, 0, "L", 10, 0, 10, 10]]},
                     {"id": "fill-solder"}),
    ]
    handle = tempfile.NamedTemporaryFile("w", suffix=".epru",
                                          delete=False, encoding="utf-8")
    handle.write("\n".join(lines))
    handle.close()
    path = Path(handle.name)
    elements = load_elements(path)
    path.unlink()
    assert len(elements) == 1, elements
    element = elements[0]
    assert element.kind == "FILL"
    assert element.net == "GND"
    assert element.layer == 1
    assert element.layers == (1,)
    assert len(element.points) == 4


def test_grid_index_keeps_long_line_candidates_beyond_one_cell():
    # A long line spans many buckets; a pad near its middle must still be
    # found even though the pair's bounding boxes do not share a left-bottom
    # cell.
    line = Segment("A", (0.0, 0.0), (1000.0, 0.0), 1, "long", "LINE",
                   (1,), width=0.0)
    pad = Circle("B", (500.0, 5.0), 2.0, 1, "pad", "PAD", (1,))
    findings = scan_elements([line, pad], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].detail["clearance"] == 3.0


if __name__ == "__main__":
    test_fully_enclosed_line_with_keepout_margin_is_warn()
    test_line_width_consumes_keepout_margin()
    test_line_crossing_pour_boundary_stays_hard()
    test_via_inside_pour_is_treated_like_pad()
    test_load_elements_reads_net_bearing_cu_fill_only()
    test_grid_index_keeps_long_line_candidates_beyond_one_cell()
    print("6 pour-semantics tests passed")
