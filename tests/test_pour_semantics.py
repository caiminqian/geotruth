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


# Exact key sets for FOREIGN_NET_SHORT pour findings. WARN (assumed
# clearance) findings carry the assumption keys; HARD findings omit them
# entirely (``tag`` is absent, not None).
HARD_DETAIL_KEYS = {
    "center_a", "center_b", "clearance", "co_island", "containment_margin",
    "disposition", "disposition_changed", "disposition_predicate",
    "disposition_rule", "disposition_tag", "evidence_tags", "foreign_kind",
    "island_n_labels", "island_size", "kind_a", "kind_b", "layer_a",
    "layer_b", "layers_a", "layers_b", "level", "level_after",
    "level_before", "multi_label_island", "net_a", "net_b",
    "pour_clearance", "pour_id", "pour_net", "pour_outline_unresolved",
    "primitive_id_a", "primitive_id_b", "threshold",
}
WARN_DETAIL_KEYS = HARD_DETAIL_KEYS | {
    "assumed_keepout_mil", "pour_clearance_assumed", "tag",
}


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
    assert set(finding.detail) == WARN_DETAIL_KEYS
    # The keepout margin is boundary-to-copper-edge; the line half-width is
    # already subtracted there and must not be subtracted a second time.
    assert finding.detail == {
        "assumed_keepout_mil": 6.0,
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 10.0],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": 8.0,
        "disposition": "pour_clearance_assumed_warn",
        "disposition_changed": True,
        "disposition_predicate": {
            "containment_margin": 8.0,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "keepout_satisfied": True,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
        "disposition_tag": "pour_clearance_assumed_warn",
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "WARN",
        "level_after": "WARN",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_clearance_assumed": True,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "tag": "pour-clearance-assumed",
        "threshold": 6.0,
    }


def test_line_width_consumes_keepout_margin():
    # 同样 8 mil 与边界的中心线距离，但 12 mil 宽线的铜包络只剩 4 mil。
    line = Segment("NET", (10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=12.0)
    findings = scan_elements([_pour(), line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].level == "HARD"
    assert set(findings[0].detail) == HARD_DETAIL_KEYS
    assert findings[0].detail == {
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 10.0],
        "clearance": -6.0,
        "co_island": True,
        "containment_margin": 4.0,
        "disposition": "multi_label_island_review",
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": 4.0,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }


def test_line_crossing_pour_boundary_stays_hard():
    line = Segment("NET", (-10.0, 10.0), (90.0, 10.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([_pour(), line], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].level == "HARD"
    assert set(findings[0].detail) == HARD_DETAIL_KEYS
    assert findings[0].detail == {
        "center_a": [50.0, 50.0],
        "center_b": [40.0, 10.0],
        "clearance": -2.0,
        "co_island": True,
        "containment_margin": None,
        "disposition": "multi_label_island__pour_outline_review",
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": True,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "LINE",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE",
        "disposition_tag": "multi_label_island__pour_outline_review",
        "evidence_tags": ["multi_label_copper_island",
                          "pour_outline_unresolved"],
        "foreign_kind": "LINE",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": True,
        "primitive_id_a": "pour",
        "primitive_id_b": "line",
        "threshold": 6.0,
    }


def test_via_inside_pour_is_treated_like_pad():
    via = Circle("NET", (50.0, 50.0), 3.0, None, "via", "VIA", (1,))
    findings = scan_elements([_pour(), via], 6, 6)
    assert len(findings) == 1, findings
    assert findings[0].level == "WARN"
    assert set(findings[0].detail) == WARN_DETAIL_KEYS
    # VIA records carry no layerId: the finding keeps that null on the VIA
    # side (``layer_b`` here) while exposing the copper layers that are known.
    assert findings[0].detail == {
        "assumed_keepout_mil": 6.0,
        "center_a": [50.0, 50.0],
        "center_b": [50.0, 50.0],
        "clearance": -3.0,
        "co_island": True,
        "containment_margin": 47.0,
        "disposition": "pour_clearance_assumed_warn",
        "disposition_changed": True,
        "disposition_predicate": {
            "containment_margin": 47.0,
            "contains_pour": True,
            "foreign_fully_inside_pour": True,
            "foreign_kind": "VIA",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
            "keepout_satisfied": True,
            "pour_id": "pour",
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "POUR_FULL_ENCLOSURE_AND_KEEPOUT",
        "disposition_tag": "pour_clearance_assumed_warn",
        "evidence_tags": ["multi_label_copper_island"],
        "foreign_kind": "VIA",
        "island_n_labels": 2,
        "island_size": 2,
        "kind_a": "POUR",
        "kind_b": "VIA",
        "layer_a": 1,
        "layer_b": None,
        "layers_a": [1],
        "layers_b": [1],
        "level": "WARN",
        "level_after": "WARN",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "GND",
        "net_b": "NET",
        "pour_clearance": 6.0,
        "pour_clearance_assumed": True,
        "pour_id": "pour",
        "pour_net": "GND",
        "pour_outline_unresolved": False,
        "primitive_id_a": "pour",
        "primitive_id_b": "via",
        "tag": "pour-clearance-assumed",
        "threshold": 6.0,
    }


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
