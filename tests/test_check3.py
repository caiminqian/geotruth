"""检查③（异网几何间距/短路）测试。

好样本：真实导出的布线 PCB（tests/fixtures/pcb_wired/PCB2.epcb2）。
坏样本：对同一份语料做真实格式变异（逐行 ``head||body|`` 不变）：把 GND 走线改
成与 ``$1N1`` 走线重叠 → FOREIGN_NET_SHORT；再改到 3 mil 平行距离、
不接触 → SPACING_VIOLATION。

同时覆盖：默认阈值上 9.569 mil 的真实间距在阈值抬到 10 mil 时升级为
SPACING_VIOLATION（阈值可配置、按实测报数，不硬凑零）。

运行：python -m pytest tests/ -q，或用纯 python runner 逐个调用 test_* 函数。
"""
import contextlib
import io
import json
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# check3_mod 显式模块导入（XT 交叉残留
# 明示）：舌形 gap 等用例直调私有
# check3_mod._distance/_pad_center 等，
# 不靠函数内局部 import 或星号导入，
# 模块别名在文件头一次绑定。
from geotruth import check3 as check3_mod, cli, kicad
from geotruth.check3 import (Circle, Polygon, Segment, _float,
                             annotate_dispositions, check_spacing,
                             disclose_foreign_lt4_clusters,
                             foreign_lt4_cluster_ledger, load_elements,
                             scan_elements, summarize_spacing_bands)
from geotruth.report_html import normalize_level

FIXTURE = Path(__file__).parent / "fixtures" / "pcb_wired" / "PCB2.epcb2"


def _kinds(findings):
    return [f.kind for f in findings]


def _read_lines():
    return FIXTURE.read_text(encoding="utf-8").splitlines()


def _split(line):
    try:
        head_s, body_s = line.split("||", 1)
        body_s = body_s.rstrip("|")
        return json.loads(head_s), (json.loads(body_s) if body_s else {})
    except (ValueError, json.JSONDecodeError):
        return {}, {}


def _join(head, body):
    return json.dumps(head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _write_tmp(lines):
    f = tempfile.NamedTemporaryFile("w", suffix=".epcb2",
                                    delete=False, encoding="utf-8")
    f.write("\n".join(lines))
    f.close()
    return Path(f.name)


def _capture_cli(argv):
    from geotruth import cli
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _mutate_gnd_line(lines, **kwargs):
    """改写 netName 为 GND 的那条有效走线（GND 有且只有一条）。"""
    hits = 0
    out = []
    for line in lines:
        head, body = _split(line)
        if head.get("type") == "LINE" and body.get("netName") == "GND":
            body = dict(body, **kwargs)
            line = _join(head, body)
            hits += 1
        out.append(line)
    assert hits == 1, f"fixture 中 GND 有效走线数应为 1，实际 {hits}"
    return out


def test_clean_fixture_has_no_foreign_net_short():
    findings = check_spacing(FIXTURE)
    assert not [f for f in findings if f.kind == "FOREIGN_NET_SHORT"], findings
    # 同网 VCC / $1N1 / GND 的走线与焊盘不应进入判定，本语料默认阈值下
    # 实测也无间距违规（没硬凑零）。
    assert findings == [], findings


def test_clean_fixture_models_expected_elements():
    elements = load_elements(FIXTURE)
    counts = {}
    for e in elements:
        counts[e.kind] = counts.get(e.kind, 0) + 1
    assert counts == {"LINE": 7, "VIA": 1, "PAD": 4}, counts
    nets = {e.net for e in elements}
    assert nets == {"VCC", "GND", "$1N1"}, nets


def test_larger_threshold_reports_real_spacing_violation():
    findings = check_spacing(FIXTURE, min_spacing=10.0)
    assert len(findings) == 1, findings
    assert _kinds(findings) == ["SPACING_VIOLATION"], findings
    hits = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert len(hits) == 1, findings
    hit = hits[0]
    assert hit.kind == "SPACING_VIOLATION"
    assert hit.level == "HARD"
    assert hit.net == "$1N1"
    assert (hit.x, hit.y) == (200.0, -185.0)
    expected_detail = {
        "kind_a": "VIA",
        "primitive_id_a": "521e6f62e8a0c5d3",
        "net_a": "$1N1",
        "layer_a": None,
        "layers_a": [1, 2, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26,
                     27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40,
                     41, 42, 43, 44, 45, 46],
        "kind_b": "PAD",
        "primitive_id_b": "e15",
        "net_b": "GND",
        "layer_b": 1,
        "layers_b": [1],
        "center_a": [200.0, -185.0],
        "center_b": [177.148, -229.451],
        "clearance": 9.569,
        "threshold": 10.0,
        "pour_clearance": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "level_after": "HARD",
        "disposition": "foreign_net_hard",
        "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
        "disposition_tag": "foreign_net_hard",
        "disposition_changed": False,
        "disposition_predicate": {
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 10.0,
            "containment_margin": None,
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
        },
        "co_island": False,
        "evidence_tags": [],
        "island_n_labels": None,
        "island_size": None,
        "multi_label_island": False,
        "pour_outline_unresolved": False,
    }
    assert hit.detail == expected_detail, hit.detail
    assert hit.message == (
        "异网间距 9.569 mil 小于阈值 10 mil：'$1N1' 的 VIA 与 'GND' 的 PAD"
    ), hit.message
    expected_hit = {
        "kind": "SPACING_VIOLATION",
        "message": (
            "异网间距 9.569 mil 小于阈值 10 mil：'$1N1' 的 VIA 与 'GND' 的 PAD"
        ),
        "net": "$1N1",
        "x": 200.0,
        "y": -185.0,
        "detail": expected_detail,
        "level": "HARD",
    }
    assert hit.to_dict() == expected_hit, hit.to_dict()
    assert [f.to_dict() for f in findings] == [expected_hit], findings


def test_thick_foreign_line_is_copper_contact_not_wider_spacing():
    # 两条外网水平线：中心线距 3 mil，但各宽 4 mil（半宽各 2 mil），
    # 铜包络应当在中心线距离为 3 mil 时已经重叠。
    a_line = Segment(net="A", a=(0.0, 0.0), b=(10.0, 0.0),
                     layer=1, primitive_id="a", width=4.0)
    b_line = Segment(net="B", a=(0.0, 3.0), b=(10.0, 3.0),
                     layer=1, primitive_id="b", width=4.0)
    findings = scan_elements([a_line, b_line], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings
    short = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert len(short) == 1, findings
    f = short[0]
    assert f.kind == "FOREIGN_NET_SHORT"
    assert f.level == "HARD"
    assert f.net == "A"
    assert f.x == 5.0
    assert f.y == 0.0
    expected_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "a",
        "net_a": "A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 0.0],
        "kind_b": "LINE",
        "primitive_id_b": "b",
        "net_b": "B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 3.0],
        "clearance": -1.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
    }
    assert f.detail == expected_detail, f.detail
    assert f.message == (
        "异网元素 LINE 'A' 与 LINE 'B' 接触/重叠（间距 -1 mil）"
    ), f.message
    expected_hit = {
        "kind": "FOREIGN_NET_SHORT",
        "message": "异网元素 LINE 'A' 与 LINE 'B' 接触/重叠（间距 -1 mil）",
        "net": "A",
        "x": 5.0,
        "y": 0.0,
        "detail": expected_detail,
        "level": "HARD",
    }
    assert f.to_dict() == expected_hit, f.to_dict()
    assert [x.to_dict() for x in findings] == [expected_hit], findings


def test_spacing_clearance_is_reduced_by_half_widths():
    # 平行中心线距 7 mil、各宽 2 mil：铜包络净间距应为 7 - 1 - 1 = 5 mil，
    # 低于 6 mil 阈值，因此升级为 SPACING_VIOLATION（而不是未接触的短路）。
    a_line = Segment(net="A", a=(0.0, 0.0), b=(10.0, 0.0),
                     layer=1, primitive_id="a", width=2.0)
    b_line = Segment(net="B", a=(0.0, 7.0), b=(10.0, 7.0),
                     layer=1, primitive_id="b", width=2.0)
    findings = scan_elements([a_line, b_line], min_spacing=6.0,
                             attach_dispositions=False)
    assert len(findings) == 1, findings
    assert [f.kind for f in findings] == ["SPACING_VIOLATION"], findings
    hit = findings[0]
    assert hit.kind == "SPACING_VIOLATION"
    assert hit.severity == "HARD"
    assert hit.level == "HARD"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # severity 是 level 的只读别名
    assert serialized["kind"] == "SPACING_VIOLATION"
    assert serialized["level"] == "HARD"
    assert normalize_level(serialized) == "HARD"
    assert serialized["net"] == "A"
    assert serialized["x"] == 5.0
    assert serialized["y"] == 0.0
    expected_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "a",
        "net_a": "A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 0.0],
        "kind_b": "LINE",
        "primitive_id_b": "b",
        "net_b": "B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 7.0],
        "clearance": 5.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
    }
    assert serialized["detail"] == expected_detail
    assert serialized["message"] == (
        "异网间距 5.000 mil 小于阈值 6 mil：'A' 的 LINE 与 'B' 的 LINE"
    )
    expected_serialized = {
        "kind": "SPACING_VIOLATION",
        "message": "异网间距 5.000 mil 小于阈值 6 mil：'A' 的 LINE 与 'B' 的 LINE",
        "net": "A",
        "x": 5.0,
        "y": 0.0,
        "detail": expected_detail,
        "level": "HARD",
    }
    assert serialized == expected_serialized, serialized
    assert [x.to_dict() for x in findings] == [expected_serialized], findings

    # Moving the lines apart to a 7 mil copper gap opens the 6 mil gate
    # and must report no findings at all.
    b_far = Segment(net="B", a=(0.0, 9.0), b=(10.0, 9.0),
                    layer=1, primitive_id="b", width=2.0)
    assert scan_elements([a_line, b_far], min_spacing=6.0,
                         attach_dispositions=False) == []


def test_line_to_pad_distance_uses_the_line_half_width():
    # A 4 mil line whose centerline is 5 mil from a rectangular pad edge
    # leaves a 3 mil copper-to-copper gap; the line's half-width must be
    # subtracted, not only the pad's already-explicit polygon envelope.
    pad = Polygon("BUS", ((0.0, 0.0), (0.0, 10.0),
                          (10.0, 10.0), (10.0, 0.0)), 1,
                  "pad", "PAD", (1,))
    line = Segment("NET", (5.0, 15.0), (5.0, 20.0), 1,
                   "line", "LINE", (1,), width=4.0)
    findings = scan_elements([pad, line], min_spacing=6.0)
    assert len(findings) == 1, findings
    assert [f.kind for f in findings] == ["SPACING_VIOLATION"], findings
    hit = findings[0]
    assert hit.kind == "SPACING_VIOLATION"
    assert hit.level == "HARD"
    assert hit.net == "BUS"
    assert hit.x == 5.0
    assert hit.y == 5.0
    expected_detail = {
        "kind_a": "PAD",
        "primitive_id_a": "pad",
        "net_a": "BUS",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 5.0],
        "kind_b": "LINE",
        "primitive_id_b": "line",
        "net_b": "NET",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 17.5],
        "clearance": 3.0,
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
    }
    expected_serialized = {
        "kind": "SPACING_VIOLATION",
        "level": "HARD",
        "net": "BUS",
        "x": 5.0,
        "y": 5.0,
        "detail": expected_detail,
        "message": (
            "异网间距 3.000 mil 小于阈值 6 mil："
            "'BUS' 的 PAD 与 'NET' 的 LINE"
        ),
    }
    assert hit.detail == expected_detail
    assert hit.message == expected_serialized["message"]
    assert hit.to_dict() == expected_serialized, hit.to_dict()
    assert [f.to_dict() for f in findings] == [expected_serialized], findings

    # The same 4 mil line at 9 mil centerline clearance opens a full
    # 7 mil copper gap and therefore is not a finding at the 6 mil gate.
    farther = Segment("NET", (5.0, 19.0), (5.0, 24.0), 1,
                      "line", "LINE", (1,), width=4.0)
    assert scan_elements([pad, farther], min_spacing=6.0) == []


def test_overlapping_gnd_track_is_foreign_short():
    lines = _mutate_gnd_line(_read_lines(),
                             startX=95.0, startY=-185.0,
                             endX=115.0, endY=-185.0)
    findings = check_spacing(_write_tmp(lines))
    assert len(findings) == 2, findings
    short = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert len(short) == 2, short
    assert sorted((f.detail["net_a"], f.detail["net_b"],
                   f.detail["clearance"]) for f in short) == [
                       ("$1N1", "GND", -10.0),
                       ("$1N1", "GND", -2.2),
                   ]
    by_clearance = {f.detail["clearance"]: f for f in short}

    first = by_clearance[-2.2]
    assert (first.kind, first.level, first.net, first.x, first.y) == (
        "FOREIGN_NET_SHORT", "HARD", "$1N1", 87.2, -207.2)
    assert first.message == (
        "异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -2.2 mil）")
    expected_first_detail = {
        "center_a": [87.2, -207.2],
        "center_b": [105.0, -185.0],
        "clearance": -2.2,
        "co_island": True,
        "disposition": "multi_label_island_review",
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 9,
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 9,
        "kind_a": "LINE",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "$1N1",
        "net_b": "GND",
        "pour_clearance": 6.0,
        "pour_outline_unresolved": False,
        "primitive_id_a": "41e89457aba326d9",
        "primitive_id_b": "7a3077466510ddd9",
        "threshold": 6.0,
    }
    expected_first = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "$1N1",
        "x": 87.2,
        "y": -207.2,
        "detail": expected_first_detail,
        "message": (
            "异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -2.2 mil）"
        ),
    }
    assert first.detail == expected_first_detail

    second = by_clearance[-10.0]
    assert (second.kind, second.level, second.net, second.x, second.y) == (
        "FOREIGN_NET_SHORT", "HARD", "$1N1", 143.6, -185.0)
    assert second.message == (
        "异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -10 mil）")
    expected_second_detail = {
        "center_a": [143.6, -185.0],
        "center_b": [105.0, -185.0],
        "clearance": -10.0,
        "co_island": True,
        "disposition": "multi_label_island_review",
        "disposition_changed": False,
        "disposition_predicate": {
            "containment_margin": None,
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 9,
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
        },
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 9,
        "kind_a": "LINE",
        "kind_b": "LINE",
        "layer_a": 1,
        "layer_b": 1,
        "layers_a": [1],
        "layers_b": [1],
        "level": "HARD",
        "level_after": "HARD",
        "level_before": "HARD",
        "multi_label_island": True,
        "net_a": "$1N1",
        "net_b": "GND",
        "pour_clearance": 6.0,
        "pour_outline_unresolved": False,
        "primitive_id_a": "eac46fcae6f8a8f5",
        "primitive_id_b": "7a3077466510ddd9",
        "threshold": 6.0,
    }
    expected_second = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "$1N1",
        "x": 143.6,
        "y": -185.0,
        "detail": expected_second_detail,
        "message": (
            "异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -10 mil）"
        ),
    }
    assert second.detail == expected_second_detail
    assert first.to_dict() == expected_first, first.to_dict()
    assert second.to_dict() == expected_second, second.to_dict()
    assert [f.to_dict() for f in findings] == [
        expected_first, expected_second], findings


def _expected_gnd_short_detail(primitive_id_a, center_a, clearance):
    return {
        "kind_a": "LINE",
        "primitive_id_a": primitive_id_a,
        "net_a": "$1N1",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": center_a,
        "kind_b": "LINE",
        "primitive_id_b": "7a3077466510ddd9",
        "net_b": "GND",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [105.0, -188.0],
        "clearance": clearance,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
        "co_island": True,
        "island_n_labels": 2,
        "island_size": 9,
        "multi_label_island": True,
        "pour_outline_unresolved": False,
        "evidence_tags": ["multi_label_copper_island"],
        "disposition": "multi_label_island_review",
        "disposition_tag": "multi_label_island_review",
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_predicate": {
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 9,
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
    }


def test_near_parallel_wide_tracks_are_short_at_three_mil_centerline():
    # The fixture's productive tracks are 10 mil wide. Two parallel tracks
    # whose centerlines are only 3 mil apart have copper envelopes that
    # overlap by 7 mil; the copper-envelope result must be a short, not a
    # 3 mil spacing violation.
    lines = _mutate_gnd_line(_read_lines(),
                             startX=95.0, startY=-188.0,
                             endX=115.0, endY=-188.0)
    findings = check_spacing(_write_tmp(lines))
    assert len(findings) == 2, findings
    shorts = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert len(shorts) == 2, shorts
    pairs = sorted((f.detail["net_a"], f.detail["net_b"],
                    f.detail["clearance"]) for f in shorts)
    assert pairs == [("$1N1", "GND", -7.0), ("$1N1", "GND", -2.2)], pairs
    near = [f for f in shorts if f.detail["clearance"] == -7.0]
    other = [f for f in shorts if f.detail["clearance"] == -2.2]
    assert len(near) == 1 and len(other) == 1, shorts
    near = near[0]
    assert near.kind == "FOREIGN_NET_SHORT"
    assert near.level == "HARD"
    assert near.net == "$1N1"
    assert (near.x, near.y) == (143.6, -185.0)
    expected_near = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "$1N1",
        "x": 143.6,
        "y": -185.0,
        "detail": _expected_gnd_short_detail(
            "eac46fcae6f8a8f5", [143.6, -185.0], -7.0),
        "message": (
            "异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -7 mil）"
        ),
    }
    near_detail = _expected_gnd_short_detail(
        "eac46fcae6f8a8f5", [143.6, -185.0], -7.0)
    assert near.detail == near_detail
    assert near.message == expected_near["message"]
    other = other[0]
    assert other.kind == "FOREIGN_NET_SHORT"
    assert other.level == "HARD"
    assert other.net == "$1N1"
    assert (other.x, other.y) == (87.2, -207.2)
    expected_other = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "$1N1",
        "x": 87.2,
        "y": -207.2,
        "detail": _expected_gnd_short_detail(
            "41e89457aba326d9", [87.2, -207.2], -2.2),
        "message": (
            "异网元素 LINE '$1N1' 与 LINE 'GND' 接触/重叠（间距 -2.2 mil）"
        ),
    }
    other_detail = _expected_gnd_short_detail(
        "41e89457aba326d9", [87.2, -207.2], -2.2)
    assert other.detail == other_detail
    assert other.message == expected_other["message"]
    assert near.to_dict() == expected_near, near.to_dict()
    assert other.to_dict() == expected_other, other.to_dict()
    assert [f.to_dict() for f in findings] == [
        expected_other, expected_near], findings


def test_near_parallel_track_envelope_is_spacing_violation_not_short():
    # Same two 10 mil tracks, but with the centerline separation chosen so
    # the copper envelopes still have a positive 3 mil gap. A 13 mil
    # centerline distance minus 5 + 5 mil of half-widths leaves exactly 3
    # mil of copper-to-copper clearance.
    lines = _mutate_gnd_line(_read_lines(),
                             startX=110.0, startY=-198.0,
                             endX=130.0, endY=-198.0)
    findings = check_spacing(_write_tmp(lines))
    assert len(findings) == 1, findings
    assert _kinds(findings) == ["SPACING_VIOLATION"], findings
    hits = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert len(hits) == 1, findings
    hit = hits[0]
    assert hit.kind == "SPACING_VIOLATION"
    assert hit.level == "HARD"
    assert hit.net == "$1N1"
    assert (hit.x, hit.y) == (143.6, -185.0)
    expected_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "eac46fcae6f8a8f5",
        "net_a": "$1N1",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [143.6, -185.0],
        "kind_b": "LINE",
        "primitive_id_b": "7a3077466510ddd9",
        "net_b": "GND",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [120.0, -198.0],
        "clearance": 3.0,
        "threshold": 6.0,
        "pour_clearance": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "level_after": "HARD",
        "disposition": "foreign_net_hard",
        "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
        "disposition_tag": "foreign_net_hard",
        "disposition_changed": False,
        "disposition_predicate": {
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
            "containment_margin": None,
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
        },
        "co_island": False,
        "evidence_tags": [],
        "island_n_labels": None,
        "island_size": None,
        "multi_label_island": False,
        "pour_outline_unresolved": False,
    }
    expected_serialized = {
        "kind": "SPACING_VIOLATION",
        "level": "HARD",
        "net": "$1N1",
        "x": 143.6,
        "y": -185.0,
        "detail": expected_detail,
        "message": (
            "异网间距 3.000 mil 小于阈值 6 mil："
            "'$1N1' 的 LINE 与 'GND' 的 LINE"
        ),
    }
    assert hit.detail == expected_detail, hit.detail
    assert hit.message == expected_serialized["message"], hit.message
    assert hit.to_dict() == expected_serialized, hit.to_dict()
    assert [f.to_dict() for f in findings] == [expected_serialized], findings


def test_wide_tracks_beyond_centerline_bbox_still_use_the_copper_envelope():
    # The centerline bounding boxes are 30 mil apart, beyond the 6 mil
    # threshold, but each 30 mil track contributes 15 mil of copper; their
    # envelopes meet exactly. Candidate screening must use the envelope
    # bbox, or the pair would be skipped before distance evaluation.
    top = Segment("NET_A", (0.0, 0.0), (10.0, 0.0),
                  1, "top", "LINE", (1,), width=30.0)
    bottom = Segment("NET_B", (0.0, 30.0), (10.0, 30.0),
                     1, "bottom", "LINE", (1,), width=30.0)
    findings = scan_elements([top, bottom], 6.0, 6.0)
    assert len(findings) == 1, findings
    assert findings[0].kind == "FOREIGN_NET_SHORT", findings
    expected_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "top",
        "net_a": "NET_A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 0.0],
        "kind_b": "LINE",
        "primitive_id_b": "bottom",
        "net_b": "NET_B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 30.0],
        "clearance": 0.0,
        "threshold": 6.0,
        "pour_clearance": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "level_after": "HARD",
        "disposition": "multi_label_island_review",
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "disposition_changed": False,
        "disposition_predicate": {
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
            "containment_margin": None,
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
        },
        "co_island": True,
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 2,
        "multi_label_island": True,
        "pour_outline_unresolved": False,
    }
    expected_serialized = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "NET_A",
        "x": 5.0,
        "y": 0.0,
        "detail": expected_detail,
        "message": (
            "异网元素 LINE 'NET_A' 与 LINE 'NET_B' 接触/重叠（间距 0 mil）"
        ),
    }
    assert findings[0].detail == expected_detail, findings[0].detail
    assert findings[0].message == expected_serialized["message"], findings[0].message
    assert findings[0].to_dict() == expected_serialized, findings[0].to_dict()
    assert [f.to_dict() for f in findings] == [expected_serialized], findings


def test_spacing_bands_split_foreign_clearance_at_four_and_six_mil():
    # 以半宽各 1 mil 的 LINE 组成两个互不干扰的异网组：中心线距 5 mil
    # 给出 3 mil 铜包络净距（<4 mil 档）；中心线距 7 mil 给出 5 mil
    # （4–6 mil 档）。分带是报告层，不改变 6 mil 判定阈值。
    below = Segment("A", (0.0, 0.0), (10.0, 0.0),
                    1, "below", "LINE", (1,), width=2.0)
    below_partner = Segment("B", (0.0, 5.0), (10.0, 5.0),
                            1, "below_partner", "LINE", (1,), width=2.0)
    band = Segment("C", (0.0, 30.0), (10.0, 30.0),
                   1, "band", "LINE", (1,), width=2.0)
    band_partner = Segment("D", (0.0, 37.0), (10.0, 37.0),
                           1, "band_partner", "LINE", (1,), width=2.0)
    findings = scan_elements([below, below_partner, band, band_partner],
                             min_spacing=6.0)
    summary = summarize_spacing_bands(findings)
    assert summary["lt_4_mil"] == 1, summary
    assert summary["4_to_6_mil"] == 1, summary
    assert summary["over_6_mil"] == 0, summary
    assert summary["foreign_short"] == 0, summary
    assert summary["foreign_total"] == 2, summary
    expected_below_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "below",
        "net_a": "A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 0.0],
        "kind_b": "LINE",
        "primitive_id_b": "below_partner",
        "net_b": "B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 5.0],
        "clearance": 3.0,
        "threshold": 6.0,
        "pour_clearance": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "level_after": "HARD",
        "disposition": "foreign_net_hard",
        "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
        "disposition_tag": "foreign_net_hard",
        "disposition_changed": False,
        "disposition_predicate": {
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
            "containment_margin": None,
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
        },
        "co_island": False,
        "evidence_tags": [],
        "island_n_labels": None,
        "island_size": None,
        "multi_label_island": False,
        "pour_outline_unresolved": False,
    }
    expected_below = {
        "kind": "SPACING_VIOLATION",
        "level": "HARD",
        "net": "A",
        "x": 5.0,
        "y": 0.0,
        "detail": expected_below_detail,
        "message": (
            "异网间距 3.000 mil 小于阈值 6 mil：'A' 的 LINE 与 'B' 的 LINE"
        ),
    }
    expected_band_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "band",
        "net_a": "C",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 30.0],
        "kind_b": "LINE",
        "primitive_id_b": "band_partner",
        "net_b": "D",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 37.0],
        "clearance": 5.0,
        "threshold": 6.0,
        "pour_clearance": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "level_after": "HARD",
        "disposition": "foreign_net_hard",
        "disposition_rule": "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING",
        "disposition_tag": "foreign_net_hard",
        "disposition_changed": False,
        "disposition_predicate": {
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
            "containment_margin": None,
            "island_connected": False,
            "island_distinct_labels": None,
            "island_size": None,
        },
        "co_island": False,
        "evidence_tags": [],
        "island_n_labels": None,
        "island_size": None,
        "multi_label_island": False,
        "pour_outline_unresolved": False,
    }
    expected_band = {
        "kind": "SPACING_VIOLATION",
        "level": "HARD",
        "net": "C",
        "x": 5.0,
        "y": 30.0,
        "detail": expected_band_detail,
        "message": (
            "异网间距 5.000 mil 小于阈值 6 mil：'C' 的 LINE 与 'D' 的 LINE"
        ),
    }
    expected_summary = {
        "lt_4_mil": 1,
        "4_to_6_mil": 1,
        "over_6_mil": 0,
        "foreign_short": 0,
        "foreign_total": 2,
    }
    assert summary == expected_summary, summary
    assert findings[0].to_dict() == expected_below, findings[0].to_dict()
    assert findings[1].to_dict() == expected_band, findings[1].to_dict()
    assert [f.to_dict() for f in findings] == [
        expected_below, expected_band], findings


def test_spacing_bands_do_not_absorb_other_dispositions():
    # 两个异网圆焊盘接触、又同属一个双标签铜岛：它仍是 multi-label
    # evidence，不应被混进 foreign clearance 分带。
    left = Circle("NET_A", (0.0, 0.0), 3.0, 1, "left", "PAD", (1,))
    right = Circle("NET_B", (6.0, 0.0), 3.0, 1, "right", "PAD", (1,))
    findings = scan_elements([left, right], 6.0, 6.0)
    summary = summarize_spacing_bands(findings)
    assert summary["foreign_total"] == 0, summary
    assert summary["lt_4_mil"] == 0, summary
    assert summary["4_to_6_mil"] == 0, summary
    assert summary["foreign_short"] == 0, summary
    assert summary["over_6_mil"] == 0, summary
    expected_detail = {
        "kind_a": "PAD",
        "primitive_id_a": "left",
        "net_a": "NET_A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [0.0, 0.0],
        "kind_b": "PAD",
        "primitive_id_b": "right",
        "net_b": "NET_B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [6.0, 0.0],
        "clearance": 0.0,
        "threshold": 6.0,
        "pour_clearance": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "level_after": "HARD",
        "disposition": "multi_label_island_review",
        "disposition_rule": "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET",
        "disposition_tag": "multi_label_island_review",
        "disposition_changed": False,
        "disposition_predicate": {
            "contains_pour": False,
            "foreign_fully_inside_pour": False,
            "foreign_kind": "",
            "pour_id": None,
            "pour_keepout": 6.0,
            "spacing_threshold": 6.0,
            "containment_margin": None,
            "island_connected": True,
            "island_distinct_labels": 2,
            "island_size": 2,
        },
        "co_island": True,
        "evidence_tags": ["multi_label_copper_island"],
        "island_n_labels": 2,
        "island_size": 2,
        "multi_label_island": True,
        "pour_outline_unresolved": False,
    }
    expected_serialized = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "NET_A",
        "x": 0.0,
        "y": 0.0,
        "detail": expected_detail,
        "message": (
            "异网元素 PAD 'NET_A' 与 PAD 'NET_B' 接触/重叠（间距 0 mil）"
        ),
    }
    expected_summary = {
        "lt_4_mil": 0,
        "4_to_6_mil": 0,
        "over_6_mil": 0,
        "foreign_short": 0,
        "foreign_total": 0,
    }
    assert summary == expected_summary, summary
    assert len(findings) == 1, findings
    assert findings[0].detail == expected_detail, findings[0].detail
    assert findings[0].message == expected_serialized["message"], findings[0].message
    assert findings[0].to_dict() == expected_serialized, findings[0].to_dict()
    assert [f.to_dict() for f in findings] == [expected_serialized], findings


def _expected_cli_spacing_detail(pour_clearance):
    return {
        "kind_a": "VIA",
        "primitive_id_a": "521e6f62e8a0c5d3",
        "net_a": "$1N1",
        "layer_a": None,
        "layers_a": [1, 2, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26,
                     27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40,
                     41, 42, 43, 44, 45, 46],
        "center_a": [200.0, -185.0],
        "kind_b": "PAD",
        "primitive_id_b": "e15",
        "net_b": "GND",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [177.148, -229.451],
        "clearance": 9.569,
        "threshold": 10.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": pour_clearance,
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
            "pour_keepout": pour_clearance,
            "spacing_threshold": 10.0,
        },
        "disposition_changed": False,
        "level_after": "HARD",
    }


def _expected_cli_check3_output(pour_clearance):
    findings = [{
        "kind": "SPACING_VIOLATION",
        "message": (
            "异网间距 9.569 mil 小于阈值 10 mil："
            "'$1N1' 的 VIA 与 'GND' 的 PAD"
        ),
        "net": "$1N1",
        "x": 200.0,
        "y": -185.0,
        "detail": _expected_cli_spacing_detail(pour_clearance),
        "level": "HARD",
    }]
    return {
        "file": str(FIXTURE),
        "min_spacing": 10.0,
        "pour_clearance": pour_clearance,
        "elements": 12,
        "element_counts": {"LINE": 7, "VIA": 1, "PAD": 4},
        "raw_hard": 1,
        "dispositioned_hard": 1,
        "hard_downgrades": 0,
        "disposition_counts": {"foreign_net_hard": 1},
        "spacing_bands": {
            "foreign_total": 1,
            "foreign_short": 0,
            "lt_4_mil": 0,
            "4_to_6_mil": 0,
            "over_6_mil": 1,
        },
        "findings": findings,
    }


def test_cli_check3_returns_findings_and_summary():
    from geotruth import cli
    out = cli.check3(str(FIXTURE), min_spacing=10.0)
    assert out["min_spacing"] == 10.0
    assert out["elements"] == 12
    assert out["element_counts"] == {"LINE": 7, "VIA": 1, "PAD": 4}
    assert [f["kind"] for f in out["findings"]] == ["SPACING_VIOLATION"]
    bands = out["spacing_bands"]
    assert bands["foreign_total"] == 1, bands
    assert bands["foreign_short"] == 0, bands
    assert bands["lt_4_mil"] == 0, bands
    # The sole 9.569 mil clearance is above the 6 mil band boundary.
    assert bands["4_to_6_mil"] == 0, bands
    assert bands["over_6_mil"] == 1, bands
    expected_output = _expected_cli_check3_output(6.0)
    expected_summary = {
        "foreign_total": 1,
        "foreign_short": 0,
        "lt_4_mil": 0,
        "4_to_6_mil": 0,
        "over_6_mil": 1,
    }
    assert bands == expected_summary, bands
    assert out["findings"] == expected_output["findings"], out["findings"]
    assert out == expected_output, out


def test_cli_rejects_missing_spacing_value():
    from geotruth import cli
    usage = (
        "usage: geotruth check3 <file.epcb2> [--min-spacing N] "
        "[--pour-clearance N]\n"
    )
    assert cli.main(["check3"]) == 2
    assert _capture_cli(["check3"]) == (2, "", usage)
    assert cli.main(["check3", str(FIXTURE), "--min-spacing", "abc"]) == 2
    assert _capture_cli([
        "check3", str(FIXTURE), "--min-spacing", "abc"]) == (2, "", usage)


def test_cli_check3_accepts_pour_clearance_option():
    from geotruth import cli
    out = cli.check3(str(FIXTURE), min_spacing=10.0, pour_clearance=8.0)
    assert out["pour_clearance"] == 8.0
    assert out["min_spacing"] == 10.0
    # Both options may be supplied together; neither is silently ignored.
    assert cli.main(["check3", str(FIXTURE), "--min-spacing", "10",
                     "--pour-clearance", "8"]) == 0
    assert cli.main(["check3", str(FIXTURE), "--pour-clearance=-1"]) == 2
    expected_output = _expected_cli_check3_output(8.0)
    expected_summary = {
        "foreign_total": 1,
        "foreign_short": 0,
        "lt_4_mil": 0,
        "4_to_6_mil": 0,
        "over_6_mil": 1,
    }
    assert out["spacing_bands"] == expected_summary, out["spacing_bands"]
    assert out["findings"] == expected_output["findings"], out["findings"]
    assert out == expected_output, out
    expected_stdout = json.dumps(
        expected_output, ensure_ascii=False, indent=2) + "\n"
    usage = (
        "usage: geotruth check3 <file.epcb2> [--min-spacing N] "
        "[--pour-clearance N]\n"
    )
    assert _capture_cli([
        "check3", str(FIXTURE), "--min-spacing", "10",
        "--pour-clearance", "8"]) == (0, expected_stdout, "")
    assert _capture_cli([
        "check3", str(FIXTURE), "--pour-clearance=-1"]) == (2, "", usage)


def test_foreign_net_short_detail_exact_kind_and_fields():
    """专用回归：异网 LINE 铜包络重叠，FOREIGN_NET_SHORT 的 kind/severity/detail/message 精确。"""
    a_line = Segment(net="A", a=(0.0, 0.0), b=(10.0, 0.0),
                     layer=1, primitive_id="a", width=4.0)
    b_line = Segment(net="B", a=(0.0, 3.0), b=(10.0, 3.0),
                     layer=1, primitive_id="b", width=4.0)
    findings = scan_elements([a_line, b_line], min_spacing=6.0,
                             attach_dispositions=False)
    hits = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]
    assert len(hits) == 1, findings
    hit = hits[0]
    assert hit.kind == "FOREIGN_NET_SHORT"
    assert hit.severity == "HARD"
    assert hit.level == "HARD"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # severity 是 level 的只读别名
    assert serialized["kind"] == "FOREIGN_NET_SHORT"
    assert serialized["level"] == "HARD"
    assert normalize_level(serialized) == "HARD"
    assert serialized["net"] == "A"
    assert serialized["x"] == 5.0
    assert serialized["y"] == 0.0
    expected_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "a",
        "net_a": "A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 0.0],
        "kind_b": "LINE",
        "primitive_id_b": "b",
        "net_b": "B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 3.0],
        "clearance": -1.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
    }
    expected_serialized = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "HARD",
        "net": "A",
        "x": 5.0,
        "y": 0.0,
        "detail": expected_detail,
        "message": (
            "异网元素 LINE 'A' 与 LINE 'B' 接触/重叠（间距 -1 mil）"
        ),
    }
    assert serialized["detail"] == expected_detail
    assert serialized["message"] == expected_serialized["message"]
    assert serialized == expected_serialized, serialized
    assert [f.to_dict() for f in findings] == [expected_serialized], findings


def test_spacing_violation_detail_exact_kind_and_fields():
    """专用回归：异网平行 LINE 铜包络净间距 5 mil < 6 mil，SPACING_VIOLATION 的 kind/severity/detail/message 精确。"""
    a_line = Segment(net="A", a=(0.0, 0.0), b=(10.0, 0.0),
                     layer=1, primitive_id="a", width=2.0)
    b_line = Segment(net="B", a=(0.0, 7.0), b=(10.0, 7.0),
                     layer=1, primitive_id="b", width=2.0)
    findings = scan_elements([a_line, b_line], min_spacing=6.0,
                             attach_dispositions=False)
    hits = [f for f in findings if f.kind == "SPACING_VIOLATION"]
    assert len(hits) == 1, findings
    hit = hits[0]
    assert hit.kind == "SPACING_VIOLATION"
    assert hit.severity == "HARD"
    assert hit.level == "HARD"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # severity 是 level 的只读别名
    assert serialized["kind"] == "SPACING_VIOLATION"
    assert serialized["level"] == "HARD"
    assert normalize_level(serialized) == "HARD"
    assert serialized["net"] == "A"
    assert serialized["x"] == 5.0
    assert serialized["y"] == 0.0
    expected_detail = {
        "kind_a": "LINE",
        "primitive_id_a": "a",
        "net_a": "A",
        "layer_a": 1,
        "layers_a": [1],
        "center_a": [5.0, 0.0],
        "kind_b": "LINE",
        "primitive_id_b": "b",
        "net_b": "B",
        "layer_b": 1,
        "layers_b": [1],
        "center_b": [5.0, 7.0],
        "clearance": 5.0,
        "threshold": 6.0,
        "level": "HARD",
        "level_before": "HARD",
        "pour_clearance": 6.0,
    }
    expected_serialized = {
        "kind": "SPACING_VIOLATION",
        "level": "HARD",
        "net": "A",
        "x": 5.0,
        "y": 0.0,
        "detail": expected_detail,
        "message": (
            "异网间距 5.000 mil 小于阈值 6 mil："
            "'A' 的 LINE 与 'B' 的 LINE"
        ),
    }
    assert serialized["detail"] == expected_detail
    assert serialized["message"] == expected_serialized["message"]
    assert serialized == expected_serialized, serialized
    assert [f.to_dict() for f in findings] == [expected_serialized], findings


_DELETE = object()


def _mutate_components(lines, **changes):
    """改写全部 PCB COMPONENT 记录的变换字段（值为 _DELETE 时删键）。"""
    hits = 0
    out = []
    for line in lines:
        head, body = _split(line)
        if head.get("type") == "COMPONENT":
            body = dict(body)
            for key, value in changes.items():
                if value is _DELETE:
                    body.pop(key, None)
                else:
                    body[key] = value
            line = _join(head, body)
            hits += 1
        out.append(line)
    assert hits == 2, f"fixture 中 COMPONENT 数应为 2，实际 {hits}"
    return out


def _geometry_signature(path, stats=None):
    return [repr(e) for e in load_elements(path, stats)]


def _fresh_stats():
    return {"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0}


def test_malformed_transform_inputs_counted_not_guessed():
    # Round NW：与 NT/NU/NV 同口径。字符串角 "90" 与字符串镜像
    # "false" 此前被 _float/bool 静默接受（90° / 误翻转），现计数
    # 披露并回退既有默认（角 0、非镜像），几何与基线逐元素一致。
    baseline = _geometry_signature(FIXTURE)
    lines = _mutate_components(_read_lines(), angle="90", isMirror="false")
    stats = _fresh_stats()
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats == {"malformed_rotation_inputs": 2,
                     "malformed_mirror_inputs": 2}, stats
    # 对照：合法 90° / 合法镜像确实改变几何，证明变换被实际取用。
    rotated = _mutate_components(_read_lines(), angle=90)
    assert _geometry_signature(_write_tmp(rotated)) != baseline
    mirrored = _mutate_components(_read_lines(), isMirror=True)
    assert _geometry_signature(_write_tmp(mirrored)) != baseline


def test_transform_fallback_chain_counts_only_used_value():
    baseline = _geometry_signature(FIXTURE)
    # angle 在场时 rotation 不读：畸形 rotation 不计数。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), angle=0, rotation="90")
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats["malformed_rotation_inputs"] == 0, stats
    # angle 缺失时实际取用 rotation：畸形计数、回退 0。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), angle=_DELETE, rotation="90")
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats["malformed_rotation_inputs"] == 2, stats
    # angle=None 视为未设不计数，且回退链在此停住（rotation 不读）。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), angle=None, rotation=90)
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats["malformed_rotation_inputs"] == 0, stats
    # isMirror 在场时 mirror 不读；缺失时实际取用的 mirror=1 畸形计数。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), isMirror=False, mirror="true")
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats["malformed_mirror_inputs"] == 0, stats
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), isMirror=_DELETE, mirror=1)
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats["malformed_mirror_inputs"] == 2, stats


def test_bool_and_nonfinite_angle_are_malformed():
    baseline = _geometry_signature(FIXTURE)
    for bad in (True, float("nan"), float("inf")):
        stats = _fresh_stats()
        lines = _mutate_components(_read_lines(), angle=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == baseline
        assert stats["malformed_rotation_inputs"] == 2, (bad, stats)


def test_cli_check3_dynamic_malformed_keys_nonzero_only():
    from geotruth import cli
    clean = cli.check3(str(FIXTURE))
    assert "malformed_rotation_inputs" not in clean, clean
    assert "malformed_mirror_inputs" not in clean, clean
    lines = _mutate_components(_read_lines(), angle="90", isMirror="false")
    out = cli.check3(str(_write_tmp(lines)))
    # cli 对同一文件加载两次，计数只应一份（不双计）。
    assert out["malformed_rotation_inputs"] == 2, out
    assert out["malformed_mirror_inputs"] == 2, out
    # check_spacing 的 stats out-param 与旧签名兼容。
    stats = _fresh_stats()
    check_spacing(_write_tmp(lines), stats=stats)
    assert stats == {"malformed_rotation_inputs": 2,
                     "malformed_mirror_inputs": 2}, stats


def test_malformed_pad_angle_counted_not_guessed():
    # Round OE（NW caveat）：PAD padAngle 此前走 _float 静默回退，
    # "90" 被当 90°、True 被当 1°、垃圾值静默变 0°，均无披露。
    # 现与变换角同口径严格判定，计数键独立；合法值几何不变。
    def mutate_pads(value):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD":
                body = dict(body)
                body["padAngle"] = value
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture 中 PAD 数应为 4，实际 {hits}"
        return out

    baseline = _geometry_signature(FIXTURE)
    for bad in ("90", True, "junk", float("nan")):
        stats = _fresh_stats()
        lines = mutate_pads(bad)
        assert _geometry_signature(_write_tmp(lines), stats) == baseline
        assert stats["malformed_pad_angle_inputs"] == 4, (bad, stats)
        assert stats["malformed_rotation_inputs"] == 0, (bad, stats)
    # None 视为未设：不计数、不新增键，几何同基线。
    stats = _fresh_stats()
    assert _geometry_signature(_write_tmp(mutate_pads(None)),
                               stats) == baseline
    assert "malformed_pad_angle_inputs" not in stats, stats
    # 对照：合法 90° 确实改变几何，证明 padAngle 被实际取用。
    assert _geometry_signature(_write_tmp(mutate_pads(90))) != baseline
    # cli 动态键非零才出现且不双计；干净输入无此键。
    from geotruth import cli
    assert "malformed_pad_angle_inputs" not in cli.check3(str(FIXTURE))
    out = cli.check3(str(_write_tmp(mutate_pads("90"))))
    assert out["malformed_pad_angle_inputs"] == 4, out


def test_malformed_position_counted_not_guessed():
    # Round OF（NT/NW caveat 最后一项）：COMPONENT x/y 此前走 _float
    # 静默回退，"1000" 被当 1000、True 被当 1、垃圾值静默变 0，均无
    # 披露。现严格判定，计数键独立、按坐标逐个计；合法值几何不变。
    # Round RS 语义变更：已计数畸形坐标整器件跳过（不再回退 0.0
    # 搬原点），PAD_NET 不可解析、PAD 不进几何；计数不变。
    # None 未设仍回退合法零位几何（下方）。
    baseline = _geometry_signature(FIXTURE)
    zero = _geometry_signature(
        _write_tmp(_mutate_components(_read_lines(), x=0, y=0)))
    assert zero != baseline
    no_pad = [s for s in baseline if "kind='PAD'" not in s]
    assert len(no_pad) == len(baseline) - 4
    for bad in ("1000", True, "junk", float("nan")):
        stats = _fresh_stats()
        lines = _mutate_components(_read_lines(), x=bad, y=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == no_pad
        # 2 个 COMPONENT × x/y 两坐标 = 4。
        assert stats["malformed_position_inputs"] == 4, (bad, stats)
        assert stats["malformed_rotation_inputs"] == 0, (bad, stats)
    # 只畸形一个坐标时按坐标计：x 畸形、y 合法原值 → 2。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), x="junk")
    _geometry_signature(_write_tmp(lines), stats)
    assert stats["malformed_position_inputs"] == 2, stats
    # None 视为未设：不计数、不新增键，几何同合法零位。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), x=None, y=None)
    assert _geometry_signature(_write_tmp(lines), stats) == zero
    assert "malformed_position_inputs" not in stats, stats
    # 对照：合法数值位置确实改变几何且不计数，证明 x/y 被实际取用。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), x=1000, y=-1000)
    moved = _geometry_signature(_write_tmp(lines), stats)
    assert moved != baseline and moved != zero
    assert "malformed_position_inputs" not in stats, stats
    # cli 动态键非零才出现且不双计；干净输入无此键。
    from geotruth import cli
    assert "malformed_position_inputs" not in cli.check3(str(FIXTURE))
    lines = _mutate_components(_read_lines(), x="1000", y="-1000")
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_position_inputs"] == 4, out


def test_malformed_pad_center_counted_not_guessed():
    # Round OH（queue H seed step 1）：PAD centerX/centerY 此前走
    # _float 静默回退，"1000" 被当 1000、True 被当 1、垃圾值静默变
    # 0，均无披露。现与变换角同口径严格判定，计数键独立、按坐标
    # 逐个计；合法值几何不变。Round RT 起已计数畸形整 pad
    # 跳过（此前回退合法零中心几何）；None 未设仍同零中心。
    def mutate_pads(**changes):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD":
                body = dict(body)
                body.update(changes)
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture 中 PAD 数应为 4，实际 {hits}"
        return out

    baseline = _geometry_signature(FIXTURE)
    zero = _geometry_signature(
        _write_tmp(mutate_pads(centerX=0, centerY=0)))
    assert zero != baseline
    no_pad = [x for x in baseline if "kind='PAD'" not in x]
    for bad in ("1000", True, "junk", float("nan")):
        stats = _fresh_stats()
        lines = mutate_pads(centerX=bad, centerY=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == no_pad
        # 4 个 PAD × centerX/centerY 两坐标 = 8。
        assert stats["malformed_pad_center_inputs"] == 8, (bad, stats)
        assert stats["malformed_rotation_inputs"] == 0, (bad, stats)
    # 只畸形一个坐标时按坐标计：centerX 畸形、centerY 合法原值 → 4。
    stats = _fresh_stats()
    lines = mutate_pads(centerX="junk")
    assert _geometry_signature(_write_tmp(lines), stats) == no_pad
    assert stats["malformed_pad_center_inputs"] == 4, stats
    # None 视为未设：不计数、不新增键，几何同合法零中心。
    stats = _fresh_stats()
    lines = mutate_pads(centerX=None, centerY=None)
    assert _geometry_signature(_write_tmp(lines), stats) == zero
    assert "malformed_pad_center_inputs" not in stats, stats
    # 对照：合法数值中心确实改变几何且不计数，证明字段被实际取用。
    stats = _fresh_stats()
    lines = mutate_pads(centerX=1000, centerY=-1000)
    moved = _geometry_signature(_write_tmp(lines), stats)
    assert moved != baseline and moved != zero
    assert "malformed_pad_center_inputs" not in stats, stats
    # cli 动态键非零才出现且不双计；干净输入无此键。
    from geotruth import cli
    assert "malformed_pad_center_inputs" not in cli.check3(str(FIXTURE))
    lines = mutate_pads(centerX="1000", centerY="-1000")
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_pad_center_inputs"] == 8, out


def test_malformed_pad_size_and_hole_counted_not_guessed():
    # Round OI（queue H seed step 2）：PAD defaultPad width/height 与
    # hole width/height 此前走 _float 静默回退，"1000" 被当 1000、
    # True 被当 1、垃圾值静默变 0（外形变 0 时焊盘消失），均无披露。
    # 现与变换角同口径严格判定；外形与钻孔计数键分开、按字段逐个
    # 计；合法值几何不变。回退几何参照为合法 0。
    def mutate_pads(size=..., hole=...):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD":
                body = dict(body)
                if size is not ...:
                    default_pad = dict(body.get("defaultPad") or {})
                    default_pad["width"] = size
                    default_pad["height"] = size
                    body["defaultPad"] = default_pad
                if hole is not ...:
                    body["hole"] = {"holeType": "ROUND",
                                    "width": hole, "height": hole}
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture 中 PAD 数应为 4，实际 {hits}"
        return out

    baseline = _geometry_signature(FIXTURE)
    size_zero = _geometry_signature(_write_tmp(mutate_pads(size=0)))
    hole_zero = _geometry_signature(_write_tmp(mutate_pads(hole=0)))
    assert size_zero != baseline and len(size_zero) == 8
    assert hole_zero == baseline
    for bad in ("1000", True, "junk", float("nan")):
        stats = _fresh_stats()
        lines = mutate_pads(size=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == size_zero
        # 4 个 PAD × width/height 两字段 = 8；钻孔键不新增。
        assert stats["malformed_pad_size_inputs"] == 8, (bad, stats)
        assert "malformed_pad_hole_inputs" not in stats, (bad, stats)
        stats = _fresh_stats()
        lines = mutate_pads(hole=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == hole_zero
        assert stats["malformed_pad_hole_inputs"] == 8, (bad, stats)
        assert "malformed_pad_size_inputs" not in stats, (bad, stats)
    # None 视为未设：不计数、不新增键，几何同合法零值。
    stats = _fresh_stats()
    lines = mutate_pads(size=None, hole=None)
    assert _geometry_signature(_write_tmp(lines), stats) == size_zero
    assert "malformed_pad_size_inputs" not in stats, stats
    assert "malformed_pad_hole_inputs" not in stats, stats
    # hole width 未设时 height 不读：畸形 height 不计数、几何不变。
    stats = _fresh_stats()
    lines = []
    for line in _read_lines():
        head, body = _split(line)
        if head.get("type") == "PAD":
            body = dict(body, hole={"width": None, "height": "junk"})
            line = _join(head, body)
        lines.append(line)
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert "malformed_pad_hole_inputs" not in stats, stats
    # 对照：合法数值确实改变几何且不计数，证明字段被实际取用。
    stats = _fresh_stats()
    lines = mutate_pads(size=1000)
    assert _geometry_signature(_write_tmp(lines), stats) != baseline
    assert "malformed_pad_size_inputs" not in stats, stats
    stats = _fresh_stats()
    lines = mutate_pads(hole=1000)
    holed = _geometry_signature(_write_tmp(lines), stats)
    assert holed != baseline and len(holed) == 8
    assert "malformed_pad_hole_inputs" not in stats, stats
    # cli 动态键非零才出现且不双计；干净输入无此二键。
    from geotruth import cli
    clean = cli.check3(str(FIXTURE))
    assert "malformed_pad_size_inputs" not in clean
    assert "malformed_pad_hole_inputs" not in clean
    lines = mutate_pads(size="1000", hole="1000")
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_pad_size_inputs"] == 8, out
    assert out["malformed_pad_hole_inputs"] == 8, out


def test_malformed_via_center_and_diameter_counted_not_guessed():
    # Round OJ（queue H seed step 3）：VIA centerX/centerY 与
    # viaDiameter 此前走 _float 静默回退，"1000" 被当 1000、True
    # 被当 1、垃圾值静默变 0（直径变 0 时 VIA 被跳过），均无披露。
    # 现与变换角同口径严格判定；中心与直径计数键分开、按字段逐个
    # 计；合法值几何不变。fixture 中 3 条 VIA 记录仅 1 条带
    # netName 进几何，无 netName 的记录不计数。
    def mutate_vias(center=..., diameter=...):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "VIA":
                body = dict(body)
                if center is not ...:
                    body["centerX"] = center
                    body["centerY"] = center
                if diameter is not ...:
                    body["viaDiameter"] = diameter
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 3, f"fixture 中 VIA 记录应为 3，实际 {hits}"
        return out

    baseline = _geometry_signature(FIXTURE)
    center_zero = _geometry_signature(_write_tmp(mutate_vias(center=0)))
    diameter_zero = _geometry_signature(_write_tmp(mutate_vias(diameter=0)))
    assert center_zero != baseline and len(center_zero) == 12
    assert diameter_zero != baseline and len(diameter_zero) == 11
    for bad in ("1000", True, "junk", float("nan")):
        stats = _fresh_stats()
        lines = mutate_vias(center=bad)
        # Round RU：中心畸形整 via 跳过（同直径畸形几何），
        # 非回退零中心保留。
        assert _geometry_signature(_write_tmp(lines), stats) == diameter_zero
        # 仅 1 条带 netName 的 VIA × centerX/centerY 两字段 = 2。
        assert stats["malformed_via_center_inputs"] == 2, (bad, stats)
        assert "malformed_via_diameter_inputs" not in stats, (bad, stats)
        stats = _fresh_stats()
        lines = mutate_vias(diameter=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == diameter_zero
        assert stats["malformed_via_diameter_inputs"] == 1, (bad, stats)
        # 直径畸形回退 0 后 VIA 被跳过，中心不读、不计数。
        assert "malformed_via_center_inputs" not in stats, (bad, stats)
    # None 视为未设：不计数、不新增键，几何同合法零值。
    stats = _fresh_stats()
    lines = mutate_vias(center=None, diameter=None)
    assert _geometry_signature(_write_tmp(lines), stats) == diameter_zero
    assert "malformed_via_center_inputs" not in stats, stats
    assert "malformed_via_diameter_inputs" not in stats, stats
    # 对照：合法数值确实改变几何且不计数，证明字段被实际取用。
    stats = _fresh_stats()
    lines = mutate_vias(center=1000)
    assert _geometry_signature(_write_tmp(lines), stats) != baseline
    assert "malformed_via_center_inputs" not in stats, stats
    stats = _fresh_stats()
    lines = mutate_vias(diameter=1000)
    assert _geometry_signature(_write_tmp(lines), stats) != baseline
    assert "malformed_via_diameter_inputs" not in stats, stats
    # cli 动态键非零才出现且不双计；干净输入无此二键。
    from geotruth import cli
    clean = cli.check3(str(FIXTURE))
    assert "malformed_via_center_inputs" not in clean
    assert "malformed_via_diameter_inputs" not in clean
    lines = mutate_vias(center="1000")
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_via_center_inputs"] == 2, out
    lines = mutate_vias(diameter="1000")
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_via_diameter_inputs"] == 1, out


def test_malformed_line_endpoint_and_width_counted_not_guessed():
    # Round OK（queue H seed step 4）：LINE startX/startY/endX/endY
    # 与 width 此前走 _float 静默回退，"1000" 被当 1000、True 被当
    # 1、垃圾值静默变 0，均无披露。现与 VIA 同口径严格判定；端点
    # 与线宽计数键分开、按字段逐个计；合法值几何不变。fixture 中
    # 18 条 LINE 记录仅 7 条带 netName 进几何，无 netName 的记录
    # 不计数。端点在退化检查前读：全畸形回退 (0,0)==(0,0) 致
    # LINE 被丢弃，端点仍计数、width 不读不计数。
    def mutate_lines(endpoints=..., width=...):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "LINE":
                body = dict(body)
                if endpoints is not ...:
                    for key, value in zip(
                            ("startX", "startY", "endX", "endY"), endpoints):
                        body[key] = value
                if width is not ...:
                    body["width"] = width
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 18, f"fixture 中 LINE 记录应为 18，实际 {hits}"
        return out

    baseline = _geometry_signature(FIXTURE)
    endpoint_zero = _geometry_signature(
        _write_tmp(mutate_lines(endpoints=(0, 0, 0, 0))))
    width_zero = _geometry_signature(_write_tmp(mutate_lines(width=0)))
    # Round TI：零长 LINE width>0 按铜点入模，元素数不再减少。
    assert endpoint_zero != baseline and len(endpoint_zero) == 12
    assert width_zero != baseline and len(width_zero) == 12
    for bad in ("1000", True, "junk", float("nan")):
        stats = _fresh_stats()
        lines = mutate_lines(endpoints=(bad, bad, bad, bad))
        assert _geometry_signature(_write_tmp(lines), stats) == endpoint_zero
        # 仅 7 条带 netName 的 LINE × 四端点字段 = 28。
        assert stats["malformed_line_endpoint_inputs"] == 28, (bad, stats)
        # Round TI：退化 LINE 现读 width 判铜点；原 width 合法不计数。
        assert "malformed_line_width_inputs" not in stats, (bad, stats)
        stats = _fresh_stats()
        lines = mutate_lines(width=bad)
        assert _geometry_signature(_write_tmp(lines), stats) == width_zero
        assert stats["malformed_line_width_inputs"] == 7, (bad, stats)
        assert "malformed_line_endpoint_inputs" not in stats, (bad, stats)
    # None 视为未设：不计数、不新增键；零长且 width 未设无铜点，
    # 几何比 endpoint_zero 少 7 个铜点（Round TI）。
    stats = _fresh_stats()
    lines = mutate_lines(endpoints=(None, None, None, None), width=None)
    assert len(_geometry_signature(_write_tmp(lines), stats)) == 5
    assert "malformed_line_endpoint_inputs" not in stats, stats
    assert "malformed_line_width_inputs" not in stats, stats
    # 对照：合法数值确实改变几何且不计数，证明字段被实际取用。
    stats = _fresh_stats()
    lines = mutate_lines(endpoints=(1000, 1000, 2000, 2000))
    assert _geometry_signature(_write_tmp(lines), stats) != baseline
    assert "malformed_line_endpoint_inputs" not in stats, stats
    stats = _fresh_stats()
    lines = mutate_lines(width=1000)
    assert _geometry_signature(_write_tmp(lines), stats) != baseline
    assert "malformed_line_width_inputs" not in stats, stats
    # cli 动态键非零才出现且不双计；干净输入无此二键。
    from geotruth import cli
    clean = cli.check3(str(FIXTURE))
    assert "malformed_line_endpoint_inputs" not in clean
    assert "malformed_line_width_inputs" not in clean
    lines = mutate_lines(endpoints=("1000", "1000", "1000", "1000"))
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_line_endpoint_inputs"] == 28, out
    lines = mutate_lines(width="1000")
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_line_width_inputs"] == 7, out


def test_malformed_path_tokens_counted_not_guessed():
    # Round OL（queue H seed step 5）：_parse_polyline 的 path/ARC 数值
    # token 此前走 _float（R 快捷键走 float）静默回退："1000" 被当
    # 1000、True 被当 1、垃圾值/NaN 变 0（R 的 NaN 甚至进几何），均无
    # 披露。现只认有限非 bool JSON 数字，畸形值逐 token 计数并回退
    # 既有默认 0.0，None 视为未设不计数。只统计通过网名/铜层过滤、
    # 进入几何解析的记录；cli 非零才输出，且双加载只计一次。
    def poly_lines(records):
        lines = [
            _join({"type": "DOCHEAD", "ticket": 1},
                  {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "ticket": 2, "id": '["LAYER",15]'},
                  {"layerType": "TOP"}),
        ]
        for i, (net, layer, path) in enumerate(records):
            lines.append(_join(
                {"type": "POUR", "ticket": 10 + i, "id": f"p{i + 1}"},
                {"netName": net, "layerId": layer, "path": path}))
        return lines

    token_path = [0, 0, "L", 10, 0, "ARC", 90, 20, 10, "L", 20, 20]
    r_path = ["R", 0, 0, 10, 10, 0, 0]
    imp_path = [0, 0, 10, 0, 10, 10]
    bads = ("1000", True, "junk", float("nan"))

    # 合法基线几何非空且不计数。
    stats = _fresh_stats()
    legal = _geometry_signature(
        _write_tmp(poly_lines([("A", 15, [list(token_path)])])), stats)
    assert len(legal) == 1 and legal[0].startswith("Polygon"), legal
    assert "malformed_path_token_inputs" not in stats, stats

    # 逐数值位置（初始点、L 坐标、ARC 角/端点）四类畸形值：几何与
    # 同位置合法 0 相同，计数恰 1（ARC 采样不重复计数）。
    for pos in (0, 1, 3, 4, 6, 7, 8, 10, 11):
        zero = [list(token_path)]
        zero[0][pos] = 0
        zero_sig = _geometry_signature(
            _write_tmp(poly_lines([("A", 15, zero)])))
        for bad in bads:
            mut = [list(token_path)]
            mut[0][pos] = bad
            stats = _fresh_stats()
            sig = _geometry_signature(
                _write_tmp(poly_lines([("A", 15, mut)])), stats)
            assert sig == zero_sig, (pos, bad)
            expected = {"malformed_rotation_inputs": 0,
                        "malformed_mirror_inputs": 0,
                        "malformed_path_token_inputs": 1}
            if isinstance(bad, float):
                expected["malformed_record_nonfinite_constants"] = 1
            assert stats == expected, (pos, bad, stats)
    # 全 token 畸形：9 个 token 各计一次，几何退化为空也不漏计。
    all_bad = [list(token_path)]
    for pos in (0, 1, 3, 4, 6, 7, 8, 10, 11):
        all_bad[0][pos] = "junk"
    stats = _fresh_stats()
    assert _geometry_signature(
        _write_tmp(poly_lines([("A", 15, all_bad)])), stats) == []
    assert stats["malformed_path_token_inputs"] == 9, stats

    # R 快捷键五项 x,y,w,h,rot。
    for pos in range(1, 6):
        zero = [list(r_path)]
        zero[0][pos] = 0
        zero_sig = _geometry_signature(
            _write_tmp(poly_lines([("A", 15, [zero[0]])])))
        for bad in bads:
            mut = [list(r_path)]
            mut[0][pos] = bad
            stats = _fresh_stats()
            sig = _geometry_signature(
                _write_tmp(poly_lines([("A", 15, mut)])), stats)
            assert sig == zero_sig, (pos, bad)
            expected = {"malformed_rotation_inputs": 0,
                        "malformed_mirror_inputs": 0,
                        "malformed_path_token_inputs": 1}
            if isinstance(bad, float):
                expected["malformed_record_nonfinite_constants"] = 1
            assert stats == expected, (pos, bad, stats)
    r_all = [list(r_path)]
    for pos in range(1, 6):
        r_all[0][pos] = True
    stats = _fresh_stats()
    _geometry_signature(_write_tmp(poly_lines([("A", 15, r_all)])), stats)
    assert stats["malformed_path_token_inputs"] == 5, stats

    # 隐式坐标对的每个 token 同样严格（"1000"/True/"junk"/NaN 回退 0）。
    for pos in (2, 3, 4, 5):
        zero = [list(imp_path)]
        zero[0][pos] = 0
        zero_sig = _geometry_signature(
            _write_tmp(poly_lines([("A", 15, [zero[0]])])))
        for bad in bads:
            mut = [list(imp_path)]
            mut[0][pos] = bad
            stats = _fresh_stats()
            sig = _geometry_signature(
                _write_tmp(poly_lines([("A", 15, mut)])), stats)
            assert sig == zero_sig, (pos, bad)
            assert stats["malformed_path_token_inputs"] == 1, (pos, bad, stats)

    # None 视为未设：不计数、几何同合法 0。
    for path_val, pos in (([list(token_path)], 0), ([list(r_path)], 1),
                          ([list(imp_path)], 2)):
        unset = [list(path_val[0])]
        unset[0][pos] = None
        zero = [list(path_val[0])]
        zero[0][pos] = 0
        stats = _fresh_stats()
        assert _geometry_signature(
            _write_tmp(poly_lines([("A", 15, unset)])), stats) == \
            _geometry_signature(_write_tmp(poly_lines([("A", 15, zero)])))
        assert "malformed_path_token_inputs" not in stats, stats

    # 未进入几何的记录（空网名 / 非铜层）不计数。
    skipped_bad = [list(token_path)]
    for pos in (0, 1, 3, 4, 6, 7, 8, 10, 11):
        skipped_bad[0][pos] = "junk"
    stats = _fresh_stats()
    assert _geometry_signature(_write_tmp(poly_lines(
        [("", 15, skipped_bad), ("A", 50, skipped_bad)])), stats) == []
    assert "malformed_path_token_inputs" not in stats, stats

    # cli 动态键非零才出现；check3 双加载仍只计一次（9 不是 18）。
    from geotruth import cli
    clean = cli.check3(str(FIXTURE))
    assert "malformed_path_token_inputs" not in clean
    one = [list(token_path)]
    one[0][3] = "1000"
    out = cli.check3(str(_write_tmp(poly_lines([("A", 15, one)]))))
    assert out["malformed_path_token_inputs"] == 1, out
    out = cli.check3(str(_write_tmp(poly_lines([("A", 15, all_bad)]))))
    assert out["malformed_path_token_inputs"] == 9, out


def test_malformed_layer_id_counted_not_guessed():
    # Round OQ（queue H seed step 10）：check3 layerId 此前走
    # int(_float(...)) 静默回退："1000" 被当层 1000、True 被当层 1
    # （铜层！）、1.5 截断为 1、垃圾值/NaN 静默变 0，均无披露。
    # 现只认非 bool 整数或整数值有限 float，畸形逐个计数
    # （malformed_layer_id_inputs）并回退各调用点既有默认，
    # None/缺失未设计数。消费点：PAD 定义、LAYER body 回退、
    # netted LINE（退化检查后）、netted POLY/POUR/FILL（入场门，
    # 畸形被门丢弃仍计数）；无网名/退化/head refs 在场时不计数。
    def mutate(types, value):
        hits, out = 0, []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") in types:
                body = dict(body)
                if value is ...:
                    body.pop("layerId", None)
                else:
                    body["layerId"] = value
                line = _join(head, body)
                hits += 1
            out.append(line)
        return hits, out

    baseline = _geometry_signature(FIXTURE)
    bads = ("1000", True, "junk", float("nan"), 1.5)
    # LINE：18 条仅 7 条带 netName 进几何；畸形回退合法层 0。
    line_zero = _geometry_signature(_write_tmp(mutate(("LINE",), 0)[1]))
    assert line_zero != baseline and len(line_zero) == 12
    for bad in bads:
        hits, lines = mutate(("LINE",), bad)
        assert hits == 18, hits
        stats = _fresh_stats()
        assert _geometry_signature(_write_tmp(lines), stats) == line_zero
        assert stats["malformed_layer_id_inputs"] == 7, (bad, stats)
    # PAD：4 条定义读取时即消费；畸形回退未设 None（同合法 None）。
    pad_unset = _geometry_signature(_write_tmp(mutate(("PAD",), None)[1]))
    assert pad_unset != baseline
    for bad in bads:
        hits, lines = mutate(("PAD",), bad)
        assert hits == 4, hits
        stats = _fresh_stats()
        assert _geometry_signature(_write_tmp(lines), stats) == pad_unset
        assert stats["malformed_layer_id_inputs"] == 4, (bad, stats)
    # None/缺失未设不计数；合法整数与整数值 float 不计数、几何不变。
    for types, value in ((("LINE",), None), (("LINE",), ...),
                         (("PAD",), ...), (("LINE",), 1.0),
                         (("PAD",), 1.0)):
        stats = _fresh_stats()
        sig = _geometry_signature(
            _write_tmp(mutate(types, value)[1]), stats)
        assert "malformed_layer_id_inputs" not in stats, (types, value)
        if value == 1.0:
            assert sig == baseline, (types, value)

    # 合成记录：POUR 入场门、LAYER body 回退与 tombstone 语义。
    def synth(layer_head, layer_body, records):
        return [_join({"type": "DOCHEAD", "ticket": 1},
                      {"docType": "PCB", "uuid": "u"}),
                _join(layer_head, layer_body)] + records

    def pour(net, layer):
        return _join({"type": "POUR", "ticket": 3, "id": "p1"},
                     {"netName": net, "layerId": layer,
                      "path": [[0, 0, "L", 10, 0, "L", 10, 10]]})

    def seg(net, layer, degenerate=False):
        return _join({"type": "LINE", "ticket": 4, "id": "l1"},
                     {"netName": net, "layerId": layer, "startX": 0,
                      "startY": 0, "endX": 0 if degenerate else 10,
                      "endY": 0, "width": 1})

    refs_head = {"type": "LAYER", "ticket": 2, "id": '["LAYER",15]'}
    for bad in bads:
        # netted POUR 畸形 layerId 被铜层门丢弃，但仍计数。
        stats = _fresh_stats()
        sig = _geometry_signature(_write_tmp(synth(
            refs_head, {"layerType": "TOP"}, [pour("A", bad)])), stats)
        assert sig == [] and stats["malformed_layer_id_inputs"] == 1, bad
        # LAYER 无 refs 时 body layerId 被取用：畸形回退 0，
        # 铜层 15 未注册，POUR 15 随之不过门；计数恰 1。
        stats = _fresh_stats()
        sig = _geometry_signature(_write_tmp(synth(
            {"type": "LAYER", "ticket": 2, "id": "x"},
            {"layerType": "TOP", "layerId": bad}, [pour("A", 15)])), stats)
        assert sig == [] and stats["malformed_layer_id_inputs"] == 1, bad
    # tombstone 不计数：无网名 POUR/LINE、head refs 在场时的
    # body layerId、LAYER body 缺失。退化 netted LINE 现按铜点
    # 入模（Round TI），layerId 被取用、畸形计数一次。
    for lines in (
            synth(refs_head, {"layerType": "TOP"}, [pour("", "junk")]),
            synth(refs_head, {"layerType": "TOP"}, [seg("", "junk")]),
            synth(refs_head, {"layerType": "TOP", "layerId": "junk"},
                  [pour("A", 15)]),
            synth({"type": "LAYER", "ticket": 2, "id": "x"},
                  {"layerType": "TOP"}, [pour("A", 15)])):
        stats = _fresh_stats()
        _geometry_signature(_write_tmp(lines), stats)
        assert "malformed_layer_id_inputs" not in stats, stats
    stats = _fresh_stats()
    _geometry_signature(_write_tmp(synth(
        refs_head, {"layerType": "TOP"},
        [seg("A", "junk", degenerate=True)])), stats)
    assert stats["malformed_layer_id_inputs"] == 1, stats
    # 合法对照：POUR 15.0 与 LAYER body 15 均进几何且不计数。
    for lines in (
            synth(refs_head, {"layerType": "TOP"}, [pour("A", 15.0)]),
            synth({"type": "LAYER", "ticket": 2, "id": "x"},
                  {"layerType": "TOP", "layerId": 15}, [pour("A", 15)])):
        stats = _fresh_stats()
        sig = _geometry_signature(_write_tmp(lines), stats)
        assert len(sig) == 1, sig
        assert "malformed_layer_id_inputs" not in stats, stats
    # cli 动态键非零才出现且不双计；干净输入无此键。
    from geotruth import cli
    assert "malformed_layer_id_inputs" not in cli.check3(str(FIXTURE))
    out = cli.check3(str(_write_tmp(mutate(("LINE",), "1000")[1])))
    assert out["malformed_layer_id_inputs"] == 7, out


def test_malformed_check3_pad_num_counted_not_guessed():
    # Round PG (queue H step 26): PAD body num lands in
    # _PadDef.number, the join key for the PAD_NET by-number
    # fallback in _resolve_pad_link. The old
    # str(body.get("num", "")) coerced silently: int 1 ->
    # "1" false-joined a PAD_NET link for number "1",
    # bool/list/dict became distinct strings, and None ->
    # "None" while missing/"" -> "". Now: legal = string
    # verbatim; missing/None unset ("", uncounted);
    # present-malformed counted once per consumed PAD
    # record on malformed_check3_pad_num_inputs, fallback
    # "". A PAD skipped for empty primitive_id never reads
    # num and stays uncounted (existing gating/order).
    key = "malformed_check3_pad_num_inputs"

    def synth(num=..., link_number="1", extra_pads=()):
        pad_body = {"centerX": 0, "centerY": 0, "layerId": 1,
                    "plated": True,
                    "defaultPad": {"width": 10, "height": 10,
                                   "padType": "RECT"}}
        if num is not ...:
            pad_body["num"] = num
        records = [
            ({"type": "DOCHEAD"},
             {"docType": "FOOTPRINT", "uuid": "fp1"}),
            ({"type": "PAD", "id": "p1"}, pad_body),
            ({"type": "PAD", "id": "p2"},
             dict(pad_body, centerX=1000, num="2")),
        ]
        records.extend(extra_pads)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"}, {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "c1", "key": "Footprint", "value": "fp1"}),
            # pad_id "nope" misses, so resolution must use the
            # by-number fallback against _PadDef.number.
            ({"type": "PAD_NET",
              "id": json.dumps(["x", "c1", link_number, "nope"])},
             {"padNet": "NET1"}),
        ]
        return _write_tmp([_join(head, body) for head, body in records])

    def nets(path, stats):
        return [(e.kind, e.net) for e in load_elements(path, stats)]

    # Legal string verbatim (no strip): resolves by number.
    stats = _fresh_stats()
    assert nets(synth("1"), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth(" A1 ", link_number=" A1 "), stats) == \
        [("PAD", "NET1")]
    assert key not in stats, stats
    # Missing / None / "" are all unset "": no join, no count.
    for unset in (..., None, ""):
        stats = _fresh_stats()
        assert nets(synth(unset), stats) == [], unset
        assert key not in stats, (unset, stats)
    # Present-malformed: counted once, fallback "" (no join,
    # including int 1 which used to false-join "1").
    for bad in (1, 123, True, False, 1.0, ["1"], {"n": 1}):
        stats = _fresh_stats()
        assert nets(synth(bad), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates: the same malformed PAD record twice is two
    # consumed records -> count 2 (dict overwrite does not
    # un-consume the first).
    dup_body = {"centerX": 0, "centerY": 0, "layerId": 1,
                "plated": True, "num": 123,
                "defaultPad": {"width": 10, "height": 10,
                               "padType": "RECT"}}
    stats = _fresh_stats()
    assert nets(synth(123, extra_pads=[
        ({"type": "PAD", "id": "p1"}, dup_body)]), stats) == []
    assert stats[key] == 2, stats
    # Same id overwritten by a later legal record: first
    # (malformed) still counted, later legal number wins.
    stats = _fresh_stats()
    assert nets(synth(123, extra_pads=[
        ({"type": "PAD", "id": "p1"}, dict(dup_body, num="1"))]),
        stats) == [("PAD", "NET1")]
    assert stats[key] == 1, stats
    # Skipped before num is read: empty primitive_id PAD with
    # malformed num stays uncounted.
    stats = _fresh_stats()
    assert nets(synth("1", extra_pads=[
        ({"type": "PAD"}, dup_body),
        ({"type": "PAD", "id": ""}, dict(dup_body, id=""))]),
        stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    # Real fixture: all 4 PADs malformed -> count 4, geometry
    # identical to the num="" fallback mutation.
    def mutate_pads(**changes):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD":
                body = dict(body)
                body.update(changes)
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture PAD count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_pads(num=123)), stats)
    assert stats[key] == 4, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_pads(num=""))), dirty
    # cli dynamic key nonzero only, no double count (cli loads
    # the file twice but passes stats once); clean has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth(123, extra_pads=[
        ({"type": "PAD", "id": "p1"}, dup_body)])))
    assert out[key] == 2, out


def test_malformed_check3_padnet_number_counted_not_guessed():
    # Round PI (queue H step 28): PAD_NET head-id number
    # segment parts[2] lands in _PadLink.number, the join
    # key for the by-number fallback in _resolve_pad_link
    # (the other side of Round PG's PAD num). The old
    # str(parts[2]) if parts[2] is not None else "" coerced
    # silently: int 1 -> "1" false-joined a legal pad
    # number "1", bool/list/dict/float became distinct
    # strings. Now: legal = string verbatim; None unset
    # ("", uncounted, same as the old ternary); present-
    # malformed counted once per consumed PAD_NET record
    # on malformed_check3_padnet_number_inputs, fallback
    # "". Consumed = PCB doc, head id >= 4 segments, and
    # non-empty pad_id (existing gating/order); skipped
    # records never read the segment and stay uncounted.
    key = "malformed_check3_padnet_number_inputs"

    def synth(seg="1", pad_id="nope", comp="c1", net="NET1",
              extra_links=(), pre_links=()):
        pad_body = {"centerX": 0, "centerY": 0, "layerId": 1,
                    "plated": True,
                    "defaultPad": {"width": 10, "height": 10,
                                   "padType": "RECT"}}
        records = [
            ({"type": "DOCHEAD"},
             {"docType": "FOOTPRINT", "uuid": "fp1"}),
            ({"type": "PAD", "id": "p1"}, dict(pad_body, num="1")),
            ({"type": "PAD", "id": "p2"},
             dict(pad_body, centerX=1000, num="2")),
        ]
        records.extend(pre_links)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"}, {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "c1", "key": "Footprint", "value": "fp1"}),
            # pad_id "nope" misses, so resolution must use the
            # by-number fallback against _PadDef.number.
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", comp, seg, pad_id])},
             {"padNet": net}),
        ]
        records.extend(extra_links)
        return _write_tmp([_join(head, body) for head, body in records])

    def link(seg, pad_id="nope", comp="c1", net="NET1"):
        return ({"type": "PAD_NET",
                 "id": json.dumps(["PAD_NET", comp, seg, pad_id])},
                {"padNet": net})

    def nets(path, stats):
        return [(e.kind, e.net) for e in load_elements(path, stats)]

    # Legal string verbatim (no strip): "1" resolves by
    # number, " 1 " does not join pad number "1".
    stats = _fresh_stats()
    assert nets(synth("1"), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth(" 1 "), stats) == []
    assert key not in stats, stats
    # None / "" are both unset "": no join, no count. (No
    # "missing" case: len(parts) >= 4 means the segment is
    # always present on a consumed record.)
    for unset in (None, ""):
        stats = _fresh_stats()
        assert nets(synth(unset), stats) == [], unset
        assert key not in stats, (unset, stats)
    # Present-malformed: counted once, fallback "" (no
    # join, including int 1 which used to false-join "1").
    for bad in (1, 123, True, False, 0, 1.0, ["1"], {"n": 1}):
        stats = _fresh_stats()
        assert nets(synth(bad), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates: the same malformed link twice is two
    # consumed records -> count 2 (element dedup does not
    # un-consume the second).
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link(123)]), stats) == []
    assert stats[key] == 2, stats
    # Malformed plus legal duplicate: malformed still
    # counted, legal link resolves.
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link("1")]), stats) == \
        [("PAD", "NET1")]
    assert stats[key] == 1, stats
    # Skipped before the segment is read: non-PCB doc,
    # short head id (< 4 segments), empty/None pad_id
    # records carrying malformed segments stay uncounted.
    stats = _fresh_stats()
    assert nets(synth("1", pre_links=[link(123, net="NET9")],
                      extra_links=[
                          ({"type": "PAD_NET",
                            "id": json.dumps(["PAD_NET", "c1", 123])},
                           {"padNet": "NET8"}),
                          link(123, pad_id=""),
                          link(123, pad_id=None)]),
                stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    # Consumed at load but number never used by the
    # fallback: pad_id hit, empty padNet, unknown
    # component still count (loader-consumption口径,
    # mirroring Round PG/PH).
    stats = _fresh_stats()
    assert nets(synth(123, pad_id="p1"), stats) == [("PAD", "NET1")]
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert nets(synth(123, net=""), stats) == []
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert nets(synth(123, comp="zz"), stats) == []
    assert stats[key] == 1, stats
    # Real fixture: all 4 PAD_NET segments malformed ->
    # count 4, geometry identical to the seg="" fallback
    # mutation (fixture links resolve by pad_id, so the
    # number is unused there either way).
    def mutate_links(seg):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD_NET":
                parts = json.loads(head["id"])
                parts[2] = seg
                head = dict(head, id=json.dumps(parts))
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture PAD_NET count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_links(123)), stats)
    assert stats[key] == 4, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_links(""))), dirty
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth(123, extra_links=[link(123)])))
    assert out[key] == 2, out


def test_malformed_check3_padnet_pad_id_counted_not_guessed():
    # Round PJ (queue H step 29): PAD_NET head-id pad_id
    # segment parts[3] lands in _PadLink.pad_id, the primary
    # join key in _resolve_pad_link, and its non-emptiness is
    # itself the link consumption gate. The old
    # str(parts[3]) if parts[3] is not None else "" coerced
    # silently: int 123 -> "123" false-joined a pad whose id
    # is literally "123", bool/list/dict/float became distinct
    # strings, and 0/False coerced truthy so the link was
    # consumed and could resolve by number. Now: legal =
    # string verbatim; None unset ("", uncounted, same as the
    # old ternary); present-malformed counted once per record
    # reaching the pad_id read (PCB doc, head id >= 4
    # segments) on malformed_check3_padnet_pad_id_inputs,
    # fallback "". The "" fallback trips the existing
    # empty-pad_id gate, so the whole link is dropped --
    # including the by-number fallback: a malformed pad_id
    # link is not rescued by a legal number segment. That
    # trade-off is pinned below, never guessed/coerced.
    key = "malformed_check3_padnet_pad_id_inputs"
    num_key = "malformed_check3_padnet_number_inputs"

    def synth(pad_id="123", seg="9", comp="c1", net="NET1",
              extra_links=(), pre_links=(),
              pads=(("123", "1", 0), ("p2", "2", 1000))):
        pad_body = {"centerY": 0, "layerId": 1, "plated": True,
                    "defaultPad": {"width": 10, "height": 10,
                                   "padType": "RECT"}}
        records = [({"type": "DOCHEAD"},
                    {"docType": "FOOTPRINT", "uuid": "fp1"})]
        for pid, num, x in pads:
            records.append(({"type": "PAD", "id": pid},
                            dict(pad_body, centerX=x, num=num)))
        records.extend(pre_links)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"}, {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "c1", "key": "Footprint", "value": "fp1"}),
            # seg "9" misses every pad number, so resolution
            # must come from the pad_id join alone.
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", comp, seg, pad_id])},
             {"padNet": net}),
        ]
        records.extend(extra_links)
        return _write_tmp([_join(head, body) for head, body in records])

    def link(pad_id, seg="9", comp="c1", net="NET1"):
        return ({"type": "PAD_NET",
                 "id": json.dumps(["PAD_NET", comp, seg, pad_id])},
                {"padNet": net})

    def nets(path, stats):
        return [(e.kind, e.net) for e in load_elements(path, stats)]

    # Legal string verbatim (no strip): "123" joins pad id
    # "123", " 123 " does not. A legal miss still resolves
    # via the by-number fallback (seg "1").
    stats = _fresh_stats()
    assert nets(synth("123"), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth(" 123 "), stats) == []
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth("nope", seg="1"), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    # None / "" are both unset "": link skipped before the
    # number segment is read, so even a legal seg "1" cannot
    # rescue it by number, and nothing counts. (No "missing"
    # case: len(parts) >= 4 means the segment is always
    # present on a record reaching this read.)
    for unset in (None, ""):
        stats = _fresh_stats()
        assert nets(synth(unset, seg="1"), stats) == [], unset
        assert key not in stats, (unset, stats)
        assert num_key not in stats, (unset, stats)
    # Present-malformed: counted once, fallback "" drops the
    # link (int 123 no longer false-joins pad id "123").
    for bad in (123, 999, True, False, 0, 1.0, ["123"],
                {"id": "123"}):
        stats = _fresh_stats()
        assert nets(synth(bad), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Trade-off pin: malformed pad_id + legal number segment
    # still drops the whole link -- the by-number fallback
    # (seg "1" -> pad "123") does not rescue it, unlike the
    # legal-miss case above. 0/False previously coerced
    # truthy and resolved exactly this way.
    for bad in (999, 0, False):
        stats = _fresh_stats()
        assert nets(synth(bad, seg="1"), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Bool/list no longer false-join pads whose ids are the
    # coerced strings "True" / "['123']".
    for bad, literal in ((True, "True"), (["123"], "['123']")):
        stats = _fresh_stats()
        assert nets(synth(bad, pads=((literal, "1", 0),
                                     ("p2", "2", 1000))),
                    stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates: the same malformed link twice is two
    # records reaching the read -> count 2.
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link(123)]), stats) == []
    assert stats[key] == 2, stats
    # Malformed plus legal duplicate: malformed still
    # counted, legal link resolves.
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link("123")]), stats) == \
        [("PAD", "NET1")]
    assert stats[key] == 1, stats
    # Skipped before the segment is read: non-PCB doc and
    # short head id (< 4 segments) records carrying malformed
    # pad_id segments stay uncounted.
    stats = _fresh_stats()
    assert nets(synth("123", pre_links=[link(123, net="NET9")],
                      extra_links=[
                          ({"type": "PAD_NET",
                            "id": json.dumps(["PAD_NET", "c1", "9"])},
                           {"padNet": "NET8"})]),
                stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    # Read but link unusable downstream: empty padNet and
    # unknown component are not load-time gates, so the
    # malformed segment was still consumed and counts
    # (loader-consumption口径, mirroring Round PG/PH/PI).
    stats = _fresh_stats()
    assert nets(synth(123, net=""), stats) == []
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert nets(synth(123, comp="zz"), stats) == []
    assert stats[key] == 1, stats
    # Interaction with the parts[2] number counter (Round
    # PI): pad_id is evaluated first. Both segments malformed
    # -> only the pad_id key counts; the link drops before
    # the number segment is read, same as empty/None pad_id
    # records in PI (number never consumed, no double count,
    # each segment counted at most once). Legal pad_id +
    # malformed number -> only the number key counts and the
    # pad_id join still resolves.
    stats = _fresh_stats()
    assert nets(synth(123, seg=456), stats) == []
    assert stats[key] == 1, stats
    assert num_key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth("123", seg=1), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    assert stats[num_key] == 1, stats
    stats = _fresh_stats()
    assert nets(synth(None, seg=456), stats) == []
    assert key not in stats, stats
    assert num_key not in stats, stats
    # Real fixture: all 4 PAD_NET pad_id segments malformed
    # -> count 4, geometry identical to the parts[3]=""
    # fallback mutation (both drop all 4 links), and the
    # legal number segments stay uncounted.
    def mutate_links(pad_id):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD_NET":
                parts = json.loads(head["id"])
                parts[3] = pad_id
                head = dict(head, id=json.dumps(parts))
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture PAD_NET count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_links(123)), stats)
    assert stats[key] == 4, stats
    assert num_key not in stats, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_links(""))), dirty
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth(123, extra_links=[link(123)])))
    assert out[key] == 2, out
    assert num_key not in out, out


def test_malformed_check3_padnet_component_id_counted_not_guessed():
    # Round PK (queue H step 30): PAD_NET head-id component_id
    # segment parts[1] lands in _PadLink.component_id, the
    # component join key in _resolve_pad_link (unknown
    # component -> whole link unresolved), and the same value
    # looked up component_footprints. The old two read sites
    # each wrote str(parts[1]) with no None ternary, coercing
    # silently: int 123 -> "123" false-joined a component
    # whose id is literally "123" (and pulled its footprint
    # map), None -> "None" false-joined component "None",
    # bool/list/dict/float became distinct strings. Now:
    # legal = string verbatim; None unset ("", uncounted,
    # mirroring Round PI/PJ neighbours -- a disclosed change
    # from "None"); present-malformed counted once per
    # consumed record (PCB doc, head id >= 4 segments, legal
    # non-empty pad_id) on
    # malformed_check3_padnet_component_id_inputs, fallback
    # "". The segment is evaluated once and reused for both
    # component_id and the footprint lookup. The "" fallback
    # fails the component lookup, so the link stays in
    # pad_links but resolves nowhere: neither the pad_id
    # join nor the by-number fallback is reachable. That
    # trade-off is pinned below, never guessed/coerced.
    key = "malformed_check3_padnet_component_id_inputs"
    pad_key = "malformed_check3_padnet_pad_id_inputs"
    num_key = "malformed_check3_padnet_number_inputs"

    def synth(comp_seg="123", seg="9", pad_id="p1", comp_id="123",
              net="NET1", extra_links=(), pre_links=()):
        records = [
            ({"type": "DOCHEAD"},
             {"docType": "FOOTPRINT", "uuid": "fp1"}),
            ({"type": "PAD", "id": "p1"},
             {"centerX": 0, "centerY": 0, "layerId": 1,
              "plated": True, "num": "1",
              "defaultPad": {"width": 10, "height": 10,
                             "padType": "RECT"}}),
        ]
        records.extend(pre_links)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
            ({"type": "COMPONENT", "id": comp_id}, {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": comp_id, "key": "Footprint",
              "value": "fp1"}),
            # seg "9" misses the pad number, so resolution
            # must come from the pad_id join alone.
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", comp_seg, seg, pad_id])},
             {"padNet": net}),
        ]
        records.extend(extra_links)
        return _write_tmp([_join(head, body) for head, body in records])

    def link(comp_seg, seg="9", pad_id="p1", net="NET1"):
        return ({"type": "PAD_NET",
                 "id": json.dumps(["PAD_NET", comp_seg, seg, pad_id])},
                {"padNet": net})

    def nets(path, stats):
        return [(e.kind, e.net) for e in load_elements(path, stats)]

    # Legal string verbatim (no strip): "123" joins component
    # "123", " 123 " does not. Legal unknown "zz" and legal
    # "" resolve nowhere; none of these count.
    stats = _fresh_stats()
    assert nets(synth("123"), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    for legal in (" 123 ", "zz", ""):
        stats = _fresh_stats()
        assert nets(synth(legal), stats) == [], legal
        assert key not in stats, (legal, stats)
    # None is unset "": uncounted, and no longer false-joins
    # a component literally id'd "None" (old str(None)).
    stats = _fresh_stats()
    assert nets(synth(None, comp_id="None"), stats) == []
    assert key not in stats, stats
    # Present-malformed: counted once, fallback "" resolves
    # nowhere (int 123 no longer false-joins component
    # "123" nor pulls its footprint map).
    for bad in (123, 999, True, False, 0, 1.0, ["123"],
                {"id": "123"}):
        stats = _fresh_stats()
        assert nets(synth(bad), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Malformed segments no longer false-join components
    # whose ids are the coerced strings.
    for bad, literal in ((123, "123"), (999, "999"),
                         (True, "True"), (["123"], "['123']")):
        stats = _fresh_stats()
        assert nets(synth(bad, comp_id=literal), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Trade-off pin: malformed component_id + legal pad_id
    # and legal number segment still resolves nowhere --
    # _resolve_pad_link returns None on the unknown ""
    # component before either the pad_id join or the
    # by-number fallback (seg "1" -> pad "p1") is reached.
    stats = _fresh_stats()
    assert nets(synth(123, seg="1"), stats) == []
    assert stats[key] == 1, stats
    assert num_key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth(123, seg="1", pad_id="nope"), stats) == []
    assert stats[key] == 1, stats
    # Duplicates: the same malformed link twice is two
    # consumed records -> count 2 (evaluated once per
    # record despite the two former read sites).
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link(123)]), stats) == []
    assert stats[key] == 2, stats
    # Malformed plus legal duplicate: malformed still
    # counted, legal link resolves.
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link("123")]), stats) == \
        [("PAD", "NET1")]
    assert stats[key] == 1, stats
    # Skipped before the segment is read: non-PCB doc and
    # short head id (< 4 segments) records carrying
    # malformed component segments stay uncounted.
    stats = _fresh_stats()
    assert nets(synth("123", pre_links=[link(123, net="NET9")],
                      extra_links=[
                          ({"type": "PAD_NET",
                            "id": json.dumps(["PAD_NET", 123, "9"])},
                           {"padNet": "NET8"})]),
                stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    # Read but link unusable downstream: empty padNet is not
    # a load-time gate, so the malformed segment was still
    # consumed and counts (loader-consumption口径,
    # mirroring Round PG/PH/PI/PJ).
    stats = _fresh_stats()
    assert nets(synth(123, net=""), stats) == []
    assert stats[key] == 1, stats
    # Gate order vs the parts[3] pad_id counter (Round PJ):
    # pad_id is evaluated first and drops the link if empty,
    # so a malformed/None/"" pad_id pre-empts component_id
    # counting on the same record (segment never read, same
    # masking direction as PJ over the number segment).
    stats = _fresh_stats()
    assert nets(synth(123, pad_id=456), stats) == []
    assert stats[pad_key] == 1, stats
    assert key not in stats, stats
    assert num_key not in stats, stats
    for unset_pad in (None, ""):
        stats = _fresh_stats()
        assert nets(synth(123, pad_id=unset_pad), stats) == []
        assert key not in stats, (unset_pad, stats)
        assert pad_key not in stats, (unset_pad, stats)
    # Interaction with the parts[2] number counter (Round
    # PI): independent segments, neither masks the other.
    # Both malformed (legal pad_id) -> both keys count once;
    # legal component + malformed number -> only number key,
    # pad_id join still resolves.
    stats = _fresh_stats()
    assert nets(synth(123, seg=456), stats) == []
    assert stats[key] == 1, stats
    assert stats[num_key] == 1, stats
    assert pad_key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth("123", seg=1), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    assert stats[num_key] == 1, stats
    # Real fixture: all 4 PAD_NET component segments
    # malformed -> count 4, geometry identical to the
    # parts[1]="" fallback mutation (both leave all 4 links
    # unresolved), neighbour segments stay uncounted.
    def mutate_links(comp_seg):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD_NET":
                parts = json.loads(head["id"])
                parts[1] = comp_seg
                head = dict(head, id=json.dumps(parts))
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture PAD_NET count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_links(123)), stats)
    assert stats[key] == 4, stats
    assert pad_key not in stats, stats
    assert num_key not in stats, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_links(""))), dirty
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth(123, extra_links=[link(123)])))
    assert out[key] == 2, out
    assert pad_key not in out, out
    assert num_key not in out, out


def test_malformed_check3_padnet_pad_net_counted_not_guessed():
    # Round PL (queue H step 31): PAD_NET body padNet lands
    # in _PadLink.net, the pad's net label at expansion.
    # The old str(body.get("padNet") or "") coerced silently:
    # truthy malformed 123 -> "123", True -> "True",
    # ["NET1"] -> "['NET1']" false-joined a real net of
    # that literal name; falsy malformed 0/False/[]
    # collapsed to "". Now, mirroring check4 Round OW:
    # legal = string verbatim; None/missing unset ("",
    # uncounted); present-malformed (incl. 0/False) counted
    # once per consumed record (PCB doc, head id >= 4
    # segments, legal non-empty pad_id) on
    # malformed_check3_padnet_pad_net_inputs, fallback ""
    # -- the empty net then skips the link at expansion
    # (if not link.net), so the pad never enters geometry.
    # Never guessed/coerced. This closes the PI/PJ/PK/PL
    # PAD_NET record family.
    key = "malformed_check3_padnet_pad_net_inputs"
    comp_key = "malformed_check3_padnet_component_id_inputs"
    pad_key = "malformed_check3_padnet_pad_id_inputs"
    num_key = "malformed_check3_padnet_number_inputs"
    missing = object()

    def body_of(net):
        return {} if net is missing else {"padNet": net}

    def synth(net="NET1", comp_seg="123", seg="9", pad_id="p1",
              extra_links=(), pre_links=()):
        records = [
            ({"type": "DOCHEAD"},
             {"docType": "FOOTPRINT", "uuid": "fp1"}),
            ({"type": "PAD", "id": "p1"},
             {"centerX": 0, "centerY": 0, "layerId": 1,
              "plated": True, "num": "1",
              "defaultPad": {"width": 10, "height": 10,
                             "padType": "RECT"}}),
        ]
        records.extend(pre_links)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "123"}, {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "123", "key": "Footprint",
              "value": "fp1"}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", comp_seg, seg, pad_id])},
             body_of(net)),
        ]
        records.extend(extra_links)
        return _write_tmp([_join(head, body) for head, body in records])

    def link(net, comp_seg="123", seg="9", pad_id="p1"):
        return ({"type": "PAD_NET",
                 "id": json.dumps(["PAD_NET", comp_seg, seg, pad_id])},
                body_of(net))

    def nets(path, stats):
        return [(e.kind, e.net) for e in load_elements(path, stats)]

    # Legal string verbatim (no strip): " NET1 " stays a
    # distinct net; legal "" skips expansion; none count.
    stats = _fresh_stats()
    assert nets(synth("NET1"), stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth(" NET1 "), stats) == [("PAD", " NET1 ")]
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth(""), stats) == []
    assert key not in stats, stats
    # None/missing unset: "" uncounted, link skipped at
    # expansion exactly as before.
    for unset in (None, missing):
        stats = _fresh_stats()
        assert nets(synth(unset), stats) == [], unset
        assert key not in stats, (unset, stats)
    # Present-malformed incl. falsy 0/False/[]: counted
    # once, fallback "" skips expansion -- truthy values
    # no longer false-join the literal coerced net name.
    for bad in (123, 999, True, False, 0, 1.5, ["NET1"], [],
                {"net": "NET1"}):
        stats = _fresh_stats()
        assert nets(synth(bad), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates: same malformed link twice = two consumed
    # records -> count 2; malformed + legal duplicate:
    # malformed still counted, legal link resolves.
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link(123)]), stats) == []
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert nets(synth(123, extra_links=[link("NET1")]), stats) == \
        [("PAD", "NET1")]
    assert stats[key] == 1, stats
    # Skipped before padNet is read: non-PCB doc and short
    # head id (< 4 segments) records carrying malformed
    # padNet stay uncounted.
    stats = _fresh_stats()
    assert nets(synth("NET1", pre_links=[link(123)],
                      extra_links=[
                          ({"type": "PAD_NET",
                            "id": json.dumps(["PAD_NET", "123", "9"])},
                           {"padNet": 456})]),
                stats) == [("PAD", "NET1")]
    assert key not in stats, stats
    # Gate order vs the parts[3] pad_id counter (Round
    # PJ): pad_id is evaluated first and drops the link if
    # empty, so malformed/None/"" pad_id pre-empts padNet
    # counting on the same record (field never read, same
    # masking direction as PJ over number/component).
    stats = _fresh_stats()
    assert nets(synth(123, pad_id=456), stats) == []
    assert stats[pad_key] == 1, stats
    assert key not in stats, stats
    for unset_pad in (None, ""):
        stats = _fresh_stats()
        assert nets(synth(123, pad_id=unset_pad), stats) == []
        assert key not in stats, (unset_pad, stats)
        assert pad_key not in stats, (unset_pad, stats)
    # Interaction with PI/PK segment counters: independent
    # fields, none masks another. All three malformed
    # (legal pad_id) -> all three keys count once; legal
    # segments + malformed padNet -> only this key.
    stats = _fresh_stats()
    assert nets(synth(123, comp_seg=456, seg=789), stats) == []
    assert stats[key] == 1, stats
    assert stats[comp_key] == 1, stats
    assert stats[num_key] == 1, stats
    assert pad_key not in stats, stats
    # Read but link unusable downstream: unknown component
    # still consumed padNet at load time and counts
    # (loader-consumption口径, mirroring PI/PJ/PK).
    stats = _fresh_stats()
    assert nets(synth(123, comp_seg="zz"), stats) == []
    assert stats[key] == 1, stats
    assert comp_key not in stats, stats
    # Real fixture: all 4 PAD_NET padNet values malformed
    # -> count 4, geometry identical to the padNet=""
    # fallback mutation, neighbour segments uncounted.
    def mutate_links(net):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD_NET":
                body = dict(body, padNet=net)
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 4, f"fixture PAD_NET count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_links(123)), stats)
    assert stats[key] == 4, stats
    assert comp_key not in stats, stats
    assert pad_key not in stats, stats
    assert num_key not in stats, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_links(""))), dirty
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth(123, extra_links=[link(123)])))
    assert out[key] == 2, out
    assert comp_key not in out, out
    assert pad_key not in out, out
    assert num_key not in out, out


def test_malformed_check3_net_name_counted_not_guessed():
    # Round PM (queue H step 32): LINE/VIA/POLY/POUR/FILL
    # body netName, one field at three read sites in
    # _load_elements, each followed by if not net:
    # continue. The old str(body.get("netName") or "")
    # coerced silently: truthy malformed 123 -> "123",
    # True -> "True", ["NET1"] -> "['NET1']" false-joined
    # a real net of that literal name in spacing findings;
    # falsy malformed 0/False/[] collapsed to "" and
    # dropped the element uncounted. Now, mirroring
    # check4 Round OS _net_name and Round PL _pad_net_net:
    # legal = string verbatim; None/missing unset ("",
    # uncounted, element skipped as today);
    # present-malformed (incl. 0/False) counted once per
    # consumed record on the one shared dynamic key
    # malformed_check3_net_name_inputs, fallback "" --
    # the element is skipped, never guessed/coerced.
    # Counting is at the netName read, after the PCB-doc
    # gate and before downstream geometry gates
    # (degenerate LINE, non-positive VIA diameter,
    # non-copper POLY layer); downstream malformed
    # counters are only reached for legal-net records.
    key = "malformed_check3_net_name_inputs"
    missing = object()
    kinds = ("LINE", "VIA", "POLY", "POUR", "FILL")

    def record(kind, net, rid="x1", **over):
        body = {"layerId": 1}
        if net is not missing:
            body["netName"] = net
        if kind == "LINE":
            body.update(startX=0, startY=0, endX=10, endY=0,
                        width=1)
        elif kind == "VIA":
            body.update(centerX=0, centerY=0, viaDiameter=10)
        else:
            body.update(path=[[0, 0, "L", 10, 0, "L", 10, 10]])
        body.update(over)
        return ({"type": kind, "id": rid}, body)

    def synth(records, pre=()):
        lines = [_join(head, body) for head, body in pre]
        lines += [
            _join({"type": "DOCHEAD"}, {"docType": "PCB"}),
            _join({"type": "LAYER", "id": '["LAYER",1]'},
                  {"layerType": "TOP"}),
        ]
        lines += [_join(head, body) for head, body in records]
        return _write_tmp(lines)

    def nets(path, stats):
        return [(e.kind, e.net) for e in load_elements(path, stats)]

    # Legal string verbatim for every kind (no strip):
    # " NET1 " stays a distinct net; legal "" skips the
    # element; neither counts.
    for kind in kinds:
        stats = _fresh_stats()
        assert nets(synth([record(kind, "NET1")]), stats) == \
            [(kind, "NET1")], kind
        assert key not in stats, (kind, stats)
        stats = _fresh_stats()
        assert nets(synth([record(kind, " NET1 ")]), stats) == \
            [(kind, " NET1 ")], kind
        assert key not in stats, (kind, stats)
        stats = _fresh_stats()
        assert nets(synth([record(kind, "")]), stats) == [], kind
        assert key not in stats, (kind, stats)
    # None/missing unset: "" uncounted, element skipped
    # exactly as before, for every kind.
    for kind in kinds:
        for unset in (None, missing):
            stats = _fresh_stats()
            assert nets(synth([record(kind, unset)]), stats) == [], \
                (kind, unset)
            assert key not in stats, (kind, unset, stats)
    # Present-malformed incl. falsy 0/False/[]: counted
    # once, fallback "" skips the element -- truthy
    # values no longer false-join the literal coerced
    # net name, for every kind.
    for kind in kinds:
        for bad in (123, 999, True, False, 0, 1.5, ["NET1"], [],
                    {"net": "NET1"}):
            stats = _fresh_stats()
            assert nets(synth([record(kind, bad)]), stats) == [], \
                (kind, bad)
            assert stats[key] == 1, (kind, bad, stats)
    # No false-join, explicit: malformed 123/True beside
    # real nets literally named "123"/"True" join
    # nothing; only the legal elements enter geometry.
    stats = _fresh_stats()
    assert nets(synth([
        record("LINE", 123, "a"),
        record("VIA", "123", "b"),
        record("POUR", True, "c"),
        record("LINE", "True", "d", startY=50, endY=50),
    ]), stats) == [("VIA", "123"), ("LINE", "True")]
    assert stats[key] == 2, stats
    # One shared counter for all kinds: one malformed
    # record of each kind sums on the single key.
    stats = _fresh_stats()
    assert nets(synth([record(kind, 123, f"r{i}")
                       for i, kind in enumerate(kinds)]),
                stats) == []
    assert stats[key] == 5, stats
    # Duplicates count per consumed record (element dedup
    # does not undo consumption); malformed + legal
    # duplicate: malformed still counted, legal resolves.
    stats = _fresh_stats()
    assert nets(synth([record("LINE", 123), record("LINE", 123)]),
                stats) == []
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert nets(synth([record("LINE", 123), record("LINE", "NET1")]),
                stats) == [("LINE", "NET1")]
    assert stats[key] == 1, stats
    # Skipped before netName is read: records in a
    # non-PCB (FOOTPRINT) document stay uncounted,
    # whatever their netName.
    stats = _fresh_stats()
    pre = [({"type": "DOCHEAD"},
            {"docType": "FOOTPRINT", "uuid": "fp1"})]
    pre += [record(kind, 123, f"pre{i}")
            for i, kind in enumerate(kinds)]
    assert nets(synth([record("LINE", "NET1")], pre=pre),
                stats) == [("LINE", "NET1")]
    assert key not in stats, stats
    # Downstream counters only reached for legal-net
    # records: malformed netName + malformed downstream
    # fields counts the net name only.
    downstream = ("malformed_line_endpoint_inputs",
                  "malformed_line_width_inputs",
                  "malformed_via_diameter_inputs",
                  "malformed_via_center_inputs",
                  "malformed_layer_id_inputs",
                  "malformed_path_token_inputs")
    stats = _fresh_stats()
    assert nets(synth([
        record("LINE", 123, "a", startX="junk", width="junk",
               layerId="junk"),
        record("VIA", 123, "b", viaDiameter="junk",
               centerX="junk", centerY="junk"),
        record("POLY", 123, "c", layerId="junk",
               path=[[0, 0, "L", "junk", 0, "L", 10, 10]]),
    ]), stats) == []
    assert stats[key] == 3, stats
    for other in downstream:
        assert other not in stats, (other, stats)
    # Legal net, downstream gates: the record is consumed
    # at the netName read (legal, so uncounted) and the
    # existing downstream order is unchanged.
    # Degenerate LINE now reads layerId/width for the copper
    # dot decision (Round TI): malformed width falls back 0,
    # no dot, both counters count once.
    stats = _fresh_stats()
    assert nets(synth([record("LINE", "NET1", endX=0,
                              width="junk", layerId="junk")]),
                stats) == []
    assert key not in stats, stats
    assert stats["malformed_line_width_inputs"] == 1, stats
    assert stats["malformed_layer_id_inputs"] == 1, stats
    # Malformed endpoints fall back degenerate: endpoint
    # counter counts 4, width read and counted too.
    stats = _fresh_stats()
    assert nets(synth([record("LINE", "NET1", startX="junk",
                              startY="junk", endX="junk",
                              endY="junk", width="junk")]),
                stats) == []
    assert stats["malformed_line_endpoint_inputs"] == 4, stats
    assert stats["malformed_line_width_inputs"] == 1, stats
    assert key not in stats, stats
    # Non-degenerate legal LINE reaches layerId/width.
    stats = _fresh_stats()
    assert nets(synth([record("LINE", "NET1", width="junk",
                              layerId="junk")]),
                stats) == [("LINE", "NET1")]
    assert stats["malformed_line_width_inputs"] == 1, stats
    assert stats["malformed_layer_id_inputs"] == 1, stats
    assert key not in stats, stats
    # Non-positive VIA diameter drops before center read;
    # malformed diameter counts and likewise pre-empts it.
    stats = _fresh_stats()
    assert nets(synth([record("VIA", "NET1", viaDiameter=0,
                              centerX="junk", centerY="junk")]),
                stats) == []
    assert key not in stats, stats
    assert "malformed_via_diameter_inputs" not in stats, stats
    assert "malformed_via_center_inputs" not in stats, stats
    stats = _fresh_stats()
    assert nets(synth([record("VIA", "NET1", viaDiameter="junk",
                              centerX="junk", centerY="junk")]),
                stats) == []
    assert stats["malformed_via_diameter_inputs"] == 1, stats
    assert "malformed_via_center_inputs" not in stats, stats
    assert key not in stats, stats
    # Non-copper POLY layer drops before path read;
    # malformed layerId counts, falls back non-copper,
    # and likewise pre-empts path; copper + malformed
    # path token reaches the path counter.
    junk_path = [[0, 0, "L", 10, 0, "L", "junk", 10]]
    stats = _fresh_stats()
    assert nets(synth([record("POLY", "NET1", layerId=50,
                              path=junk_path)]), stats) == []
    assert key not in stats, stats
    assert "malformed_layer_id_inputs" not in stats, stats
    assert "malformed_path_token_inputs" not in stats, stats
    stats = _fresh_stats()
    assert nets(synth([record("POLY", "NET1", layerId="junk",
                              path=junk_path)]), stats) == []
    assert stats["malformed_layer_id_inputs"] == 1, stats
    assert "malformed_path_token_inputs" not in stats, stats
    assert key not in stats, stats
    stats = _fresh_stats()
    assert nets(synth([record("POLY", "NET1", path=junk_path)]),
                stats) == [("POLY", "NET1")]
    assert stats["malformed_path_token_inputs"] == 1, stats
    assert key not in stats, stats
    # Real fixture: every LINE/VIA/POLY/POUR/FILL netName
    # malformed (51 records), but only the 21 PCB-doc
    # LINE/VIA records are consumed -- the 30 FOOTPRINT/
    # SYMBOL POLY/FILL records are gated out uncounted.
    # Geometry identical to the netName="" fallback
    # mutation; downstream neighbour keys absent.
    def mutate_nets(net):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") in kinds:
                body = dict(body, netName=net)
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 51, f"fixture netName record count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_nets(123)), stats)
    assert stats[key] == 21, stats
    for other in downstream:
        assert other not in stats, (other, stats)
    assert dirty == _geometry_signature(
        _write_tmp(mutate_nets(""))), dirty
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth([record("LINE", 123, "a"),
                                record("VIA", 0, "b")])))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_nets(123))))
    assert out[key] == 21, out


def test_malformed_check3_layer_type_counted_not_guessed():
    # Round PN (queue H step 33): PCB LAYER body layerType
    # decides copper membership (TOP/BOTTOM/SIGNAL enter
    # copper_ids), gating POLY/POUR/FILL admission and
    # LINE/VIA/PAD layer sets. The old
    # str(body.get("layerType") or "") coerced silently:
    # truthy malformed 123 -> "123", ["TOP"] -> "['TOP']",
    # falsy malformed 0/False collapsed to "" -- the layer
    # silently lost copper status, its POLY dropped and
    # its LINE lost layer attribution, uncounted. No JSON
    # non-string coerces to TOP/BOTTOM/SIGNAL, so malformed
    # can only subtract copper, never fabricate it: this
    # fix is disclosure-only, dirty geometry unchanged.
    # Now, mirroring Round PL/PM: legal = string verbatim
    # (copper iff in the existing set, exactly as today;
    # non-copper legal types like silk are normal, no
    # strip); None/missing unset ("", non-copper,
    # uncounted); present-malformed (incl. 0/False)
    # counted once per consumed PCB LAYER record on the
    # dynamic key malformed_check3_layer_type_inputs,
    # fallback "" (non-copper, never guessed). Counting is
    # at the layerType read, after layer_id resolution and
    # after the PCB-doc gate: non-PCB LAYER records are
    # uncounted, and a record malformed in both body
    # layerId (fallback path only; head refs pre-empt it)
    # and layerType counts both keys once each.
    key = "malformed_check3_layer_type_inputs"
    missing = object()

    def layer(layer_type, rid='["LAYER",1]', **over):
        body = {}
        if layer_type is not missing:
            body["layerType"] = layer_type
        body.update(over)
        head = {"type": "LAYER"}
        if rid is not missing:
            head["id"] = rid
        return (head, body)

    def synth(layers, pre=()):
        lines = [_join(head, body) for head, body in pre]
        lines.append(_join({"type": "DOCHEAD"},
                           {"docType": "PCB"}))
        lines += [_join(head, body) for head, body in layers]
        # Probe elements on layer 1: POLY admitted iff
        # layer 1 is copper; LINE layer set likewise; VIA
        # covers exactly the copper set.
        lines += [
            _join({"type": "POLY", "id": "p1"},
                  {"netName": "NET1", "layerId": 1,
                   "path": [[0, 0, "L", 10, 0, "L", 10, 10]]}),
            _join({"type": "LINE", "id": "l1"},
                  {"netName": "NET1", "layerId": 1,
                   "startX": 0, "startY": 20, "endX": 10,
                   "endY": 20, "width": 1}),
            _join({"type": "VIA", "id": "v1"},
                  {"netName": "NET1", "centerX": 30,
                   "centerY": 30, "viaDiameter": 10}),
        ]
        return _write_tmp(lines)

    def probe(path, stats):
        return [(e.kind, e.layers)
                for e in load_elements(path, stats)]

    copper = [("POLY", (1,)), ("LINE", (1,)), ("VIA", (1,))]
    non_copper = [("LINE", ()), ("VIA", ())]

    # Legal copper strings verbatim: copper, uncounted.
    for legal in ("TOP", "BOTTOM", "SIGNAL"):
        stats = _fresh_stats()
        assert probe(synth([layer(legal)]), stats) == copper, legal
        assert key not in stats, (legal, stats)
    # Legal non-copper strings: uncounted. Round TK: explicit
    # non-copper type gates the netted LINE too (only VIA
    # remains); "" is unset/unknown so LINE keeps fallback;
    # " TOP"/"top" now normalize to copper.
    for legal in ("TOP_SILK", "OUTLINE"):
        stats = _fresh_stats()
        assert probe(synth([layer(legal)]), stats) == \
            [("VIA", ())], legal
        assert key not in stats, (legal, stats)
    stats = _fresh_stats()
    assert probe(synth([layer("")]), stats) == non_copper, stats
    assert key not in stats, stats
    for legal in (" TOP", "top"):
        stats = _fresh_stats()
        assert probe(synth([layer(legal)]), stats) == copper, legal
        assert key not in stats, (legal, stats)
    # None/missing unset: "" non-copper, uncounted.
    for unset in (None, missing):
        stats = _fresh_stats()
        assert probe(synth([layer(unset)]), stats) == \
            non_copper, unset
        assert key not in stats, (unset, stats)
    # Present-malformed incl. falsy 0/False/[]: counted
    # once, fallback "" non-copper -- geometry identical
    # to the legal "" case, never guessed into copper.
    for bad in (123, 0, True, False, 1.5, ["TOP"], [],
                {"t": "TOP"}):
        stats = _fresh_stats()
        assert probe(synth([layer(bad)]), stats) == \
            non_copper, bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates count per consumed record. copper_ids
    # only ever adds: legal TOP then malformed same id
    # still counts the malformed record and keeps copper;
    # malformed then legal TOP counts once and the layer
    # becomes copper.
    stats = _fresh_stats()
    assert probe(synth([layer(123), layer(0)]), stats) == \
        non_copper, stats
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert probe(synth([layer("TOP"), layer(123)]),
                 stats) == copper, stats
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert probe(synth([layer(123), layer("TOP")]),
                 stats) == copper, stats
    assert stats[key] == 1, stats
    # Non-PCB LAYER records uncounted: FOOTPRINT-doc
    # malformed layerType is gated out before the read
    # (fixture: 109 FOOTPRINT vs 60 PCB LAYER records).
    stats = _fresh_stats()
    pre = [({"type": "DOCHEAD"},
            {"docType": "FOOTPRINT", "uuid": "fp1"}),
           layer(123, '["LAYER",9]'),
           layer(0, '["LAYER",10]')]
    assert probe(synth([layer("TOP")], pre=pre), stats) == \
        copper, stats
    assert key not in stats, stats
    # layerId interaction, head refs present: body
    # layerId is not read (junk uncounted), layerType
    # still counted; layer_id comes from the head ref.
    stats = _fresh_stats()
    assert probe(synth([layer(123, layerId="junk")]),
                 stats) == non_copper, stats
    assert stats[key] == 1, stats
    assert "malformed_layer_id_inputs" not in stats, stats
    # layerId interaction, fallback path (no head refs):
    # both-malformed counts both keys once each; layer_id
    # falls back to 0, layer 1 stays non-copper.
    stats = _fresh_stats()
    assert probe(synth([layer(123, rid=missing,
                               layerId="junk")]),
                 stats) == non_copper, stats
    assert stats[key] == 1, stats
    assert stats["malformed_layer_id_inputs"] == 1, stats
    # Fallback path, legal body layerId: id resolves from
    # the body, malformed layerType counted, non-copper;
    # legal TOP on the same path is copper, uncounted.
    stats = _fresh_stats()
    assert probe(synth([layer(123, rid=missing, layerId=1)]),
                 stats) == non_copper, stats
    assert stats[key] == 1, stats
    assert "malformed_layer_id_inputs" not in stats, stats
    stats = _fresh_stats()
    assert probe(synth([layer("TOP", rid=missing,
                               layerId=1)]),
                 stats) == copper, stats
    assert key not in stats, stats
    # Real fixture: every LAYER layerType malformed (169
    # records = 109 FOOTPRINT + 60 PCB), but only the 60
    # PCB-doc records are consumed and counted. Geometry
    # identical to the layerType="" fallback mutation.
    def mutate_types(value):
        hits = 0
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "LAYER":
                body = dict(body, layerType=value)
                line = _join(head, body)
                hits += 1
            out.append(line)
        assert hits == 169, f"fixture LAYER count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_types(123)),
                                stats)
    assert stats[key] == 60, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_types(""))), dirty
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth([layer(123),
                                layer(0, '["LAYER",2]')])))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_types(123))))
    assert out[key] == 60, out


def test_malformed_check3_doc_type_counted_not_guessed():
    # Round PO (queue H step 34): DOCHEAD body docType is
    # the master gate in _load_elements -- only "PCB"
    # reaches LAYER/LINE/VIA/POLY and COMPONENT/ATTR, only
    # "FOOTPRINT" buckets PAD definitions under doc_uuid.
    # The old str(body.get("docType", "")) coerced silently
    # (no or): 123 -> "123", explicit null -> "None",
    # ["PCB"] -> "['PCB']" -- the whole document gated
    # out or its pads fell into the anonymous bucket,
    # uncounted, downstream counters silent because
    # nothing was consumed. No JSON non-string coerces to
    # "PCB"/"FOOTPRINT", so malformed can only subtract
    # consumption, never fabricate it: disclosure-only,
    # dirty geometry unchanged. Now, mirroring PL/PM/PN:
    # legal = string verbatim (no strip); None/missing
    # unset ("", uncounted; today's "None" is equally
    # non-PCB/non-FOOTPRINT, geometry unchanged);
    # present-malformed (incl. 0/False) counted once per
    # consumed DOCHEAD record on the dynamic key
    # malformed_check3_doc_type_inputs, fallback "".
    # uuid is read only when doc_type == "FOOTPRINT", so
    # malformed docType pre-empts the uuid read; repeated
    # DOCHEAD count per record, doc state last-wins.
    key = "malformed_check3_doc_type_inputs"
    missing = object()

    def dochead(doc, uuid=missing):
        body = {}
        if doc is not missing:
            body["docType"] = doc
        if uuid is not missing:
            body["uuid"] = uuid
        return ({"type": "DOCHEAD"}, body)

    def line(rid="l1", y=0):
        return ({"type": "LINE", "id": rid},
                {"netName": "NET1", "layerId": 1,
                 "startX": 0, "startY": y, "endX": 10,
                 "endY": y, "width": 1})

    layer = ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"})

    def synth(records):
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def kinds(path, stats):
        return [(e.kind, e.net)
                for e in load_elements(path, stats)]

    def gated(doc):
        return synth([dochead(doc), layer, line()])

    # Legal "PCB" verbatim: LINE consumed, uncounted.
    # Other legal strings verbatim (incl. "" and
    # unstripped " PCB"): document gated out, uncounted,
    # exactly as today.
    stats = _fresh_stats()
    assert kinds(gated("PCB"), stats) == [("LINE", "NET1")]
    assert key not in stats, stats
    for legal in ("FOOTPRINT", "SYMBOL", "DEVICE", "",
                  " PCB", "pcb"):
        stats = _fresh_stats()
        assert kinds(gated(legal), stats) == [], legal
        assert key not in stats, (legal, stats)
    # None/missing unset: "" gated out, uncounted --
    # geometry identical to the legal "" case (today's
    # "None" coercion gated identically).
    for unset in (None, missing):
        stats = _fresh_stats()
        assert kinds(gated(unset), stats) == [], unset
        assert key not in stats, (unset, stats)
    # Present-malformed incl. falsy 0/False/[]: counted
    # once, fallback "" gated out -- geometry identical
    # to the legal "" case, never guessed into PCB.
    for bad in (123, 0, True, False, 1.5, ["PCB"], [],
                {"t": "PCB"}):
        stats = _fresh_stats()
        assert kinds(gated(bad), stats) == [], bad
        assert stats[key] == 1, (bad, stats)
    # Downstream counters stay silent under a malformed
    # gate: malformed layerType/netName/width records in
    # the gated document are never consumed; only the
    # docType itself counts.
    stats = _fresh_stats()
    dirty_line = ({"type": "LINE", "id": "l9"},
                  {"netName": 123, "layerId": 1,
                   "startX": 0, "startY": 0, "endX": 10,
                   "endY": 0, "width": "junk"})
    bad_layer = ({"type": "LAYER", "id": '["LAYER",1]'},
                 {"layerType": 123})
    assert kinds(synth([dochead(123), bad_layer,
                        dirty_line]), stats) == []
    assert stats[key] == 1, stats
    for downstream in ("malformed_check3_layer_type_inputs",
                       "malformed_check3_net_name_inputs",
                       "malformed_line_width_inputs"):
        assert downstream not in stats, (downstream, stats)
    # Duplicates count per consumed DOCHEAD record; doc
    # state is last-wins both ways.
    stats = _fresh_stats()
    assert kinds(synth([dochead(123), dochead(0), layer,
                        line()]), stats) == []
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert kinds(synth([dochead("PCB"), dochead(123),
                        layer, line()]), stats) == []
    assert stats[key] == 1, stats
    # Recovery: a malformed DOCHEAD followed by a legal
    # PCB DOCHEAD recovers consumption for the later
    # document only; the earlier LINE stays gated out.
    stats = _fresh_stats()
    assert kinds(synth([dochead(["PCB"]), layer,
                        line("early", 0), dochead("PCB"),
                        layer, line("late", 50)]),
                 stats) == [("LINE", "NET1")]
    assert stats[key] == 1, stats
    # FOOTPRINT bucket / uuid pre-emption: PAD p1 under
    # the probed DOCHEAD (uuid fp1) at x=0, then an
    # anonymous same-id PAD at x=100, then a PCB
    # component linked to fp1. Legal FOOTPRINT buckets
    # the first pad under fp1 and it wins; malformed
    # docType never reads uuid, the pad falls into the
    # anonymous bucket and is overwritten by the x=100
    # pad -- geometry identical to the ""/None cases.
    def bucket(doc):
        pad = lambda x: ({"type": "PAD", "id": "p1"},
                         {"centerX": x, "centerY": 50,
                          "layerId": 1, "plated": True,
                          "num": "1",
                          "defaultPad": {"width": 10,
                                         "height": 10,
                                         "padType": "RECT"}})
        return synth([
            dochead(doc, uuid="fp1"), pad(0),
            dochead("SYMBOL"), pad(100),
            dochead("PCB"), layer,
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "c1", "key": "Footprint",
              "value": "fp1"}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "c1", "1",
                                "p1"])},
             {"padNet": "NET2"}),
        ])

    def pad_min_x(path, stats):
        els = load_elements(path, stats)
        assert [(e.kind, e.net) for e in els] == \
            [("PAD", "NET2")], els
        return min(p[0] for p in els[0].points)

    stats = _fresh_stats()
    assert pad_min_x(bucket("FOOTPRINT"), stats) < 10
    assert key not in stats, stats
    stats = _fresh_stats()
    anon = _geometry_signature(bucket(""), stats)
    assert key not in stats, stats
    assert pad_min_x(bucket(""), _fresh_stats()) > 90
    for unset in (None, missing):
        stats = _fresh_stats()
        assert _geometry_signature(bucket(unset),
                                   stats) == anon, unset
        assert key not in stats, (unset, stats)
    for bad in (123, 0, False, ["FOOTPRINT"]):
        stats = _fresh_stats()
        assert _geometry_signature(bucket(bad),
                                   stats) == anon, bad
        assert stats[key] == 1, (bad, stats)
    # Real fixture: 7 DOCHEAD (2 SYMBOL, 2 FOOTPRINT,
    # 2 DEVICE, 1 PCB), all legal. Mutating every
    # docType to 123 counts 7; geometry identical to the
    # "" fallback mutation and to the None mutation
    # (None uncounted).
    def mutate_types(value):
        hits = 0
        out = []
        for line_ in _read_lines():
            head, body = _split(line_)
            if head.get("type") == "DOCHEAD":
                body = dict(body, docType=value)
                line_ = _join(head, body)
                hits += 1
            out.append(line_)
        assert hits == 7, f"fixture DOCHEAD count {hits}"
        return out

    stats = _fresh_stats()
    dirty = _geometry_signature(_write_tmp(mutate_types(123)),
                                stats)
    assert stats[key] == 7, stats
    assert dirty == _geometry_signature(
        _write_tmp(mutate_types(""))), dirty
    stats = _fresh_stats()
    assert _geometry_signature(_write_tmp(mutate_types(None)),
                               stats) == dirty
    assert key not in stats, stats
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth([dochead(123), dochead(0),
                                layer, line()])))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_types(123))))
    assert out[key] == 7, out


def test_malformed_check3_pad_type_counted_not_guessed():
    # Round PP (queue H step 35): PAD defaultPad.padType
    # is the outline class -- _PadDef.shape is upper-
    # compared to RECT/ELLIPSE/ROUND in _pad_is_copper_free
    # and _pad_element; anything else takes the
    # conservative no-guess outline (pad element not
    # built). The old str(default_pad.get("padType", ""))
    # coerced silently (no or): 123 -> "123", explicit
    # null -> "None", ["RECT"] -> "['RECT']" -- the pad
    # silently lost its declared outline class, uncounted.
    # No JSON non-string coerces (after upper) to
    # RECT/ELLIPSE/ROUND, so malformed can only subtract
    # the outline class, never fabricate one:
    # disclosure-only, dirty geometry unchanged. Now,
    # mirroring PL/PM/PN/PO: legal = string verbatim (no
    # strip; existing upper-compare unchanged);
    # None/missing unset ("", uncounted; today's "None"
    # is equally non-special, geometry unchanged);
    # present-malformed (incl. 0/False) counted once per
    # consumed PAD record on the dynamic key
    # malformed_check3_pad_type_inputs, fallback "".
    # Empty primitive-id PADs skip before the read and a
    # non-dict defaultPad is replaced by {}: neither
    # counts. PADs are consumed in every doc type
    # (bucket choice does not gate the read).
    key = "malformed_check3_pad_type_inputs"
    missing = object()

    def board(pad_type=missing, doc="FOOTPRINT", pid="p1",
              default_pad=missing, extra_pads=()):
        if default_pad is missing:
            default_pad = {"width": 10, "height": 10}
            if pad_type is not missing:
                default_pad["padType"] = pad_type
        pad = ({"type": "PAD", "id": pid},
               {"centerX": 0, "centerY": 50, "layerId": 1,
                "plated": True, "num": "1",
                "defaultPad": default_pad})
        records = [
            ({"type": "DOCHEAD"},
             {"docType": doc, "uuid": "fp1"}),
            pad,
            *extra_pads,
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "c1", "key": "Footprint",
              "value": "fp1"}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "c1", "1",
                                "p1"])},
             {"padNet": "NET2"}),
        ]
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def signature(path, stats=None):
        return _geometry_signature(path, stats)

    # Legal strings verbatim: RECT (incl. lowercase via
    # the existing upper-compare) builds a Polygon,
    # ELLIPSE/ROUND a Circle, all uncounted.
    for legal in ("RECT", "rect", "Rect"):
        stats = _fresh_stats()
        els = load_elements(board(legal), stats)
        assert [(type(e).__name__, e.kind, e.net)
                for e in els] == \
            [("Polygon", "PAD", "NET2")], legal
        assert key not in stats, (legal, stats)
    for legal in ("ELLIPSE", "ellipse", "ROUND", "round"):
        stats = _fresh_stats()
        els = load_elements(board(legal), stats)
        assert [(type(e).__name__, e.kind, e.net)
                for e in els] == \
            [("Circle", "PAD", "NET2")], legal
        assert key not in stats, (legal, stats)
    # Other legal strings verbatim (incl. "" and
    # unstripped " RECT"): non-special outline, pad
    # element not built, uncounted -- exactly as today.
    stats = _fresh_stats()
    empty = signature(board(""), stats)
    assert empty == [], empty
    assert key not in stats, stats
    for legal in ("NGON", " RECT", "RECT ", "SLOT"):
        stats = _fresh_stats()
        assert signature(board(legal), stats) == empty, legal
        assert key not in stats, (legal, stats)
    # None/missing unset: "" non-special, uncounted --
    # geometry identical to the legal "" case (today's
    # "None" coercion was equally non-special).
    for unset in (None, missing):
        stats = _fresh_stats()
        assert signature(board(unset), stats) == empty, unset
        assert key not in stats, (unset, stats)
    # Present-malformed incl. falsy 0/False/[]: counted
    # once, fallback "" -- geometry identical to the
    # legal "" case, never guessed into an outline.
    for bad in (123, 0, True, False, 1.5, ["RECT"], [],
                {"t": "RECT"}):
        stats = _fresh_stats()
        assert signature(board(bad), stats) == empty, bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates count per consumed PAD record (same-id
    # overwrite does not undo consumption); the surviving
    # legal RECT definition still builds its element.
    dup = ({"type": "PAD", "id": "p1"},
           {"centerX": 0, "centerY": 50, "layerId": 1,
            "plated": True, "num": "1",
            "defaultPad": {"width": 10, "height": 10,
                           "padType": "RECT"}})
    stats = _fresh_stats()
    els = load_elements(board(123, extra_pads=[dup]), stats)
    assert [(type(e).__name__, e.kind) for e in els] == \
        [("Polygon", "PAD")], els
    assert stats[key] == 1, stats
    bad_dup = ({"type": "PAD", "id": "p1"},
               {"centerX": 0, "centerY": 50, "layerId": 1,
                "plated": True, "num": "1",
                "defaultPad": {"width": 10, "height": 10,
                               "padType": 0}})
    stats = _fresh_stats()
    assert signature(board(123, extra_pads=[bad_dup]),
                     stats) == empty
    assert stats[key] == 2, stats
    # Skip/pre-emption: an empty primitive-id PAD is
    # skipped before the read, and a non-dict defaultPad
    # (incl. None/missing) is replaced by {} so padType
    # is never read -- neither counts.
    stats = _fresh_stats()
    assert signature(board(123, pid=""), stats) == empty
    assert key not in stats, stats
    for default_pad in ("RECT", 123, None, ["RECT"]):
        stats = _fresh_stats()
        assert signature(board(default_pad=default_pad),
                         stats) == empty, default_pad
        assert key not in stats, (default_pad, stats)
    # PAD consumption across doc types: bucket choice
    # does not gate the read -- FOOTPRINT pads count, and
    # so do anonymous-bucket pads under SYMBOL/PCB/""
    # doc heads (legal RECT there still resolves via the
    # anonymous bucket, geometry as the FOOTPRINT case).
    rect = signature(board("RECT"), _fresh_stats())
    for doc in ("SYMBOL", "PCB", ""):
        stats = _fresh_stats()
        assert signature(board("RECT", doc=doc),
                         stats) == rect, doc
        assert key not in stats, (doc, stats)
        stats = _fresh_stats()
        assert signature(board(123, doc=doc),
                         stats) == empty, doc
        assert stats[key] == 1, (doc, stats)
    # Real fixture: 4 PAD records, all padType "RECT".
    # Mutating every padType to 123 counts 4; geometry
    # identical to the "" fallback mutation and to the
    # None mutation (None uncounted).
    def mutate_pad_types(value):
        hits = 0
        out = []
        for line_ in _read_lines():
            head, body = _split(line_)
            if head.get("type") == "PAD":
                body = dict(body, defaultPad=dict(
                    body["defaultPad"], padType=value))
                line_ = _join(head, body)
                hits += 1
            out.append(line_)
        assert hits == 4, f"fixture PAD count {hits}"
        return out

    stats = _fresh_stats()
    dirty = signature(_write_tmp(mutate_pad_types(123)),
                      stats)
    assert stats[key] == 4, stats
    assert dirty == signature(
        _write_tmp(mutate_pad_types(""))), dirty
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_pad_types(None)),
                     stats) == dirty
    assert key not in stats, stats
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(board(123, extra_pads=[bad_dup])))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_pad_types(123))))
    assert out[key] == 4, out


def test_malformed_check3_attr_key_counted_not_guessed():
    # Round PQ (queue H step 36): ATTR key is the
    # component -> footprint linkage discriminator --
    # strip/lower-compared to footprint/footprintuuid/
    # footprintid in PCB docs only; a hit records value
    # in component_footprints. The old
    # str(body.get("key") or "").strip().lower() coerced
    # silently: 123 -> "123", ["Footprint"] ->
    # "['footprint']", falsy 0/False/[] -> "" via or --
    # never matching, linkage silently dropped, pads
    # falling back to anonymous/global-unique
    # resolution, uncounted. No JSON non-string coerces
    # (after strip/lower) into the three names, so
    # malformed can only subtract the linkage, never
    # fabricate one: disclosure-only, dirty geometry
    # unchanged. Now, mirroring PL/PM/PN/PO/PP: legal =
    # string verbatim (existing strip/lower compare
    # unchanged); None/missing unset ("", uncounted);
    # present-malformed (incl. 0/False/[]) counted once
    # per consumed ATTR record on the dynamic key
    # malformed_check3_attr_key_inputs, fallback "".
    # ATTR is consumed only in PCB docs; parentId is
    # read first but does not gate the key read, while
    # value is read only on parent+key match, so a
    # malformed key pre-empts the value read.
    key = "malformed_check3_attr_key_inputs"
    missing = object()

    def attr(attr_key=missing, parent="c1", value="fp1"):
        body = {}
        if parent is not missing:
            body["parentId"] = parent
        if attr_key is not missing:
            body["key"] = attr_key
        if value is not missing:
            body["value"] = value
        return ({"type": "ATTR"}, body)

    def board(attrs, pre_attrs=()):
        # fp1/fp2 both define pad p1 at different
        # geometry: without the ATTR linkage the pad id
        # is ambiguous across footprints and no element
        # is built, so linkage is directly observable.
        records = []
        for uuid, cy in (("fp1", 50), ("fp2", -50)):
            records += [
                ({"type": "DOCHEAD"},
                 {"docType": "FOOTPRINT", "uuid": uuid}),
                ({"type": "PAD", "id": "p1"},
                 {"centerX": 0, "centerY": cy, "layerId": 1,
                  "plated": True, "num": "1",
                  "defaultPad": {"width": 10, "height": 10,
                                 "padType": "RECT"}}),
            ]
        records += list(pre_attrs)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
            *attrs,
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "c1", "1",
                                "p1"])},
             {"padNet": "NET2"}),
        ]
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def signature(path, stats=None):
        return _geometry_signature(path, stats)

    # Legal strings verbatim: the three names, any case
    # and surrounding whitespace (existing strip/lower
    # compare), link c1 -> fp1 and build its pad.
    stats = _fresh_stats()
    linked = signature(board([attr("Footprint")]), stats)
    assert len(linked) == 1 and "NET2" in linked[0], linked
    assert key not in stats, stats
    for legal in ("footprint", "FOOTPRINT", " Footprint ",
                  "FootprintUUID", "footprintuuid",
                  " FootPrintId\t"):
        stats = _fresh_stats()
        assert signature(board([attr(legal)]),
                         stats) == linked, legal
        assert key not in stats, (legal, stats)
    # Other legal strings verbatim: no linkage, pad id
    # ambiguous, no element, uncounted -- as today.
    stats = _fresh_stats()
    empty = signature(board([attr("")]), stats)
    assert empty == [], empty
    assert key not in stats, stats
    for legal in ("Symbol", "Designator", "FootprintX",
                  "foot print"):
        stats = _fresh_stats()
        assert signature(board([attr(legal)]),
                         stats) == empty, legal
        assert key not in stats, (legal, stats)
    # None/missing unset: fallback "", uncounted,
    # geometry identical to the legal "" case.
    for unset in (None, missing):
        stats = _fresh_stats()
        assert signature(board([attr(unset)]),
                         stats) == empty, unset
        assert key not in stats, (unset, stats)
    # Present-malformed incl. falsy 0/False/[]: counted
    # once, fallback "" -- geometry identical to the
    # legal "" case, value never read (pre-emption:
    # value "fp1" would link if it were consumed).
    for bad in (123, 0, True, False, 1.5, ["Footprint"],
                [], {"k": "Footprint"}):
        stats = _fresh_stats()
        assert signature(board([attr(bad)]),
                         stats) == empty, bad
        assert stats[key] == 1, (bad, stats)
    # parentId does not gate the key read: empty/missing
    # parent with a malformed key still counts; empty
    # parent with a legal key records no linkage.
    for parent in ("", missing):
        stats = _fresh_stats()
        assert signature(
            board([attr(123, parent=parent)]),
            stats) == empty, parent
        assert stats[key] == 1, (parent, stats)
        stats = _fresh_stats()
        assert signature(
            board([attr("Footprint", parent=parent)]),
            stats) == empty, parent
        assert key not in stats, (parent, stats)
    # Legal key but empty/missing value: no linkage
    # recorded, uncounted (value site unchanged).
    for value in ("", missing):
        stats = _fresh_stats()
        assert signature(
            board([attr("Footprint", value=value)]),
            stats) == empty, value
        assert key not in stats, (value, stats)
    # Duplicates count per consumed record; linkage is
    # last-wins and a malformed record does not undo an
    # existing linkage.
    stats = _fresh_stats()
    assert signature(board([attr(123), attr("Footprint")]),
                     stats) == linked
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert signature(board([attr("Footprint"), attr(123)]),
                     stats) == linked
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert signature(board([attr(123), attr(0)]),
                     stats) == empty
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    fp2 = signature(board([attr("Footprint", value="fp2")]),
                    stats)
    assert fp2 != linked and len(fp2) == 1, fp2
    assert key not in stats, stats
    stats = _fresh_stats()
    assert signature(
        board([attr("Footprint"),
               attr("Footprint", value="fp2")]),
        stats) == fp2
    assert key not in stats, stats
    # Doc-type gating: ATTR records under FOOTPRINT /
    # SYMBOL heads are never consumed -- a malformed key
    # there never counts and records no linkage.
    for doc in ("FOOTPRINT", "SYMBOL", ""):
        pre = [({"type": "DOCHEAD"}, {"docType": doc}),
               attr(123)]
        stats = _fresh_stats()
        assert signature(board([attr("")], pre_attrs=pre),
                         stats) == empty, doc
        assert key not in stats, (doc, stats)
        stats = _fresh_stats()
        assert signature(
            board([attr("Footprint")], pre_attrs=pre),
            stats) == linked, doc
        assert key not in stats, (doc, stats)
    # Real fixture: 29 ATTR records, only the 7 in the
    # PCB doc are consumed (2 of them Footprint linkage,
    # all keys legal strings). Mutating every ATTR key
    # to 123 counts exactly 7; geometry identical to
    # the "" fallback mutation and to the None mutation
    # (None uncounted).
    def mutate_attr_keys(value):
        hits = 0
        out = []
        for line_ in _read_lines():
            head, body = _split(line_)
            if head.get("type") == "ATTR":
                body = dict(body, key=value)
                line_ = _join(head, body)
                hits += 1
            out.append(line_)
        assert hits == 29, f"fixture ATTR count {hits}"
        return out

    stats = _fresh_stats()
    dirty = signature(_write_tmp(mutate_attr_keys(123)),
                      stats)
    assert stats[key] == 7, stats
    assert dirty == signature(
        _write_tmp(mutate_attr_keys(""))), dirty
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_attr_keys(None)),
                     stats) == dirty
    assert key not in stats, stats
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(board([attr(123), attr(0)])))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_attr_keys(123))))
    assert out[key] == 7, out


def test_malformed_check3_pad_plated_counted_not_guessed():
    # Round PT (queue H step 39): PAD plated gates all
    # pad copper -- _pad_element returns None for an
    # unplated pad (single-layer too), and a plated
    # MULTI (12) pad spans every copper layer via
    # _pad_copper_layers. The old
    # bool(body.get("plated", True)) coerced silently:
    # truthy malformed "false"/"0"/[False]/1 fabricated
    # a plated through-hole, falsy malformed 0/""/[] and
    # explicit null silently un-plated it (copper
    # deleted), while missing defaulted plated -- three
    # unset-ish forms, three silent outcomes. Now only
    # JSON booleans are legal, verbatim (explicit False
    # is the sole un-plating form, e.g. mounting holes);
    # None/missing are both unset -> the existing True
    # default, uncounted (module-wide None semantics;
    # null no longer un-plates, a disclosed change);
    # present-malformed counted once per consumed PAD
    # record on the dynamic key
    # malformed_check3_pad_plated_inputs, fallback True.
    # Fallback direction is the spacing-safe side:
    # un-plating deletes copper and can hide shorts,
    # fabricated plating can only add visible findings,
    # and True matches the missing default. Truthy
    # malformed geometry is unchanged (count only);
    # falsy malformed regains its copper. Empty
    # primitive-id PADs skip before the read; PADs are
    # consumed in every doc type (bucket choice does
    # not gate the read); duplicates count per record,
    # last definition wins.
    key = "malformed_check3_pad_plated_inputs"
    missing = object()

    def pad_record(plated=missing, pid="p1", layer=12):
        body = {"centerX": 0, "centerY": 50,
                "layerId": layer, "num": "1",
                "defaultPad": {"width": 10, "height": 10,
                               "padType": "RECT"}}
        if plated is not missing:
            body["plated"] = plated
        return ({"type": "PAD", "id": pid}, body)

    def board(plated=missing, doc="FOOTPRINT", pid="p1",
              layer=12, extra_pads=()):
        records = [
            ({"type": "DOCHEAD"},
             {"docType": doc, "uuid": "fp1"}),
            pad_record(plated, pid=pid, layer=layer),
            *extra_pads,
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            ({"type": "LAYER", "id": '["LAYER",2]'},
             {"layerType": "BOTTOM"}),
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
            ({"type": "ATTR"},
             {"parentId": "c1", "key": "Footprint",
              "value": "fp1"}),
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "c1", "1",
                                "p1"])},
             {"padNet": "NET2"}),
        ]
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def signature(path, stats=None):
        return _geometry_signature(path, stats)

    # Legal booleans verbatim: True on MULTI spans both
    # copper layers, on layer 1 stays on layer 1; False
    # builds no element at either layer. Uncounted.
    stats = _fresh_stats()
    els = load_elements(board(True), stats)
    assert [(e.kind, e.layer, tuple(e.layers))
            for e in els] == [("PAD", 12, (1, 2))], els
    assert key not in stats, stats
    plated_sig = signature(board(True), _fresh_stats())
    stats = _fresh_stats()
    els = load_elements(board(True, layer=1), stats)
    assert [(e.kind, e.layer, tuple(e.layers))
            for e in els] == [("PAD", 1, (1,))], els
    assert key not in stats, stats
    for layer in (12, 1):
        stats = _fresh_stats()
        assert signature(board(False, layer=layer),
                         stats) == [], layer
        assert key not in stats, (layer, stats)
    # None/missing unset: True default, uncounted --
    # geometry identical to legal True (null previously
    # un-plated; that silent outcome is gone).
    for unset in (None, missing):
        stats = _fresh_stats()
        assert signature(board(unset), stats) == \
            plated_sig, unset
        assert key not in stats, (unset, stats)
    # Present-malformed, truthy and falsy alike: counted
    # once, fallback True -- geometry identical to
    # legal True, never guessed from the value's
    # truthiness ("false"/0 do not un-plate).
    for bad in ("false", "true", "0", "", 0, 1, 0.0, 1.5,
                [False], [], {"p": False}, {}):
        stats = _fresh_stats()
        assert signature(board(bad), stats) == \
            plated_sig, bad
        assert stats[key] == 1, (bad, stats)
    # Duplicates count per consumed PAD record; the
    # surviving (last) definition decides geometry, and
    # a malformed record neither un-plates a legal True
    # nor plates over a legal False that follows it.
    stats = _fresh_stats()
    assert signature(
        board("false", extra_pads=[pad_record(False)]),
        stats) == []
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert signature(
        board(False, extra_pads=[pad_record(0)]),
        stats) == plated_sig
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert signature(
        board(0, extra_pads=[pad_record("")]),
        stats) == plated_sig
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert signature(
        board(True, extra_pads=[pad_record(False)]),
        stats) == []
    assert key not in stats, stats
    stats = _fresh_stats()
    assert signature(
        board(False, extra_pads=[pad_record(True)]),
        stats) == plated_sig
    assert key not in stats, stats
    # Skip: an empty primitive-id PAD is skipped before
    # the read -- malformed plated there never counts.
    stats = _fresh_stats()
    assert signature(board("false", pid=""), stats) == []
    assert key not in stats, stats
    # PAD consumption across doc types: bucket choice
    # does not gate the read -- anonymous-bucket pads
    # under SYMBOL/PCB/"" heads count and resolve with
    # the same geometry as the FOOTPRINT case.
    for doc in ("SYMBOL", "PCB", ""):
        stats = _fresh_stats()
        assert signature(board(True, doc=doc),
                         stats) == plated_sig, doc
        assert key not in stats, (doc, stats)
        stats = _fresh_stats()
        assert signature(board(0, doc=doc),
                         stats) == plated_sig, doc
        assert stats[key] == 1, (doc, stats)
    # Real fixture: 4 PAD records, all plated True on
    # layer 1. Mutating every plated to 123 counts 4
    # with geometry identical to the clean fixture
    # (fallback True) and to the None mutation (None
    # uncounted); the False mutation really does remove
    # the pad copper.
    def mutate_plated(value):
        hits = 0
        out = []
        for line_ in _read_lines():
            head, body = _split(line_)
            if head.get("type") == "PAD":
                body = dict(body, plated=value)
                line_ = _join(head, body)
                hits += 1
            out.append(line_)
        assert hits == 4, f"fixture PAD count {hits}"
        return out

    clean = signature(FIXTURE, _fresh_stats())
    stats = _fresh_stats()
    dirty = signature(_write_tmp(mutate_plated(123)),
                      stats)
    assert stats[key] == 4, stats
    assert dirty == clean, dirty
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_plated(None)),
                     stats) == clean
    assert key not in stats, stats
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_plated(0)),
                     stats) == clean
    assert stats[key] == 4, stats
    assert signature(_write_tmp(mutate_plated(False)),
                     _fresh_stats()) != clean
    # cli dynamic key nonzero only, no double count (cli
    # loads the file twice but passes stats once); clean
    # fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(board(0, extra_pads=[
        pad_record("false")])))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_plated(123))))
    assert out[key] == 4, out


def test_malformed_check3_doc_uuid_counted_not_guessed():
    # Round PU (queue H step 40): DOCHEAD FOOTPRINT uuid
    # is the bucket key for that document's PAD
    # definitions and the join target of the PCB ATTR
    # Footprint value. The old
    # str(body.get("uuid") or "") coerced silently:
    # truthy malformed 123/["fp1"] filed pads under
    # "123"/"['fp1']", a bucket no legal ATTR value
    # names (unless the exporter also wrote that literal
    # string, fabricating the join and disambiguating a
    # duplicate pad id); a globally unique pad id was
    # still rescued by the global-unique fallback, an
    # ambiguous one silently lost its copper. Falsy
    # malformed 0/False/[] and null/missing collapsed
    # to the anonymous "" bucket, equally silent. Now,
    # mirroring PL-PS: legal = string verbatim (no
    # strip; "" is the legal anonymous bucket);
    # None/missing unset -> "", uncounted;
    # present-malformed (incl. 0/False) counted once
    # per consumed FOOTPRINT DOCHEAD record on the
    # dynamic key malformed_check3_doc_uuid_inputs,
    # fallback "" anonymous, never guessed from
    # truthiness/coercion. Fallback direction: a unique
    # anonymous pad resolves globally exactly as the
    # coerced bucket did (geometry unchanged, count
    # only), but distinct malformed values (and
    # malformed vs unset/"") now merge into one
    # anonymous bucket, last same-id definition wins,
    # so a pad previously lost to two-bucket ambiguity
    # can regain its copper -- visible findings over
    # hidden shorts, the PT spacing-safe side. The
    # fabricated literal join (uuid 123 vs ATTR "123")
    # is dismantled: under ambiguity that pad no
    # longer disambiguates. uuid is read only on
    # FOOTPRINT heads (PO counts malformed docType);
    # duplicate DOCHEAD count per record, doc state
    # last-wins, pads filed under earlier heads keep
    # their bucket.
    key = "malformed_check3_doc_uuid_inputs"
    missing = object()

    def head(doc="FOOTPRINT", uuid=missing):
        body = {"docType": doc}
        if uuid is not missing:
            body["uuid"] = uuid
        return ({"type": "DOCHEAD"}, body)

    def pad(x, pid="p1"):
        return ({"type": "PAD", "id": pid},
                {"centerX": x, "centerY": 50, "layerId": 1,
                 "plated": True, "num": "1",
                 "defaultPad": {"width": 10, "height": 10,
                                "padType": "RECT"}})

    def pcb(attr="fp1"):
        records = [
            head("PCB"),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
        ]
        if attr is not None:
            records.append(
                ({"type": "ATTR"},
                 {"parentId": "c1", "key": "Footprint",
                  "value": attr}))
        records.append(
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "c1", "1",
                                "p1"])},
             {"padNet": "NET2"}))
        return records

    def synth(records):
        return _write_tmp([_join(h, b) for h, b in records])

    def signature(path, stats=None):
        return _geometry_signature(path, stats)

    def min_x(records, stats):
        els = load_elements(synth(records), stats)
        assert [(e.kind, e.net) for e in els] == \
            [("PAD", "NET2")], els
        return min(p[0] for p in els[0].points)

    def unique(uuid, attr="fp1"):
        return [head(uuid=uuid), pad(0)] + pcb(attr)

    def ambig(uuid, attr="fp1"):
        # Probed footprint pad p1 at x=0 plus a legal
        # fp2 footprint pad p1 at x=100: only a bucket
        # hit on the ATTR value disambiguates.
        return [head(uuid=uuid), pad(0),
                head(uuid="fp2"), pad(100)] + pcb(attr)

    # Legal string verbatim: fp1 disambiguates under
    # ambiguity; "" is the legal anonymous bucket
    # (unique resolves globally, ambiguous does not);
    # unstripped " fp1 " never hits the stripped ATTR
    # value. All uncounted.
    stats = _fresh_stats()
    assert min_x(ambig("fp1"), stats) < 10
    assert key not in stats, stats
    legal_sig = signature(synth(unique("fp1")),
                          _fresh_stats())
    stats = _fresh_stats()
    assert signature(synth(unique("")), stats) == legal_sig
    assert key not in stats, stats
    stats = _fresh_stats()
    anon = signature(synth(ambig("")), stats)
    assert anon == [], anon
    assert key not in stats, stats
    stats = _fresh_stats()
    assert signature(synth(ambig(" fp1 ")), stats) == anon
    assert key not in stats, stats
    # None/missing unset: "" anonymous, uncounted --
    # geometry identical to the legal "" case in both
    # the unique (resolves) and ambiguous (dropped)
    # boards.
    for unset in (None, missing):
        stats = _fresh_stats()
        assert signature(synth(unique(unset)),
                         stats) == legal_sig, unset
        assert key not in stats, (unset, stats)
        stats = _fresh_stats()
        assert signature(synth(ambig(unset)),
                         stats) == anon, unset
        assert key not in stats, (unset, stats)
    # Present-malformed, truthy and falsy alike:
    # counted once, fallback "" -- unique geometry
    # identical to legal (global-unique rescue, as
    # today), ambiguous geometry identical to the
    # anonymous case, never coerced into a named
    # bucket.
    for bad in (123, ["fp1"], True, 1.5, {"u": "fp1"},
                0, False, [], {}):
        stats = _fresh_stats()
        assert signature(synth(unique(bad)),
                         stats) == legal_sig, bad
        assert stats[key] == 1, (bad, stats)
        stats = _fresh_stats()
        assert signature(synth(ambig(bad)),
                         stats) == anon, bad
        assert stats[key] == 1, (bad, stats)
    # Fabricated literal join dismantled: uuid 123 with
    # ATTR "123" (and ["fp1"] with "['fp1']") used to
    # hit the coerced bucket and disambiguate; now the
    # anonymous fallback misses and ambiguity drops
    # the pad, counted.
    for bad, attr in ((123, "123"), (["fp1"], "['fp1']")):
        stats = _fresh_stats()
        assert signature(synth(ambig(bad, attr)),
                         stats) == anon, (bad, attr)
        assert stats[key] == 1, (bad, stats)
    # Merge collisions add geometry back: distinct
    # malformed values, and malformed vs unset/"", now
    # share the anonymous bucket, so the last same-id
    # definition is globally unique and resolves
    # (previously two buckets, ambiguous, dropped).
    # Same malformed twice already merged today; the
    # geometry is unchanged and now counted per head.
    for first, second, count in ((123, 456, 2),
                                 (123, None, 1),
                                 (123, "", 1),
                                 (None, 123, 1),
                                 (123, 123, 2)):
        stats = _fresh_stats()
        records = [head(uuid=first), pad(0),
                   head(uuid=second), pad(100)] + pcb("fp1")
        assert min_x(records, stats) > 90, (first, second)
        assert stats[key] == count, (first, second, stats)
    # Duplicates: pads filed under an earlier head keep
    # their bucket -- a later malformed head does not
    # revoke a legal fp1 bucket, and a later legal
    # head disambiguates over an earlier anonymous
    # pad. Doc state is last-wins for pads after
    # consecutive heads, and a malformed FOOTPRINT head
    # counts even with no pads under it.
    stats = _fresh_stats()
    assert min_x([head(uuid="fp1"), pad(0),
                  head(uuid=123), pad(100)] + pcb("fp1"),
                 stats) < 10
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert min_x([head(uuid=123), pad(0),
                  head(uuid="fp1"), pad(100)] + pcb("fp1"),
                 stats) > 90
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert signature(synth([head(uuid="fp1"),
                            head(uuid=123), pad(0),
                            head(uuid="fp2"), pad(100)]
                           + pcb("fp1")), stats) == anon
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert min_x([head(uuid=123), head(uuid="fp1"),
                  pad(0), head(uuid="fp2"), pad(100)]
                 + pcb("fp1"), stats) < 10
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    assert signature(synth([head(uuid=123),
                            head(uuid=0)] + pcb("fp1")),
                     stats) == []
    assert stats[key] == 2, stats
    # Gating: uuid is read only on FOOTPRINT heads.
    # SYMBOL/DEVICE/""/PCB heads file pads unqualified
    # (resolving here) and never count the malformed
    # uuid; a malformed docType counts on the PO key
    # only; unset docType counts neither.
    for doc in ("SYMBOL", "DEVICE", "", "PCB"):
        stats = _fresh_stats()
        assert min_x([head(doc, 123), pad(0)] + pcb("fp1"),
                     stats) < 10, doc
        assert key not in stats, (doc, stats)
    stats = _fresh_stats()
    assert min_x([head(123, 123), pad(0)] + pcb("fp1"),
                 stats) < 10
    assert stats["malformed_check3_doc_type_inputs"] == 1
    assert key not in stats, stats
    for doc in (None, missing):
        body = {"uuid": 123}
        if doc is not missing:
            body["docType"] = doc
        stats = _fresh_stats()
        assert min_x([({"type": "DOCHEAD"}, body), pad(0)]
                     + pcb("fp1"), stats) < 10, doc
        assert key not in stats, (doc, stats)
        assert "malformed_check3_doc_type_inputs" \
            not in stats, (doc, stats)
    # Real fixture: 7 DOCHEAD (2 FOOTPRINT), every uuid
    # a string; the 4 pad ids are globally unique.
    # Mutating both FOOTPRINT uuids to 123 counts
    # exactly 2 with geometry identical to clean (the
    # merged anonymous bucket still resolves every pad
    # globally); None is uncounted with the same
    # geometry; 0 counts 2; distinct malformed values
    # count 2 and merge; mutating all 7 DOCHEAD uuids
    # still counts exactly 2 (only FOOTPRINT heads
    # read uuid).
    def mutate_uuids(value, footprint_only=True):
        hits = 0
        out = []
        for line_ in _read_lines():
            h, b = _split(line_)
            if h.get("type") == "DOCHEAD" and (
                    not footprint_only
                    or b.get("docType") == "FOOTPRINT"):
                b = dict(b, uuid=value)
                line_ = _join(h, b)
                hits += 1
            out.append(line_)
        assert hits == (2 if footprint_only else 7), hits
        return out

    clean = signature(FIXTURE, _fresh_stats())
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_uuids(123)),
                     stats) == clean
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_uuids(None)),
                     stats) == clean
    assert key not in stats, stats
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_uuids(0)),
                     stats) == clean
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    assert signature(_write_tmp(mutate_uuids(
        123, footprint_only=False)), stats) == clean
    assert stats[key] == 2, stats
    distinct = []
    seen = 0
    for line_ in _read_lines():
        h, b = _split(line_)
        if h.get("type") == "DOCHEAD" and \
                b.get("docType") == "FOOTPRINT":
            seen += 1
            b = dict(b, uuid=100 + seen)
            line_ = _join(h, b)
        distinct.append(line_)
    assert seen == 2, seen
    stats = _fresh_stats()
    assert signature(_write_tmp(distinct), stats) == clean
    assert stats[key] == 2, stats
    # cli dynamic key nonzero only, no double count
    # (cli loads the file twice but passes stats
    # once); clean fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(synth([head(uuid=123),
                                head(uuid=0)] + pcb("fp1"))))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_uuids(123))))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_uuids(
        123, footprint_only=False))))
    assert out[key] == 2, out


def test_malformed_check3_attr_value_counted_not_guessed():
    # Round PV (queue H step 41): PCB ATTR
    # Footprint value is the link target of the
    # footprint join PU just pinned on the bucket side
    # (component_footprints[parent] -> FOOTPRINT uuid
    # bucket; _resolve_pad_link resolves within that
    # bucket). The old
    # str(body.get("value") or "").strip() coerced
    # silently: truthy malformed 123 coerced to "123",
    # fabricating a join to a legal string uuid bucket
    # literally named "123"; ["fp1"] coerced to
    # "['fp1']", never hit, link silently never formed;
    # truthy malformed also overwrote an existing legal
    # link with junk; falsy malformed 0/False/[] and
    # null/missing collapsed to "" via or (no link
    # stored, existing preserved). Now, mirroring
    # PL-PS: legal = string verbatim (caller strip
    # unchanged, " fp1 " still hits; stripped
    # empty/whitespace no link, uncounted);
    # None/missing unset -> "", uncounted (PL-PQ
    # None-unset; fixture ATTR values are all strings);
    # present-malformed (incl. 0/False/[]) counted once
    # per consumed gated ATTR record on the dynamic key
    # malformed_check3_attr_value_inputs, fallback "",
    # never guessed. Fallback "" = no link stored and
    # existing link preserved (if value: skips). The
    # read is gated by doc_type == "PCB", truthy
    # parentId, and PQ-strict footprint key hit; a
    # malformed value under a non-footprint key or
    # empty/missing parent is never read and must not
    # count; malformed key pre-empts the value read.
    # Duplicates count per record, last nonempty legal
    # value wins. Dismantling the fabricated "123" join
    # can drop ambiguous pads (the same disclosed cost
    # as PU); unique pads still resolve globally, and
    # preserving an existing link against a malformed
    # record restores copper today's truthy overwrite
    # can drop.
    key = "malformed_check3_attr_value_inputs"
    missing = object()

    def attr(value=missing, attr_key="Footprint",
             parent="c1"):
        body = {}
        if parent is not missing:
            body["parentId"] = parent
        if attr_key is not missing:
            body["key"] = attr_key
        if value is not missing:
            body["value"] = value
        return ({"type": "ATTR"}, body)

    def board(attrs, pre_attrs=(),
              buckets=(("fp1", 0), ("fp2", 100))):
        # Two footprints both define pad p1 at different
        # geometry: only a bucket hit from the ATTR value
        # disambiguates; without a link the pad id is
        # ambiguous and dropped (or, with one bucket,
        # rescued globally).
        records = []
        for uuid, cx in buckets:
            records += [
                ({"type": "DOCHEAD"},
                 {"docType": "FOOTPRINT", "uuid": uuid}),
                ({"type": "PAD", "id": "p1"},
                 {"centerX": cx, "centerY": 50, "layerId": 1,
                  "plated": True, "num": "1",
                  "defaultPad": {"width": 10, "height": 10,
                                 "padType": "RECT"}}),
            ]
        records += list(pre_attrs)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0}),
            *attrs,
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", "c1", "1",
                                "p1"])},
             {"padNet": "NET2"}),
        ]
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def signature(path, stats=None):
        return _geometry_signature(path, stats)

    def xs(path, stats=None):
        st = _fresh_stats() if stats is None else stats
        els = load_elements(path, st)
        assert all(e.kind == "PAD" and e.net == "NET2"
                   for e in els), els
        return [min(p[0] for p in e.points)
                for e in els], st

    unique_buckets = (("fp1", 0),)
    unique_ref = signature(board([attr("fp1")],
                                 buckets=unique_buckets),
                           _fresh_stats())
    assert len(unique_ref) == 1 and "PAD" in unique_ref[0], \
        unique_ref
    # Legal strings verbatim with existing strip
    # unchanged: "fp1", padded/tabbed " fp1 " all link
    # fp1 (min_x -5); "fp2" links fp2 (min_x 95); all
    # three footprint key names gate the same read.
    for legal in ("fp1", " fp1 ", "\tfp1\n"):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(legal)]), stats)
        assert geom and geom[0] < 10, (legal, geom)
        assert key not in stats, (legal, stats)
    for legal_key in ("footprint", "FootprintUUID",
                      " FootPrintId\t"):
        stats = _fresh_stats()
        geom, _ = xs(board([attr("fp1", attr_key=legal_key)]),
                     stats)
        assert geom and geom[0] < 10, (legal_key, geom)
        assert key not in stats, (legal_key, stats)
    stats = _fresh_stats()
    geom, _ = xs(board([attr("fp2")]), stats)
    assert geom and geom[0] > 90, geom
    assert key not in stats, stats
    # Legal empty/whitespace strings: strip yields "",
    # no link stored (ambiguous drops), uncounted.
    for legal in ("", "   ", "\t\n"):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(legal)]), stats)
        assert geom == [], (legal, geom)
        assert key not in stats, (legal, stats)
    # None/missing unset: no link, uncounted --
    # geometry identical to legal "" in both the
    # ambiguous (dropped) and unique (global rescue)
    # boards.
    legal_empty_unique = signature(board([attr("")],
                                         buckets=unique_buckets),
                                   _fresh_stats())
    for unset in (None, missing):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(unset)]), stats)
        assert geom == [], (unset, geom)
        assert key not in stats, (unset, stats)
        stats = _fresh_stats()
        assert signature(
            board([attr(unset)], buckets=unique_buckets),
            stats) == legal_empty_unique, unset
        assert key not in stats, (unset, stats)
    # Present-malformed, truthy and falsy alike:
    # counted once, fallback "" -- no link (ambiguous
    # drops, identical to legal ""/unset), unique
    # board rescued globally (identical to legal),
    # never coerced into a named bucket.
    for bad in (123, ["fp1"], True, 1.5, {"v": "fp1"},
                0, False, [], {}):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(bad)]), stats)
        assert geom == [], (bad, geom)
        assert stats[key] == 1, (bad, stats)
        stats = _fresh_stats()
        assert signature(
            board([attr(bad)], buckets=unique_buckets),
            stats) == unique_ref, bad
        assert stats[key] == 1, (bad, stats)
    # Fabricated literal join dismantled: a legal
    # string uuid "123" (or "['fp1']") is a real
    # bucket and a legal string value still joins it,
    # but the coerced int 123 / list ["fp1"] now
    # falls back "" (no link) and under ambiguity
    # misses, counted.
    for bad, literal in ((123, "123"),
                         (["fp1"], "['fp1']")):
        buckets = ((literal, 0), ("fp2", 100))
        stats = _fresh_stats()
        geom, _ = xs(board([attr(literal)], buckets=buckets),
                     stats)
        assert geom and geom[0] < 10, (literal, geom)
        assert key not in stats, (literal, stats)
        stats = _fresh_stats()
        geom, _ = xs(board([attr(bad)], buckets=buckets),
                     stats)
        assert geom == [], (bad, geom)
        assert stats[key] == 1, (bad, stats)
    # Existing link preserved: a later malformed record
    # (truthy or falsy) is counted but never overwrites
    # the link with junk or "", so fp1 still resolves;
    # a later unset/legal-empty string is skipped and
    # uncounted. (Before the fix truthy malformed
    # overwrote fp1 and dropped the pad.)
    for bad in (123, ["fp2"], 0, False, [], {"v": "fp2"}):
        stats = _fresh_stats()
        geom, _ = xs(board([attr("fp1"), attr(bad)]),
                     stats)
        assert geom and geom[0] < 10, (bad, geom)
        assert stats[key] == 1, (bad, stats)
    for unset in (None, missing, "", "   "):
        stats = _fresh_stats()
        geom, _ = xs(board([attr("fp1"), attr(unset)]),
                     stats)
        assert geom and geom[0] < 10, (unset, geom)
        assert key not in stats, (unset, stats)
    # Duplicates count per consumed gated record;
    # last nonempty legal value wins; malformed before
    # a legal record still counts and the later legal
    # record forms (or replaces) the link.
    stats = _fresh_stats()
    geom, _ = xs(board([attr("fp1"), attr("fp2")]), stats)
    assert geom and geom[0] > 90, geom
    assert key not in stats, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr("fp2"), attr("fp1")]), stats)
    assert geom and geom[0] < 10, geom
    assert key not in stats, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123), attr("fp1")]), stats)
    assert geom and geom[0] < 10, geom
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr("fp1"), attr(123),
                        attr("fp2")]), stats)
    assert geom and geom[0] > 90, geom
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123), attr(0)]), stats)
    assert geom == [], geom
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr("fp1"), attr(123),
                        attr(0), attr("fp2")]), stats)
    assert geom and geom[0] > 90, geom
    assert stats[key] == 2, stats
    # Gating: non-footprint key, empty/missing parent,
    # and non-PCB documents never read value, so a
    # malformed value there never counts and records
    # no link; a legal value under those gates also
    # never links. Whitespace/case legal key still
    # gates the read; malformed key pre-empts it (PQ
    # counts the key, PV counts nothing). A truthy
    # non-empty parent still gates the read even if
    # no such component exists.
    for non_key in ("Symbol", "Designator",
                    "FootprintX", "foot print", ""):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(123, attr_key=non_key)]),
                     stats)
        assert geom == [], (non_key, geom)
        assert key not in stats, (non_key, stats)
        stats = _fresh_stats()
        geom, _ = xs(board([attr("fp1", attr_key=non_key)]),
                     stats)
        assert geom == [], (non_key, geom)
        assert key not in stats, (non_key, stats)
    for parent in ("", missing):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(123, parent=parent)]), stats)
        assert geom == [], (parent, geom)
        assert key not in stats, (parent, stats)
        stats = _fresh_stats()
        geom, _ = xs(board([attr("fp1", parent=parent)]),
                     stats)
        assert geom == [], (parent, geom)
        assert key not in stats, (parent, stats)
    for doc in ("FOOTPRINT", "SYMBOL", "DEVICE", ""):
        pre = [({"type": "DOCHEAD"}, {"docType": doc}),
               attr(123), attr("fp1")]
        stats = _fresh_stats()
        geom, _ = xs(board([attr("")], pre_attrs=pre),
                     stats)
        assert geom == [], (doc, geom)
        assert key not in stats, (doc, stats)
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123, attr_key=123)]), stats)
    assert geom == [], geom
    assert stats["malformed_check3_attr_key_inputs"] == 1
    assert key not in stats, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123,
                             attr_key=" Footprint ")]), stats)
    assert geom == [], geom
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123, parent="ghost")]), stats)
    assert geom == [], geom
    assert stats[key] == 1, stats
    # Real fixture: 29 ATTR records, only the 7 in the
    # PCB doc are consumed and only the 2 Footprint
    # keyed ones read value (both legal strings
    # matching FOOTPRINT uuids); the 4 pad ids are
    # globally unique. Mutating all 29 / the 7 PCB / the
    # 2 footprint values to malformed counts exactly 2
    # on the dynamic key with geometry identical to
    # clean; None uncounted with the same geometry;
    # legal "" uncounted.
    def mutate_attr_values(value, scope):
        hits = 0
        doc = None
        out = []
        for line_ in _read_lines():
            h, b = _split(line_)
            if h.get("type") == "DOCHEAD":
                doc = b.get("docType")
            if h.get("type") == "ATTR":
                take = (scope == "all"
                        or (scope == "pcb" and doc == "PCB")
                        or (scope == "footprint"
                            and doc == "PCB"
                            and str(b.get("key") or "")
                            .strip().lower() in (
                                "footprint", "footprintuuid",
                                "footprintid")))
                if take:
                    b = dict(b, value=value)
                    line_ = _join(h, b)
                    hits += 1
            out.append(line_)
        expected = {"all": 29, "pcb": 7,
                    "footprint": 2}[scope]
        assert hits == expected, (scope, hits)
        return out

    clean = signature(FIXTURE, _fresh_stats())
    for scope in ("all", "pcb", "footprint"):
        for bad in (123, ["fp1"], 0):
            stats = _fresh_stats()
            assert signature(
                _write_tmp(mutate_attr_values(bad, scope)),
                stats) == clean, (scope, bad)
            assert stats[key] == 2, (scope, bad, stats)
        stats = _fresh_stats()
        assert signature(
            _write_tmp(mutate_attr_values(None, scope)),
            stats) == clean, scope
        assert key not in stats, (scope, stats)
        stats = _fresh_stats()
        assert signature(
            _write_tmp(mutate_attr_values("", scope)),
            stats) == clean, scope
        assert key not in stats, (scope, stats)
    distinct = []
    seen = 0
    doc = None
    for line_ in _read_lines():
        h, b = _split(line_)
        if h.get("type") == "DOCHEAD":
            doc = b.get("docType")
        if h.get("type") == "ATTR" and doc == "PCB" and \
                str(b.get("key") or "").strip().lower() in (
                    "footprint", "footprintuuid",
                    "footprintid"):
            seen += 1
            b = dict(b, value=100 + seen)
            line_ = _join(h, b)
        distinct.append(line_)
    assert seen == 2, seen
    stats = _fresh_stats()
    assert signature(_write_tmp(distinct), stats) == clean
    assert stats[key] == 2, stats
    # cli dynamic key nonzero only, no double count
    # (cli loads the file twice but passes stats
    # once); clean fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(board([attr(123), attr(0)])))
    assert out[key] == 2, out
    out = cli.check3(str(board([attr(123), attr("fp1")])))
    assert out[key] == 1, out
    out = cli.check3(str(_write_tmp(mutate_attr_values(
        123, "all"))))
    assert out[key] == 2, out
    out = cli.check3(str(_write_tmp(mutate_attr_values(
        123, "footprint"))))
    assert out[key] == 2, out
    out = cli.check3(str(board([attr(123,
                                     attr_key="Symbol")])))
    assert key not in out, out


def test_malformed_check3_attr_parent_id_counted_not_guessed():
    # Round PW (queue H step 42): PCB ATTR
    # parentId is the other half of the ATTR
    # footprint join PU/PV just pinned on the bucket
    # and target side (parent -> component_footprints
    # -> link.component_id / _resolve_pad_link). The
    # old str(body.get("parentId") or "") coerced
    # silently: truthy malformed 123 coerced to "123"
    # and could join a component whose legal string id
    # was "123", fabricating a component-to-footprint
    # link the source never wrote as a string (otherwise
    # the link was silently never used); ["c1"] coerced
    # to "['c1']", missed c1, yet could join a
    # component literally named "['c1']"; falsy
    # malformed 0/False/[] and null/missing collapsed to
    # "" and gated value off silently. Now, mirroring
    # PL-PV: legal = string verbatim (no strip added;
    # " c1 " stays " c1 " and does not hit "c1"; legal
    # "" gates value off uncounted); None/missing unset
    # -> "", uncounted (PL-PQ None-unset; fixture's 7
    # PCB ATTR parentIds are all legal strings, only 2
    # Footprint-keyed); present-malformed (incl.
    # 0/False/[]) counted once per consumed PCB ATTR
    # record on the dynamic key
    # malformed_check3_attr_parent_id_inputs, fallback
    # "", never guessed. parentId is read for every PCB
    # ATTR before the key gate, so malformed parentId
    # under a non-footprint/malformed key still counts;
    # the empty fallback closes the value gate, so a
    # malformed/legal value on the same record stops
    # being read/counted. Duplicates count per record;
    # malformed parents never overwrite an existing
    # legal link. Dismantling the fabricated literal
    # join can drop a linked pad's copper under
    # duplicate pad ids; unique pads still resolve
    # globally.
    key = "malformed_check3_attr_parent_id_inputs"
    missing = object()

    def attr(parent=missing, value="fp1", attr_key="Footprint"):
        body = {}
        if parent is not missing:
            body["parentId"] = parent
        if attr_key is not missing:
            body["key"] = attr_key
        if value is not missing:
            body["value"] = value
        return ({"type": "ATTR"}, body)

    def board(attrs, comp_id="c1", pre_attrs=(),
              buckets=(("fp1", 0), ("fp2", 100))):
        records = []
        for uuid, cx in buckets:
            records += [
                ({"type": "DOCHEAD"},
                 {"docType": "FOOTPRINT", "uuid": uuid}),
                ({"type": "PAD", "id": "p1"},
                 {"centerX": cx, "centerY": 50, "layerId": 1,
                  "plated": True, "num": "1",
                  "defaultPad": {"width": 10, "height": 10,
                                 "padType": "RECT"}}),
            ]
        records += list(pre_attrs)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            ({"type": "COMPONENT", "id": comp_id},
             {"x": 0, "y": 0}),
            *attrs,
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", comp_id, "1",
                                "p1"])},
             {"padNet": "NET2"}),
        ]
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def xs(path, stats=None):
        st = _fresh_stats() if stats is None else stats
        els = load_elements(path, st)
        assert all(e.kind == "PAD" and e.net == "NET2"
                   for e in els), els
        return [min(p[0] for p in e.points)
                for e in els], st

    unique_buckets = (("fp1", 0),)
    unique_ref = xs(board([attr("c1")],
                          buckets=unique_buckets))[0]
    assert unique_ref and unique_ref[0] < 10, unique_ref

    # Legal strings verbatim, no strip added: "c1" and
    # legal string "123" against component id "123"
    # link fp1 (min_x -5); whitespace-padded " c1 "
    # stays verbatim, misses "c1" (dropped), and links
    # only a component literally named " c1 "; all
    # uncounted.
    for parent, comp_id in (("c1", "c1"),
                            ("123", "123")):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(parent)], comp_id=comp_id),
                     stats)
        assert geom and geom[0] < 10, (parent, geom)
        assert key not in stats, (parent, stats)
    stats = _fresh_stats()
    geom, _ = xs(board([attr(" c1 ")]), stats)
    assert geom == [], geom
    assert key not in stats, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(" c1 "), attr("fp2")],
                       comp_id=" c1 "), stats)
    assert geom and geom[0] < 10, geom
    assert key not in stats, stats
    # Legal "" gates value off (no link, ambiguous pad
    # dropped), uncounted.
    stats = _fresh_stats()
    geom, _ = xs(board([attr("")]), stats)
    assert geom == [], geom
    assert key not in stats, stats

    # Missing / None unset -> "", uncounted, geometry
    # identical to legal "" on ambiguous and unique
    # boards.
    for parent in (missing, None):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(parent)]), stats)
        assert geom == [], (parent, geom)
        assert key not in stats, (parent, stats)
        stats = _fresh_stats()
        geom, _ = xs(board([attr(parent)],
                           buckets=unique_buckets), stats)
        assert geom == unique_ref, (parent, geom)
        assert key not in stats, (parent, stats)

    # Present-malformed (int incl. 0, bool incl. False,
    # float, list incl. []/["c1"], dict): counted once,
    # fallback "", never coerced into a join; ambiguous
    # board drops the pad, unique board still resolves
    # globally.
    for bad in (123, 0, False, True, 1.5, ["c1"], [],
                {}, {"id": "c1"}):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(bad)], comp_id="123"),
                     stats)
        assert geom == [], (bad, geom)
        assert stats[key] == 1, (bad, stats)
        stats = _fresh_stats()
        geom, _ = xs(board([attr(bad)], comp_id="123",
                           buckets=unique_buckets), stats)
        assert geom == unique_ref, (bad, geom)
        assert stats[key] == 1, (bad, stats)

    # Fabricated literal joins dismantled: parentId=123
    # against a legal string component id "123" (and
    # ["c1"] against literal "['c1']") no longer joins;
    # legal string parentId "123" still does (above).
    for bad, comp_id in ((123, "123"),
                         (["c1"], "['c1']")):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(bad)], comp_id=comp_id),
                     stats)
        assert geom == [], (bad, comp_id, geom)
        assert stats[key] == 1, (bad, comp_id, stats)

    # Gating / counting scope: parentId is read for every
    # PCB ATTR before the key gate, so malformed parentId
    # under a non-footprint or malformed key still counts.
    for non_key in ("Symbol", "Designator", "Name", ""):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(123, attr_key=non_key)]),
                     stats)
        assert geom == [], (non_key, geom)
        assert stats[key] == 1, (non_key, stats)
        assert "malformed_check3_attr_key_inputs" not in stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123, attr_key=123)]), stats)
    assert geom == [], geom
    assert stats[key] == 1, stats
    assert stats["malformed_check3_attr_key_inputs"] == 1, stats
    # Empty/malformed parent closes the value gate: a
    # malformed value on the same record is not read and
    # must not count; the malformed parent itself counts
    # (or, for legal ""/missing/None, is uncounted).
    for parent, expect in ((123, 1), ("", 0),
                           (missing, 0), (None, 0)):
        stats = _fresh_stats()
        geom, _ = xs(board([attr(parent, value=456)]),
                     stats)
        assert geom == [], (parent, geom)
        assert stats.get(key, 0) == expect, (parent, stats)
        assert "malformed_check3_attr_value_inputs" not in stats, \
            (parent, stats)
    # Legal ghost parent still gates the value read (its
    # malformed value counts; parent uncounted).
    stats = _fresh_stats()
    geom, _ = xs(board([attr("ghost", value=456)]), stats)
    assert geom == [], geom
    assert key not in stats, stats
    assert stats["malformed_check3_attr_value_inputs"] == 1, stats
    # Non-PCB ATTR documents never read parentId or count.
    for doc in ("FOOTPRINT", "SYMBOL", "DEVICE", ""):
        pre = [({"type": "DOCHEAD"}, {"docType": doc}),
               attr(123), attr(["c1"])]
        stats = _fresh_stats()
        geom, _ = xs(board([attr("c1")], pre_attrs=pre),
                     stats)
        assert geom and geom[0] < 10, (doc, geom)
        assert key not in stats, (doc, stats)
        stats = _fresh_stats()
        geom, _ = xs(board([attr("c1")], buckets=unique_buckets,
                           pre_attrs=pre), stats)
        assert geom == unique_ref, (doc, geom)
        assert key not in stats, (doc, stats)

    # Duplicates count per consumed record; a malformed
    # parent itself never stores a link and never
    # overwrites an existing legal link; last legal
    # parent wins in both directions.
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123), attr(0)]), stats)
    assert geom == [], geom
    assert stats[key] == 2, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr("c1"), attr(123)]), stats)
    assert geom and geom[0] < 10, geom
    assert stats[key] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board([attr(123), attr("c1")]), stats)
    assert geom and geom[0] < 10, geom
    assert stats[key] == 1, stats

    # Real fixture: 29 ATTR records, 7 in PCB, only 2
    # Footprint-keyed; all parentIds are legal strings.
    # Mutating all 29 / the 7 PCB / the 2 Footprint-
    # keyed parentIds to malformed counts exactly 7 / 7
    # / 2 (parentId is read before the key gate), with
    # geometry identical to clean because the 4 fixture
    # pad ids are globally unique; None and "" are
    # uncounted with the same geometry.
    def mutate_attr_parents(value, scope):
        hits = 0
        doc = None
        out = []
        for line_ in _read_lines():
            h, b = _split(line_)
            if h.get("type") == "DOCHEAD":
                doc = b.get("docType")
            if h.get("type") == "ATTR":
                take = (scope == "all"
                        or (scope == "pcb" and doc == "PCB")
                        or (scope == "footprint"
                            and doc == "PCB"
                            and str(b.get("key") or "")
                            .strip().lower() in (
                                "footprint", "footprintuuid",
                                "footprintid")))
                if take:
                    b = dict(b, parentId=value)
                    line_ = _join(h, b)
                    hits += 1
            out.append(line_)
        expected = {"all": 29, "pcb": 7,
                    "footprint": 2}[scope]
        assert hits == expected, (scope, hits)
        return out

    clean = _geometry_signature(FIXTURE, _fresh_stats())
    for scope, expected in (("all", 7), ("pcb", 7),
                            ("footprint", 2)):
        for bad in (123, ["c1"], 0):
            stats = _fresh_stats()
            assert _geometry_signature(
                _write_tmp(mutate_attr_parents(bad, scope)),
                stats) == clean, (scope, bad)
            assert stats[key] == expected, (scope, bad, stats)
        stats = _fresh_stats()
        assert _geometry_signature(
            _write_tmp(mutate_attr_parents(None, scope)),
            stats) == clean, scope
        assert key not in stats, (scope, stats)
        stats = _fresh_stats()
        assert _geometry_signature(
            _write_tmp(mutate_attr_parents("", scope)),
            stats) == clean, scope
        assert key not in stats, (scope, stats)

    # cli dynamic key nonzero only, no double count
    # (cli loads twice, passes stats once); clean
    # fixture has no key.
    from geotruth import cli
    assert key not in cli.check3(str(FIXTURE))
    out = cli.check3(str(board([attr(123), attr(0)])))
    assert out[key] == 2, out
    out = cli.check3(str(board([attr(123), attr("c1")])))
    assert out[key] == 1, out
    out = cli.check3(str(_write_tmp(
        mutate_attr_parents(123, "all"))))
    assert out[key] == 7, out
    out = cli.check3(str(_write_tmp(
        mutate_attr_parents(123, "footprint"))))
    assert out[key] == 2, out
    out = cli.check3(str(board([attr(123, attr_key="Symbol")])))
    assert out[key] == 1, out


def test_malformed_check3_component_pad_id_counted_not_guessed():
    # Round PX (queue H step 43): COMPONENT/PAD head
    # id is the remaining half of the joins PW/PJ/PK
    # pinned on the ATTR parentId / PAD_NET segment
    # side. The old str(rec.head.get("id",
    # body.get("id", ""))) coerced silently: malformed
    # 123 became "123" and a legal string parentId /
    # PAD_NET segment "123" still joined it, fabricating
    # the join from the other side; ["c1"] became
    # "['c1']"; falsy malformed 0/False did NOT collapse
    # (no `or ""` here) but became truthy literal keys
    # "0"/"False"; explicit None head id became "None"
    # and blocked the body fallback (.get default only
    # applies when the key is absent), while a missing
    # head id fell back to body. Now, mirroring PL-PW
    # and check4 PE/PF, with two separate dynamic keys
    # (distinct records, gates and consequences; a shared
    # key would hide which side the exporter broke):
    # legal = string verbatim (no strip; legal "" is an
    # empty key, body unread); head missing/None unset
    # -> body id judged by the same rule (missing/None
    # body unset, uncounted); present-malformed head (or
    # consumed body) counted once per consumed record,
    # fallback "", body unread when head is malformed.
    # COMPONENT fallback "" converges with legal ""/unset
    # in components[""] (PU anonymous-bucket pattern; no
    # new empty-id skip, so legal ""/missing geometry and
    # x/y/angle/mirror consumption are unchanged), while
    # PAD fallback "" triggers the existing empty-id skip
    # and drops the pad definition. Dismantling the
    # fabricated literal join drops that component's /
    # pad's copper even when the pad id is globally
    # unique (unique-pad fallback rescues a missing
    # footprint link, not a missing component/pad
    # identity); a malformed pad in one bucket can make
    # a duplicate pad id globally unique and move copper
    # to the other bucket.
    ckey = "malformed_check3_component_id_inputs"
    pkey = "malformed_check3_pad_id_inputs"
    missing = object()

    def pad_rec(hid=missing, bid=missing, cx=0, extra=None):
        head = {"type": "PAD"}
        body = {"centerX": cx, "centerY": 50, "layerId": 1,
                "plated": True, "num": "9",
                "defaultPad": {"width": 10, "height": 10,
                               "padType": "RECT"}}
        if hid is not missing:
            head["id"] = hid
        if bid is not missing:
            body["id"] = bid
        if extra:
            body.update(extra)
        return (head, body)

    def comp_rec(hid=missing, bid=missing, x=0, extra=None):
        head = {"type": "COMPONENT"}
        body = {"x": x, "y": 0}
        if hid is not missing:
            head["id"] = hid
        if bid is not missing:
            body["id"] = bid
        if extra:
            body.update(extra)
        return (head, body)

    def board(comp=None, parent="c1", link_comp="c1",
              pad=None, link_pad="p1", link_num="1",
              buckets=(("fp1", 0), ("fp2", 100)),
              pre=(), extra_comps=(), extra_pads=()):
        # PAD num "9" vs link number "1": by-number
        # fallback cannot rescue a missed pad-id join
        # unless a test opts in via extra_pads.
        records = list(pre)
        for uuid, cx in buckets:
            records.append(({"type": "DOCHEAD"},
                            {"docType": "FOOTPRINT",
                             "uuid": uuid}))
            if uuid == "fp1" and pad is not None:
                records.append(pad)
            else:
                records.append(pad_rec("p1", cx=cx))
            if uuid == "fp1":
                records += list(extra_pads)
        records += [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER", "id": '["LAYER",1]'},
             {"layerType": "TOP"}),
            comp if comp is not None else comp_rec("c1"),
            *extra_comps,
        ]
        if parent is not missing:
            records.append(({"type": "ATTR"},
                            {"parentId": parent,
                             "key": "Footprint",
                             "value": "fp1"}))
        records.append(
            ({"type": "PAD_NET",
              "id": json.dumps(["PAD_NET", link_comp,
                                link_num, link_pad])},
             {"padNet": "NET2"}))
        return _write_tmp([_join(head, body)
                           for head, body in records])

    def xs(path, stats=None):
        st = _fresh_stats() if stats is None else stats
        els = load_elements(path, st)
        assert all(e.kind == "PAD" and e.net == "NET2"
                   for e in els), els
        return [min(p[0] for p in e.points)
                for e in els], st

    unique = (("fp1", 0),)

    # Legal strings verbatim, no strip: "c1", legal
    # "123", and spaced " c1 " (only the spaced parent/
    # link joins it) all resolve fp1 at min_x -5,
    # uncounted on either key.
    for cid in ("c1", "123", " c1 "):
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec(cid), parent=cid,
                           link_comp=cid), stats)
        assert geom == [-5], (cid, geom)
        assert ckey not in stats and pkey not in stats, stats
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(" c1 ")), stats)
    assert geom == [], geom
    assert ckey not in stats, stats

    # Head missing/None unset -> body id consumed:
    # body "c1" joins; body missing/None -> "" stored
    # under components[""], an empty PAD_NET segment on
    # the unique board still resolves it globally, the
    # ambiguous board drops; all uncounted. Explicit
    # None no longer becomes "None".
    for hid in (missing, None):
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec(hid, "c1")), stats)
        assert geom == [-5], (hid, geom)
        assert ckey not in stats, (hid, stats)
        for bid in (missing, None):
            stats = _fresh_stats()
            geom, _ = xs(board(comp=comp_rec(hid, bid),
                               parent=missing, link_comp="",
                               buckets=unique), stats)
            assert geom == [-5], (hid, bid, geom)
            assert ckey not in stats, (hid, bid, stats)
            stats = _fresh_stats()
            geom, _ = xs(board(comp=comp_rec(hid, bid),
                               parent=missing, link_comp=""),
                         stats)
            assert geom == [], (hid, bid, geom)
            assert ckey not in stats, (hid, bid, stats)
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(None, "c1"),
                       parent="None", link_comp="None"), stats)
    assert geom == [], geom
    assert ckey not in stats, stats

    # Legal "" head id: body unread (legal or malformed
    # body alike), empty key stored, uncounted.
    for bid in ("c1", 123):
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec("", bid)), stats)
        assert geom == [], (bid, geom)
        assert ckey not in stats, (bid, stats)
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec("", bid),
                           parent=missing, link_comp="",
                           buckets=unique), stats)
        assert geom == [-5], (bid, geom)
        assert ckey not in stats, (bid, stats)
    # Legal head id: malformed body id unread, uncounted.
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec("c1", 123)), stats)
    assert geom == [-5], geom
    assert ckey not in stats, stats

    # Present-malformed head id: counted once, fallback
    # "", fabricated literal join dismantled on both
    # ambiguous and unique boards (component lookup
    # fails before any pad resolution).
    for bad, literal in ((123, "123"), (0, "0"),
                         (False, "False"), (True, "True"),
                         (1.5, "1.5"), (["c1"], "['c1']"),
                         ([], "[]"), ({}, "{}")):
        for buckets in (None, unique):
            stats = _fresh_stats()
            kw = {} if buckets is None else {"buckets": buckets}
            geom, _ = xs(board(comp=comp_rec(bad),
                               parent=literal,
                               link_comp=literal, **kw), stats)
            assert geom == [], (bad, buckets, geom)
            assert stats[ckey] == 1, (bad, buckets, stats)
            assert pkey not in stats, (bad, stats)
    # Malformed head: legal body id not read (no guess
    # across namespaces); malformed body not double
    # counted. Fallback "" still converges: an empty
    # link segment on the unique board resolves it.
    for bid in ("c1", 456):
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec(123, bid)), stats)
        assert geom == [], (bid, geom)
        assert stats[ckey] == 1, (bid, stats)
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(123), parent=missing,
                       link_comp="", buckets=unique), stats)
    assert geom == [-5], geom
    assert stats[ckey] == 1, stats
    # Malformed body id consumed only when head is
    # missing/None: counted once, fallback "".
    for hid in (missing, None):
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec(hid, 123)), stats)
        assert geom == [], (hid, geom)
        assert stats[ckey] == 1, (hid, stats)
        stats = _fresh_stats()
        geom, _ = xs(board(comp=comp_rec(hid, 123),
                           parent=missing, link_comp="",
                           buckets=unique), stats)
        assert geom == [-5], (hid, geom)
        assert stats[ckey] == 1, (hid, stats)
    # Same-record x still consumed/counted on a
    # malformed-id component (no new skip read-order).
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(123, extra={"x": "bad"}),
                       parent="123", link_comp="123"), stats)
    assert geom == [], geom
    assert stats[ckey] == 1, stats
    assert stats["malformed_position_inputs"] == 1, stats

    # Duplicates count per consumed record; a malformed
    # component never overwrites a legal "c1"; ""-key
    # convergence is last-write-wins both directions.
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(123),
                       extra_comps=[comp_rec(0, x=200)],
                       parent="123", link_comp="123"), stats)
    assert geom == [], geom
    assert stats[ckey] == 2, stats
    for first, second in ((comp_rec(123, x=200), comp_rec("c1")),
                          (comp_rec("c1"), comp_rec(123, x=200))):
        stats = _fresh_stats()
        geom, _ = xs(board(comp=first,
                           extra_comps=[second]), stats)
        assert geom == [-5], geom
        assert stats[ckey] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(""),
                       extra_comps=[comp_rec(123, x=200)],
                       parent=missing, link_comp="",
                       buckets=unique), stats)
    assert geom == [195], geom
    assert stats[ckey] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board(comp=comp_rec(123, x=200),
                       extra_comps=[comp_rec("")],
                       parent=missing, link_comp="",
                       buckets=unique), stats)
    assert geom == [-5], geom
    assert stats[ckey] == 1, stats
    # Non-PCB COMPONENT never reads id, never counts.
    for doc in ("FOOTPRINT", "SYMBOL", "DEVICE", ""):
        pre = [({"type": "DOCHEAD"}, {"docType": doc}),
               comp_rec(123), comp_rec(["c1"])]
        stats = _fresh_stats()
        geom, _ = xs(board(pre=pre), stats)
        assert geom == [-5], (doc, geom)
        assert ckey not in stats, (doc, stats)

    # PAD legal strings verbatim, no strip.
    for pid in ("p1", "123", " p1 "):
        stats = _fresh_stats()
        geom, _ = xs(board(pad=pad_rec(pid), link_pad=pid,
                           buckets=unique), stats)
        assert geom == [-5], (pid, geom)
        assert pkey not in stats and ckey not in stats, stats
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec(" p1 "), buckets=unique),
                 stats)
    assert geom == [], geom
    assert pkey not in stats, stats

    # PAD head missing/None unset -> body id consumed;
    # body missing/None -> "" triggers the existing
    # empty-id skip; explicit None no longer "None".
    for hid in (missing, None):
        stats = _fresh_stats()
        geom, _ = xs(board(pad=pad_rec(hid, "p1"),
                           buckets=unique), stats)
        assert geom == [-5], (hid, geom)
        assert pkey not in stats, (hid, stats)
        for bid in (missing, None, ""):
            stats = _fresh_stats()
            geom, _ = xs(board(pad=pad_rec(hid, bid),
                               buckets=unique), stats)
            assert geom == [], (hid, bid, geom)
            assert pkey not in stats, (hid, bid, stats)
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec(None, "p1"),
                       link_pad="None", buckets=unique), stats)
    assert geom == [], geom
    assert pkey not in stats, stats
    # Legal "" head id: body unread, pad skipped,
    # uncounted; legal head: malformed body unread.
    for bid in ("p1", 123):
        stats = _fresh_stats()
        geom, _ = xs(board(pad=pad_rec("", bid),
                           buckets=unique), stats)
        assert geom == [], (bid, geom)
        assert pkey not in stats, (bid, stats)
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec("p1", 123),
                       buckets=unique), stats)
    assert geom == [-5], geom
    assert pkey not in stats, stats

    # Present-malformed PAD head id: counted once,
    # fallback "" skip drops the definition, fabricated
    # literal join dismantled; unique pad id does not
    # rescue a missing pad definition.
    for bad, literal in ((123, "123"), (0, "0"),
                         (False, "False"), (True, "True"),
                         (1.5, "1.5"), (["p1"], "['p1']"),
                         ([], "[]"), ({}, "{}")):
        stats = _fresh_stats()
        geom, _ = xs(board(pad=pad_rec(bad), link_pad=literal,
                           buckets=unique), stats)
        assert geom == [], (bad, geom)
        assert stats[pkey] == 1, (bad, stats)
        assert ckey not in stats, (bad, stats)
    # Malformed head: legal body not read; malformed
    # body not double counted. Malformed body consumed
    # only when head missing/None.
    for bid in ("p1", 456):
        stats = _fresh_stats()
        geom, _ = xs(board(pad=pad_rec(123, bid),
                           buckets=unique), stats)
        assert geom == [], (bid, geom)
        assert stats[pkey] == 1, (bid, stats)
    for hid in (missing, None):
        stats = _fresh_stats()
        geom, _ = xs(board(pad=pad_rec(hid, 123),
                           buckets=unique), stats)
        assert geom == [], (hid, geom)
        assert stats[pkey] == 1, (hid, stats)
    # Skipped malformed pad: same-record num/plated/
    # layerId never read, never counted.
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec(123, extra={
        "num": 123, "plated": "x", "layerId": "x"}),
        buckets=unique), stats)
    assert geom == [], geom
    assert stats[pkey] == 1, stats
    for other in ("malformed_check3_pad_num_inputs",
                  "malformed_check3_pad_plated_inputs",
                  "malformed_layer_id_inputs"):
        assert other not in stats, (other, stats)

    # Spacing direction: malformed fp1 pad removed ->
    # duplicate p1 in fp2 becomes globally unique and
    # the fp1-linked component resolves to fp2 copper
    # (min_x 95), counted; by-number fallback inside
    # the linked bucket can still rescue the link.
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec(123)), stats)
    assert geom == [95], geom
    assert stats[pkey] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board(
        pad=pad_rec(123),
        extra_pads=[pad_rec("p2", cx=20,
                            extra={"num": "1"})],
        buckets=unique), stats)
    assert geom == [15], geom
    assert stats[pkey] == 1, stats

    # PAD duplicates count per record; malformed never
    # overwrites a legal pad in the same bucket, and a
    # later legal pad restores resolution.
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec(123),
                       extra_pads=[pad_rec(0, cx=200)],
                       buckets=unique), stats)
    assert geom == [], geom
    assert stats[pkey] == 2, stats
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec("p1"),
                       extra_pads=[pad_rec(123, cx=200)],
                       buckets=unique), stats)
    assert geom == [-5], geom
    assert stats[pkey] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board(pad=pad_rec(123),
                       extra_pads=[pad_rec("p1", cx=200)],
                       buckets=unique), stats)
    assert geom == [195], geom
    assert stats[pkey] == 1, stats
    # PAD branch has no doc gate: malformed pads before
    # any DOCHEAD and in the PCB doc (unqualified bucket)
    # are consumed and counted; geometry unaffected.
    stats = _fresh_stats()
    geom, _ = xs(board(pre=[pad_rec(123, cx=300)]), stats)
    assert geom == [-5], geom
    assert stats[pkey] == 1, stats
    stats = _fresh_stats()
    geom, _ = xs(board(extra_comps=[pad_rec(123, cx=300)]),
                 stats)
    assert geom == [-5], geom
    assert stats[pkey] == 1, stats

    # Real fixture: 2 COMPONENT and 4 PAD records, all
    # head ids legal strings, no body id. Mutating head
    # ids to malformed counts exactly 2 / 4 and drops
    # all 4 PAD elements (7 LINE + 1 VIA remain); None
    # and "" are uncounted with the same element loss
    # (body fallback absent / empty-id skip).
    def mutate_head_ids(kind, value):
        hits = 0
        out = []
        for line_ in _read_lines():
            h, b = _split(line_)
            if h.get("type") == kind:
                h = dict(h, id=value)
                line_ = _join(h, b)
                hits += 1
            out.append(line_)
        assert hits == {"COMPONENT": 2, "PAD": 4}[kind], hits
        return out

    clean_stats = _fresh_stats()
    clean = _geometry_signature(FIXTURE, clean_stats)
    assert ckey not in clean_stats, clean_stats
    assert pkey not in clean_stats, clean_stats
    for kind, key, expected in (("COMPONENT", ckey, 2),
                                ("PAD", pkey, 4)):
        for bad in (123, ["c1"], 0):
            stats = _fresh_stats()
            sig = _geometry_signature(
                _write_tmp(mutate_head_ids(kind, bad)), stats)
            assert stats[key] == expected, (kind, bad, stats)
            assert len(sig) == len(clean) - 4, (kind, bad, sig)
        for unset in (None, ""):
            stats = _fresh_stats()
            sig = _geometry_signature(
                _write_tmp(mutate_head_ids(kind, unset)), stats)
            assert key not in stats, (kind, unset, stats)
            assert len(sig) == len(clean) - 4, (kind, unset, sig)

    # cli dynamic keys nonzero only, no double count
    # (cli loads twice, passes stats once); clean
    # fixture has neither key.
    from geotruth import cli
    clean_out = cli.check3(str(FIXTURE))
    assert ckey not in clean_out and pkey not in clean_out
    out = cli.check3(str(board(comp=comp_rec(123),
                               pad=pad_rec(456),
                               buckets=unique)))
    assert out[ckey] == 1 and out[pkey] == 1, out
    out = cli.check3(str(_write_tmp(
        mutate_head_ids("COMPONENT", 123))))
    assert out[ckey] == 2 and pkey not in out, out
    out = cli.check3(str(_write_tmp(
        mutate_head_ids("PAD", 123))))
    assert out[pkey] == 4 and ckey not in out, out


def _lt4_finding(kind_a, prim_a, net_a, center_a, kind_b, prim_b, net_b,
                 center_b, clearance, disposition="foreign_net_hard"):
    return types.SimpleNamespace(detail={
        "kind_a": kind_a, "primitive_id_a": prim_a, "net_a": net_a,
        "center_a": center_a, "kind_b": kind_b, "primitive_id_b": prim_b,
        "net_b": net_b, "center_b": center_b, "clearance": clearance,
        "disposition": disposition})


def test_malformed_check3_line_via_poly_id_counted_not_guessed():
    # Round PY (queue H step 44): LINE/VIA/POLY head
    # id, the last head-id coercion in check3. No join
    # key is at stake, but primitive_id is the
    # exact-dedup identity (_exact_element_key) and is
    # disclosed verbatim in finding details. The old
    # str(rec.head.get("id", "")) coerced silently:
    # malformed 123 became "123" and a distinct
    # coincident legal "123" element became an exact
    # duplicate and was silently dedup-dropped;
    # ["l1"] became "['l1']"; falsy malformed 0/False
    # became truthy literal identities "0"/"False";
    # explicit None became "None" (mergeable with a
    # legal "None") while missing became "" (unnamed,
    # dedup-exempt). Now, mirroring PL-PX with three
    # per-kind dynamic keys (records and gates differ
    # per kind -- LINE degenerate, VIA diameter, POLY
    # copper-layer/path -- and a shared key would hide
    # which record kind the exporter broke; the poly
    # key covers the POLY/POUR/FILL branch): legal =
    # string verbatim (no strip; legal "" unnamed);
    # missing/None unset -> "" uncounted (no body
    # fallback, body id never read); present-malformed
    # counted once per consumed record, fallback ""
    # unnamed and dedup-exempt, so the formerly
    # swallowed coincident element is restored on the
    # visible side. Counting is at element
    # construction: records gated out before it (non-
    # PCB doc, no net, degenerate LINE, VIA diameter
    # <= 0, POLY non-copper layer or path < 3 points)
    # never read id and do not count.
    lkey = "malformed_check3_line_id_inputs"
    vkey = "malformed_check3_via_id_inputs"
    ykey = "malformed_check3_poly_id_inputs"
    keys = (lkey, vkey, ykey)
    missing = object()

    def rec(kind, hid=missing, **body):
        head = {"type": kind}
        if hid is not missing:
            head["id"] = hid
        return (head, body)

    def line_rec(hid=missing, **over):
        body = {"netName": "N1", "startX": 0, "startY": 0,
                "endX": 100, "endY": 0, "layerId": 1,
                "width": 10}
        body.update(over)
        return rec("LINE", hid, **body)

    def via_rec(hid=missing, **over):
        body = {"netName": "N1", "viaDiameter": 20,
                "centerX": 0, "centerY": 0}
        body.update(over)
        return rec("VIA", hid, **body)

    def poly_rec(hid=missing, kind="POLY", **over):
        body = {"netName": "N1", "layerId": 1,
                "path": ["L", 0, 0, 100, 0, 100, 100,
                         0, 100]}
        body.update(over)
        return rec(kind, hid, **body)

    builders = (("LINE", line_rec, lkey),
                ("VIA", via_rec, vkey),
                ("POLY", poly_rec, ykey))

    def board(*records, doc="PCB"):
        recs = [({"type": "DOCHEAD"}, {"docType": doc}),
                ({"type": "LAYER", "id": '["LAYER",1]'},
                 {"layerType": "TOP"})]
        recs += list(records)
        return _write_tmp([_join(h, b) for h, b in recs])

    def ids(path, stats=None):
        st = _fresh_stats() if stats is None else stats
        return [(e.kind, e.primitive_id)
                for e in load_elements(path, st)], st

    # Legal strings verbatim, no strip, uncounted on
    # any key; legal "" is unnamed and dedup-exempt
    # (two coincident copies both kept).
    for kind, make, _key in builders:
        for legal in ("x1", "123", " x1 "):
            got, stats = ids(board(make(legal)))
            assert got == [(kind, legal)], (kind, legal, got)
            assert all(k not in stats for k in keys), stats
        got, stats = ids(board(make(""), make("")))
        assert got == [(kind, ""), (kind, "")], (kind, got)
        assert all(k not in stats for k in keys), stats

    # Missing/None unset: both "" unnamed, uncounted,
    # dedup-exempt; explicit None no longer merges
    # with a legal "None"; body id is never read.
    for kind, make, _key in builders:
        for unset in (missing, None):
            got, stats = ids(board(make(unset), make(unset)))
            assert got == [(kind, ""), (kind, "")], \
                (kind, unset, got)
            assert all(k not in stats for k in keys), stats
        got, stats = ids(board(make(None), make("None")))
        assert got == [(kind, ""), (kind, "None")], (kind, got)
        assert all(k not in stats for k in keys), stats
    got, stats = ids(board(line_rec(id="body-id")))
    assert got == [("LINE", "")], got
    assert lkey not in stats, stats

    # Present-malformed: counted once on its own key
    # only, fallback "" unnamed, body id unread.
    for bad in (123, 0, False, True, 1.5, ["l1"], [], {}):
        got, stats = ids(board(line_rec(bad, id="body-id")))
        assert got == [("LINE", "")], (bad, got)
        assert stats[lkey] == 1, (bad, stats)
        assert vkey not in stats and ykey not in stats, stats
    for kind, make, key in builders[1:]:
        for bad in (123, 0, False, ["x1"]):
            got, stats = ids(board(make(bad)))
            assert got == [(kind, "")], (kind, bad, got)
            assert stats[key] == 1, (kind, bad, stats)
            assert all(k not in stats for k in keys
                       if k != key), stats
    for kind in ("POUR", "FILL"):
        got, stats = ids(board(poly_rec(123, kind=kind)))
        assert got == [(kind, "")], (kind, got)
        assert stats[ykey] == 1, (kind, stats)

    # Dedup-drop dismantled: malformed 123 coincident
    # with legal "123" keeps both elements (the old
    # coercion silently dropped one); two malformed
    # coincident copies both kept, counted per record;
    # a true legal duplicate still dedups, uncounted.
    for kind, make, key in builders:
        got, stats = ids(board(make(123), make("123")))
        assert got == [(kind, ""), (kind, "123")], (kind, got)
        assert stats[key] == 1, (kind, stats)
        got, stats = ids(board(make(123), make(456)))
        assert got == [(kind, ""), (kind, "")], (kind, got)
        assert stats[key] == 2, (kind, stats)
        got, stats = ids(board(make("dup"), make("dup")))
        assert got == [(kind, "dup")], (kind, got)
        assert all(k not in stats for k in keys), stats

    # Gates before construction: id unread, uncounted.
    # Non-PCB doc and no-net records of every kind;
    # degenerate LINE; VIA diameter <= 0; POLY
    # non-copper layer and path under 3 points. A
    # non-copper-layer LINE still builds an element,
    # so its malformed id is consumed and counted.
    for kind, make, _key in builders:
        got, stats = ids(board(make(123), doc="FOOTPRINT"))
        assert got == [], (kind, got)
        assert all(k not in stats for k in keys), stats
        got, stats = ids(board(make(123, netName="")))
        assert got == [], (kind, got)
        assert all(k not in stats for k in keys), stats
    # Degenerate LINE with width>0 builds a copper dot
    # (Round TI), so its id is consumed and counted.
    got, stats = ids(board(line_rec(123, endX=0)))
    assert got == [("LINE", "")] and stats[lkey] == 1, (got, stats)
    for diam in (0, -5):
        got, stats = ids(board(via_rec(123, viaDiameter=diam)))
        assert got == [] and vkey not in stats, (got, stats)
    got, stats = ids(board(poly_rec(123, layerId=99)))
    assert got == [] and ykey not in stats, (got, stats)
    got, stats = ids(board(poly_rec(123, path=["L", 0, 0, 10, 0])))
    assert got == [] and ykey not in stats, (got, stats)
    got, stats = ids(board(line_rec(123, layerId=99)))
    assert got == [("LINE", "")], got
    assert stats[lkey] == 1, stats

    # Findings disclose the unnamed fallback, never
    # the coerced literal "123".
    stats = _fresh_stats()
    findings = check_spacing(
        board(line_rec(123),
              line_rec("other", netName="N2", startY=12,
                       endY=12)),
        stats=stats)
    assert len(findings) == 1, findings
    assert findings[0].detail["primitive_id_a"] == "", findings
    assert findings[0].detail["primitive_id_b"] == "other"
    assert stats[lkey] == 1, stats

    # Real fixture: PCB-doc LINE/VIA head ids are all
    # legal strings (7 netted LINE + 1 netted VIA
    # consumed; no PCB POLY/POUR/FILL). Mutating the
    # consumed records' head ids to malformed counts
    # exactly 7 / 1 and keeps every element (unnamed,
    # dedup-exempt); None/"" uncounted, same elements.
    def mutate_consumed(value):
        doc = ""
        hits = {"LINE": 0, "VIA": 0}
        out = []
        for line_ in _read_lines():
            h, b = _split(line_)
            if h.get("type") == "DOCHEAD":
                doc = b.get("docType", "")
            if doc == "PCB" and h.get("type") in hits \
                    and b.get("netName"):
                hits[h["type"]] += 1
                line_ = _join(dict(h, id=value), b)
            out.append(line_)
        assert hits == {"LINE": 7, "VIA": 1}, hits
        return out

    clean_stats = _fresh_stats()
    clean = load_elements(FIXTURE, clean_stats)
    assert all(k not in clean_stats for k in keys), clean_stats
    assert len(clean) == 12, clean
    for bad in (123, ["l1"], 0):
        stats = _fresh_stats()
        els = load_elements(_write_tmp(mutate_consumed(bad)),
                            stats)
        assert stats[lkey] == 7 and stats[vkey] == 1, stats
        assert ykey not in stats, stats
        assert len(els) == len(clean), els
        assert all(e.primitive_id == "" for e in els
                   if e.kind in ("LINE", "VIA")), els
    for unset in (None, ""):
        stats = _fresh_stats()
        els = load_elements(_write_tmp(mutate_consumed(unset)),
                            stats)
        assert all(k not in stats for k in keys), stats
        assert len(els) == len(clean), els

    # cli dynamic keys nonzero only, no double count
    # (cli loads twice, passes stats once); clean
    # fixture has none of the three keys.
    from geotruth import cli
    clean_out = cli.check3(str(FIXTURE))
    assert all(k not in clean_out for k in keys), clean_out
    out = cli.check3(str(board(line_rec(123), via_rec(456),
                               poly_rec(789))))
    assert out[lkey] == 1 and out[vkey] == 1 \
        and out[ykey] == 1, out
    out = cli.check3(str(_write_tmp(mutate_consumed(123))))
    assert out[lkey] == 7 and out[vkey] == 1, out
    assert ykey not in out, out


def test_foreign_lt4_clusters_group_by_shared_element_hub():
    hub = ("POUR", "pour1", "3V3", [0.0, 0.0])
    findings = [
        _lt4_finding(*hub, "PAD", "p1", "GPIO1", [5.0, 0.0], 3.0),
        _lt4_finding("PAD", "p2", "GPIO2", [6.0, 0.0], *hub, 1.0),
        _lt4_finding(*hub, "VIA", "v1", "GND", [7.0, 0.0], 2.0),
        _lt4_finding("LINE", "l1", "A", [0.0, 9.0],
                     "PAD", "p9", "B", [1.0, 9.0], 0.5),
        # Excluded: short (0), 4-6 mil band, other disposition.
        _lt4_finding(*hub, "PAD", "p3", "GPIO3", [8.0, 0.0], 0.0),
        _lt4_finding(*hub, "PAD", "p4", "GPIO4", [9.0, 0.0], 5.0),
        _lt4_finding(*hub, "PAD", "p5", "GPIO5", [10.0, 0.0], 2.0,
                     disposition="multi_label_island_review"),
    ]
    ledger = foreign_lt4_cluster_ledger(findings)
    assert ledger == [
        {"findings": 3, "distinct_elements": 4, "distinct_geometry": 3,
         "hub_verdict": "SINGLE_HUB_FANOUT",
         "kind_pairs": {"PAD-POUR": 2, "POUR-VIA": 1},
         "nets": ["3V3", "GND", "GPIO1", "GPIO2"],
         "clearance_min": 1.0, "clearance_max": 3.0,
         "findings_rank": 1, "distinct_geometry_rank": 1},
        {"findings": 1, "distinct_elements": 2, "distinct_geometry": 1,
         "hub_verdict": "ISOLATED_PAIR",
         "kind_pairs": {"LINE-PAD": 1}, "nets": ["A", "B"],
         "clearance_min": 0.5, "clearance_max": 0.5,
         "findings_rank": 2, "distinct_geometry_rank": 2},
    ], ledger
    # Input order must not change the ranked ledger.
    assert foreign_lt4_cluster_ledger(findings[::-1]) == ledger
    result = disclose_foreign_lt4_clusters({}, findings)
    assert result == {"foreign_lt4_clusters": ledger}, result


def test_foreign_lt4_hub_verdict_duplicate_outranks_single_hub():
    hub = ("POUR", "pour1", "3V3", [0.0, 0.0])
    duplicate = [
        # Same geometry, different primitive_id: one hub, but the pair
        # collapses to one distinct geometry, so DUPLICATE_GEOMETRY wins.
        _lt4_finding(*hub, "PAD", "p1", "GPIO1", [5.0, 0.0], 2.0),
        _lt4_finding(*hub, "PAD", "p2", "GPIO1", [5.0, 0.0], 2.0),
    ]
    row, = foreign_lt4_cluster_ledger(duplicate)
    assert (row["findings"], row["distinct_geometry"],
            row["hub_verdict"]) == (2, 1, "DUPLICATE_GEOMETRY"), row
    chain = [
        _lt4_finding("LINE", "l1", "A", [0.0, 0.0],
                     "PAD", "p1", "B", [1.0, 0.0], 1.0),
        _lt4_finding("PAD", "p1", "B", [1.0, 0.0],
                     "VIA", "v1", "C", [2.0, 0.0], 2.0),
        _lt4_finding("VIA", "v1", "C", [2.0, 0.0],
                     "PAD", "p2", "D", [3.0, 0.0], 3.0),
    ]
    row, = foreign_lt4_cluster_ledger(chain)
    assert (row["findings"], row["distinct_geometry"],
            row["hub_verdict"]) == (3, 3, "MULTI_HUB_CLUSTER"), row


def test_foreign_lt4_duplicate_excess_sources_split_without_dedup():
    hub = ("POUR", "pour1", "3V3", [0.0, 0.0])
    pad = ("PAD", "p1", "GPIO1", [5.0, 0.0])
    # Same ordered primitive-id pair repeated: duplicate_source excess.
    repeated = [_lt4_finding(*hub, *pad, 2.0) for _ in range(3)]
    row, = foreign_lt4_cluster_ledger(repeated)
    assert (row["findings"], row["distinct_geometry"],
            row["duplicate_excess"], row["duplicate_sources"]) == \
        (3, 1, 2, {"duplicate_source": 2}), row
    # Disclosure only: no finding is collapsed or mutated.
    assert len(repeated) == 3
    # Distinct primitive id at identical geometry: coincident_id.
    coincident = [_lt4_finding(*hub, *pad, 2.0),
                  _lt4_finding(*hub, "PAD", "p2", "GPIO1", [5.0, 0.0], 2.0)]
    row, = foreign_lt4_cluster_ledger(coincident)
    assert (row["duplicate_excess"], row["duplicate_sources"]) == \
        (1, {"coincident_id": 1}), row
    # Same pair with a/b sides swapped: mirrored, not duplicate_source.
    mirrored = [_lt4_finding(*hub, *pad, 2.0),
                _lt4_finding(*pad, *hub, 2.0)]
    row, = foreign_lt4_cluster_ledger(mirrored)
    assert (row["findings"], row["distinct_geometry"],
            row["duplicate_excess"], row["duplicate_sources"]) == \
        (2, 1, 1, {"mirrored": 1}), row
    # Mixed group: representative is the majority variant, so one
    # repeat plus one mirror split the excess; order must not matter.
    mixed = repeated[:2] + mirrored[1:]
    row, = foreign_lt4_cluster_ledger(mixed)
    assert row["duplicate_sources"] == \
        {"duplicate_source": 1, "mirrored": 1}, row
    assert foreign_lt4_cluster_ledger(mixed[::-1]) == [row]
    # Zero excess: both disclosure keys stay absent.
    row, = foreign_lt4_cluster_ledger(repeated[:1])
    assert "duplicate_excess" not in row, row
    assert "duplicate_sources" not in row, row


def test_foreign_lt4_clusters_zero_case_leaves_result_untouched():
    band_only = [_lt4_finding("LINE", "l1", "A", [0.0, 0.0],
                              "PAD", "p1", "B", [1.0, 0.0], 5.0)]
    assert foreign_lt4_cluster_ledger(band_only) == []
    assert foreign_lt4_cluster_ledger([]) == []
    result = {"spacing_bands": {"lt_4_mil": 0}}
    assert disclose_foreign_lt4_clusters(result, band_only) is result
    assert result == {"spacing_bands": {"lt_4_mil": 0}}, result


def test_foreign_lt4_clusters_reproduce_saved_corpus_ledger():
    # The 250 saved <4 mil findings are not re-runnable in-repo (corpus
    # boards live outside it), but clustering the saved subset per board
    # must reproduce the saved cluster_summary exactly.
    report = json.loads((Path(__file__).resolve().parents[1] / "reports"
                         / "foreign-lt4-20261220.json").read_text(
                             encoding="utf-8"))
    by_board = {}
    for saved in report["findings"]:
        by_board.setdefault(saved["board"], []).append(
            types.SimpleNamespace(detail=saved))
    rows = [row for board in sorted(by_board)
            for row in foreign_lt4_cluster_ledger(by_board[board])]
    summary = report["cluster_summary"]
    assert sum(row["findings"] for row in rows) == 250, rows[:3]
    assert len(rows) == summary["clusters"] == 125, len(rows)
    assert sum(row["findings"] > 1 for row in rows) == \
        summary["multi_finding_clusters"] == 56
    assert sum(row["findings"] == 1 for row in rows) == \
        summary["isolated_pairs"] == 69
    assert sum(row["findings"] for row in rows if row["findings"] > 1) == \
        summary["findings_in_multi_clusters"] == 181
    assert sum(row["distinct_elements"] for row in rows) == \
        summary["distinct_elements"] == 355
    assert max(row["findings"] for row in rows) == 18
    # Hub verdict + distinct geometry reproduce the saved clusters exactly
    # (multiset over rows, since per-board ranking differs from saved ids).
    def tally(items, key):
        counts = {}
        for item in items:
            counts[key(item)] = counts.get(key(item), 0) + 1
        return counts
    assert tally(rows, lambda r: r["hub_verdict"]) == {
        "ISOLATED_PAIR": 69, "SINGLE_HUB_FANOUT": 38,
        "DUPLICATE_GEOMETRY": 11, "MULTI_HUB_CLUSTER": 7}
    assert sum(row["distinct_geometry"] for row in rows) == \
        summary["distinct_geom_pairs"] == 224
    assert tally(rows, lambda r: (r["findings"], r["distinct_geometry"],
                                  r["hub_verdict"])) == tally(
        report["clusters"],
        lambda c: (c["findings"], c["unique_geom_pairs"], c["verdict"]))
    # Duplicate excess is disclosed only where nonzero and reproduces
    # the saved per-cluster duplicate_excess multiset; its source split
    # is 15 duplicate-source + 11 coincident-id, mirrored 0.
    assert tally(rows, lambda r: r.get("duplicate_excess", 0)) == tally(
        report["clusters"], lambda c: c["duplicate_excess"])
    assert sum(row.get("duplicate_excess", 0) for row in rows) == \
        summary["duplicate_excess_findings"] == 26
    assert all("duplicate_sources" in row
               for row in rows if row.get("duplicate_excess"))
    assert all("duplicate_excess" not in row
               and "duplicate_sources" not in row
               for row in rows if not row.get("duplicate_excess"))
    source_totals = {}
    for row in rows:
        assert sum(row.get("duplicate_sources", {}).values()) == \
            row.get("duplicate_excess", 0), row
        for source, count in row.get("duplicate_sources", {}).items():
            source_totals[source] = source_totals.get(source, 0) + count
    assert source_totals == {"coincident_id": 11,
                             "duplicate_source": 15}, source_totals


def test_foreign_lt4_saved_corpus_rank_divergence_pin():
    # Round OD: OC ranks applied to the saved 250 findings per board
    # (ranks are per-board, as in the ledger contract). Only 2 of the
    # 125 clusters diverge, an adjacent swap on bk7258-4L.epru: the
    # duplicate-inflated 2/1 cluster (findings/distinct_geometry) holds
    # findings_rank 4 but distinct_geometry_rank 5, behind the genuine
    # 2/2 cluster. Every other board's two rankings coincide exactly,
    # so duplicate inflation nowhere else changes saved-cluster order.
    report = json.loads((Path(__file__).resolve().parents[1] / "reports"
                         / "foreign-lt4-20261220.json").read_text(
                             encoding="utf-8"))
    by_board = {}
    for saved in report["findings"]:
        by_board.setdefault(saved["board"], []).append(
            types.SimpleNamespace(detail=saved))
    ledgers = {board: foreign_lt4_cluster_ledger(by_board[board])
               for board in sorted(by_board)}
    assert sum(len(rows) for rows in ledgers.values()) == 125
    divergent = [(board, row) for board, rows in ledgers.items()
                 for row in rows
                 if row["findings_rank"] != row["distinct_geometry_rank"]]
    assert [(board, row["findings"], row["distinct_geometry"],
             row["hub_verdict"], row["nets"], row["clearance_min"],
             row["findings_rank"], row["distinct_geometry_rank"])
            for board, row in divergent] == [
        ("bk7258-4L.epru", 2, 1, "DUPLICATE_GEOMETRY",
         ["GND", "P52"], 0.615, 4, 5),
        ("bk7258-4L.epru", 2, 2, "SINGLE_HUB_FANOUT",
         ["$2N1272", "GND"], 0.974, 5, 4),
    ], divergent
    assert divergent[0][1]["duplicate_excess"] == 1
    assert divergent[0][1]["duplicate_sources"] == {"coincident_id": 1}
    # Top multi-hub cluster: largest distinct_geometry among the 7
    # MULTI_HUB_CLUSTER rows (unique maximum, 5; saved cluster C006).
    # Its per-board distinct_geometry_rank is 2, behind that board's
    # 13/13 single-hub fanout; no multi-hub cluster is rank-divergent.
    multi_hub = [(board, row) for board, rows in ledgers.items()
                 for row in rows
                 if row["hub_verdict"] == "MULTI_HUB_CLUSTER"]
    assert len(multi_hub) == 7
    assert all(row["findings_rank"] == row["distinct_geometry_rank"]
               for _, row in multi_hub)
    top_board, top = max(multi_hub,
                         key=lambda item: item[1]["distinct_geometry"])
    assert sum(row["distinct_geometry"] == top["distinct_geometry"]
               for _, row in multi_hub) == 1
    assert top_board == "candis-esp32s31-6L.epru", top_board
    assert top == {
        "findings": 5, "distinct_elements": 6, "distinct_geometry": 5,
        "hub_verdict": "MULTI_HUB_CLUSTER",
        "kind_pairs": {"LINE-PAD": 2, "PAD-PAD": 3},
        "nets": ["$14N62", "ESP32S31_VDD_SPI", "FLASH_CLK", "GND",
                 "GPIO36"],
        "clearance_min": 1.132, "clearance_max": 3.145,
        "findings_rank": 2, "distinct_geometry_rank": 2}, top


def test_float_rejects_bool_and_overflow():
    assert _float(True) == 0.0
    assert _float(False) == 0.0
    assert _float(10 ** 400) == 0.0
    assert _float("inf") == 0.0
    assert _float(float("nan")) == 0.0
    assert _float("2.5") == 2.5
    assert _float(None) == 0.0
    assert _float(True, 1.5) == 1.5


def test_annotate_malformed_clearance_does_not_raise():
    # clearance 内部唯一写入点是 round(d, 3)，但 annotate_dispositions
    # 是公开边界：畸形 clearance 不得抛错、不得把 True 当 1.0。
    for bad in (True, "x", 10 ** 400, float("inf")):
        finding = types.SimpleNamespace(level="HARD", detail={
            "kind_a": "POUR", "kind_b": "PAD", "clearance": bad})
        annotate_dispositions([finding], [])
        assert finding.detail["pour_outline_unresolved"] is True, bad
    finding = types.SimpleNamespace(level="HARD", detail={
        "kind_a": "POUR", "kind_b": "PAD", "clearance": 5.0})
    annotate_dispositions([finding], [])
    assert finding.detail["pour_outline_unresolved"] is False


def test_malformed_component_huge_int_counted_not_dropped():
    # Round RC (queue H step 74) 曾把 COMPONENT 超大 int 的
    # OverflowError 在构造 try 里捕获、整行丢弃并计
    # malformed_check3_component_inputs。Round RN 修 helper 后
    # 超大 int 与其余畸形形态同口径按字段计数；Round RS 起
    # 已计数畸形坐标整器件跳过（PAD 不进几何），计数键仍为
    # malformed_position_inputs，构造 try 丢弃键保留作防御，
    # 零畸形不新增键。
    from geotruth import cli
    clean = cli.check3(str(FIXTURE))
    assert "malformed_check3_component_inputs" not in clean, clean
    assert "malformed_position_inputs" not in clean, clean
    # 两行 COMPONENT 的 x 都改成 10**400：不抛错，逐坐标计 2，
    # 两器件整条跳过，PAD 全不进几何。
    baseline = _geometry_signature(FIXTURE)
    no_pad = [s for s in baseline if "kind='PAD'" not in s]
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), x=10 ** 400)
    assert _geometry_signature(_write_tmp(lines), stats) == no_pad
    assert stats["malformed_position_inputs"] == 2, stats
    assert "malformed_check3_component_inputs" not in stats, stats
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_position_inputs"] == 2, out
    assert "malformed_check3_component_inputs" not in out, out
    # 只坏一行：计 1（逐坐标计，不是一键布尔）。
    one = []
    hit = 0
    for line in _read_lines():
        head, body = _split(line)
        if head.get("type") == "COMPONENT" and hit == 0:
            body = dict(body, x=10 ** 400)
            line = _join(head, body)
            hit += 1
        one.append(line)
    assert hit == 1
    out = cli.check3(str(_write_tmp(one)))
    assert out["malformed_position_inputs"] == 1, out


def test_rn_check3_float_sites_overflow_and_overlong_strings():
    # Round RN（队列 H step 85）：check3 float 站点审计。
    # _transform_angle/_layer_id 的 math.isfinite(value) 守卫对
    # 超大 int（±10**400）本身抛 OverflowError：PAD/VIA/LINE/
    # 折线/POUR/LAYER 等未包裹调用方整批未捕获中断，COMPONENT
    # 靠构造 try 整行丢弃（口径不一致）。现先 float() 转换捕获
    # OverflowError 再判有限，按各字段既有畸形键计数回退。
    # 超长数字串/"1e999" 是字符串形态：严格 helper 不解析、计数
    # 回退；_float 则 float() 静默得 inf 后 isfinite 拒回默认。
    from geotruth import cli
    from geotruth.check3 import _layer_id, _transform_angle
    huge = 10 ** 400
    # helper 直调：±超大 int 计数回退，超大有限值照常接受不计数。
    for bad in (huge, -huge, "9" * 5000, "1e999", "-1e999"):
        stats = {}
        assert _transform_angle(bad, stats) == 0.0, bad
        assert stats == {"malformed_rotation_inputs": 1}, (bad, stats)
        stats = {}
        assert _layer_id(bad, stats, unset=None, fallback=0) == 0, bad
        assert stats == {"malformed_layer_id_inputs": 1}, (bad, stats)
        assert _layer_id(bad, {}, unset=None, fallback=None) is None, bad
    stats = {}
    assert _transform_angle(1e308, stats) == 1e308
    assert _transform_angle(10 ** 308, stats) == 1e308
    assert _layer_id(10 ** 308, stats) == 10 ** 308
    assert stats == {}, stats
    # _float 已守卫站点补 pin：负超大 int/超长串/±1e999 回默认。
    for bad in (-huge, "9" * 5000, "1e999", "-1e999", "nan"):
        assert _float(bad) == 0.0, bad
        assert _float(bad, 1.5) == 1.5, bad

    def mutate(types, field, value, netted=False):
        hits, out = 0, []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") in types and (
                    not netted or body.get("netName")):
                body = dict(body)
                body[field] = value
                line = _join(head, body)
                hits += 1
            out.append(line)
        return hits, out

    baseline = _geometry_signature(FIXTURE)
    # COMPONENT angle 超大 int：回退 0、几何同基线、计数 2。
    stats = _fresh_stats()
    lines = _mutate_components(_read_lines(), angle=-huge)
    assert _geometry_signature(_write_tmp(lines), stats) == baseline
    assert stats["malformed_rotation_inputs"] == 2, stats
    # PAD 三字段：padAngle 回退 0 几何同基线；centerX 回退 0；
    # layerId 回退未设 None。均逐条计数 4、不中断。
    for field, key, zero_value in (
            ("padAngle", "malformed_pad_angle_inputs", 0),
            ("centerX", "malformed_pad_center_inputs", 0),
            ("layerId", "malformed_layer_id_inputs", None)):
        zero_sig = _geometry_signature(
            _write_tmp(mutate(("PAD",), field, zero_value)[1]))
        if field == "centerX":
            # Round RT：中心畸形整 pad 跳过，非回退零中心。
            zero_sig = [x for x in baseline if "kind='PAD'" not in x]
        stats = _fresh_stats()
        hits, lines = mutate(("PAD",), field, huge)
        assert hits == 4, hits
        assert _geometry_signature(_write_tmp(lines), stats) == zero_sig
        assert stats[key] == 4, (field, stats)
    # LINE 三字段（7 条 netted）：width/layerId 回退 0 几何同
    # 合法 0；startX 回退 0 只断言计数与不中断。
    for field, key in (("width", "malformed_line_width_inputs"),
                       ("layerId", "malformed_layer_id_inputs")):
        zero_sig = _geometry_signature(
            _write_tmp(mutate(("LINE",), field, 0, netted=True)[1]))
        stats = _fresh_stats()
        hits, lines = mutate(("LINE",), field, huge, netted=True)
        assert hits == 7, hits
        assert _geometry_signature(_write_tmp(lines), stats) == zero_sig
        assert stats[key] == 7, (field, stats)
    stats = _fresh_stats()
    hits, lines = mutate(("LINE",), "startX", -huge, netted=True)
    _geometry_signature(_write_tmp(lines), stats)
    assert stats["malformed_line_endpoint_inputs"] == 7, stats
    # VIA：直径超大 int 回退 0 后该 VIA 跳过（同垃圾直径口径）；
    # centerX 超大 int 整 via 跳过（Round RU，非回退 0 保留）。
    # fixture 仅 1 条 netted VIA。
    stats = _fresh_stats()
    hits, lines = mutate(("VIA",), "viaDiameter", huge, netted=True)
    assert hits == 1, hits
    assert len(_geometry_signature(_write_tmp(lines), stats)) == \
        len(baseline) - 1
    assert stats["malformed_via_diameter_inputs"] == 1, stats
    stats = _fresh_stats()
    hits, lines = mutate(("VIA",), "centerX", huge, netted=True)
    assert len(_geometry_signature(_write_tmp(lines), stats)) == \
        len(baseline) - 1
    assert stats["malformed_via_center_inputs"] == 1, stats
    # 合成记录：POUR layerId 超大 int 被铜层门丢弃仍计数；
    # path token 超大 int 回退 0 计数 1；LAYER body layerId
    # 超大 int（无 head refs）回退 0、铜层未注册。
    def synth(layer_head, layer_body, records):
        return [_join({"type": "DOCHEAD", "ticket": 1},
                      {"docType": "PCB", "uuid": "u"}),
                _join(layer_head, layer_body)] + records

    refs_head = {"type": "LAYER", "ticket": 2, "id": '["LAYER",15]'}

    def pour(layer, path):
        return _join({"type": "POUR", "ticket": 3, "id": "p1"},
                     {"netName": "A", "layerId": layer, "path": path})

    good_path = [[0, 0, "L", 10, 0, "L", 10, 10]]
    stats = _fresh_stats()
    sig = _geometry_signature(_write_tmp(synth(
        refs_head, {"layerType": "TOP"}, [pour(huge, good_path)])), stats)
    assert sig == [] and stats["malformed_layer_id_inputs"] == 1, stats
    stats = _fresh_stats()
    sig = _geometry_signature(_write_tmp(synth(
        refs_head, {"layerType": "TOP"},
        [pour(15, [[huge, 0, "L", 10, 0, "L", 10, 10]])])), stats)
    assert len(sig) == 1, sig
    assert stats["malformed_path_token_inputs"] == 1, stats
    stats = _fresh_stats()
    sig = _geometry_signature(_write_tmp(synth(
        {"type": "LAYER", "ticket": 2, "id": "x"},
        {"layerType": "TOP", "layerId": huge},
        [pour(15, good_path)])), stats)
    assert sig == [] and stats["malformed_layer_id_inputs"] == 1, stats
    # cli 动态键在位且输出可 JSON 序列化（无 Infinity 裸值）。
    hits, lines = mutate(("LINE",), "layerId", huge, netted=True)
    out = cli.check3(str(_write_tmp(lines)))
    assert out["malformed_layer_id_inputs"] == 7, out
    json.dumps(out)


def test_rp_coordinate_bound_entry_clamp():
    # Round RP（step 87）：坐标/几何量 helper 传 bound=1e9，
    # 超界计数回退 0.0。角度站点 Round RR 起同钳制（见下）。
    stats = {}
    assert check3_mod._pad_center(1e9, stats) == 1e9
    assert check3_mod._pad_center(1e308, stats) is None  # Round RT 整 pad 跳过
    # Round RS：器件坐标超界返回 None 整器件跳过（非回退 0.0）。
    assert check3_mod._component_position(-1e308, stats) is None
    assert check3_mod._line_endpoint(1e9 + 1, stats) == 0.0
    assert check3_mod._polyline_token(1e308, stats) == 0.0
    assert stats == {"malformed_pad_center_inputs": 1,
                     "malformed_position_inputs": 1,
                     "malformed_line_endpoint_inputs": 1,
                     "malformed_path_token_inputs": 1}, stats
    assert check3_mod._transform_angle(1e308, stats) == 1e308
    # 无 bound 直调仍不钳制；生产角度站点传 bound（RR 测试）。


def test_rr_angle_bound_prevents_double_angle_overflow():
    # Round RR（step 89）：comp.angle+pad.angle 双角各 1e308
    # 相加溢出 inf，cos(radians(inf)) 抛 ValueError 中断整批；
    # 角度站点传 bound=1e9，超界计数回退 0.0，含界合法。
    stats = {}
    assert check3_mod._pad_angle(1e9, stats) == 1e9
    assert check3_mod._pad_angle(1e308, stats) == 0.0
    assert check3_mod._transform_angle(
        -1e308, stats, bound=check3_mod._COORDINATE_BOUND) == 0.0
    assert stats == {"malformed_pad_angle_inputs": 1,
                     "malformed_rotation_inputs": 1}, stats


def test_rs_malformed_component_position_skips_device():
    # Round RS（step 90）：回退 0.0 原点假阳性合成量化——改前
    # 双器件 x/y 畸形（junk/1e308）几何同合法零位，造 1 条假
    # FOREIGN_NET_SHORT（clearance 0.0）；仅 x 畸形造 3 条
    # （clearance -5.0/0.0）。现已计数畸形/超界坐标整器件跳过：
    # PAD_NET 不可解析、PAD 不进几何、假 SHORT 消除，计数逐
    # 坐标不变；None 未设仍回退 0.0 不计数（既有口径）。
    from geotruth import cli
    baseline = _geometry_signature(FIXTURE)
    no_pad = [s for s in baseline if "kind='PAD'" not in s]
    for changes, count in ((dict(x="junk", y=1e308), 4),
                           (dict(x="junk"), 2),
                           (dict(y=float("inf")), 2)):
        stats = _fresh_stats()
        lines = _mutate_components(_read_lines(), **changes)
        path = _write_tmp(lines)
        assert _geometry_signature(path, stats) == no_pad, changes
        assert stats["malformed_position_inputs"] == count, stats
        assert check_spacing(path) == [], changes
        out = cli.check3(str(path))
        assert out["malformed_position_inputs"] == count, out
        assert out["findings"] == [], out
    # helper 直调：None 未设 0.0 不计数；含界合法；畸形/超界 None。
    stats = {}
    assert check3_mod._component_position(None, stats) == 0.0
    assert check3_mod._component_position(1e9, stats) == 1e9
    assert stats == {}, stats
    for bad in ("1000", True, float("nan"), 10 ** 400, -1e308):
        assert check3_mod._component_position(bad, stats) is None, bad
    assert stats == {"malformed_position_inputs": 5}, stats
    # 同 id 畸形行不覆盖既有合法记录：复制首个 COMPONENT 行改
    # x 畸形追加在后，几何仍同基线，计数 +1。
    lines = _read_lines()
    comp = next(line for line in lines
                if _split(line)[0].get("type") == "COMPONENT")
    head, body = _split(comp)
    stats = _fresh_stats()
    dup = lines + [_join(head, dict(body, x="junk"))]
    assert _geometry_signature(_write_tmp(dup), stats) == baseline
    assert stats["malformed_position_inputs"] == 1, stats


def test_rt_malformed_pad_center_skips_pad_template_shared():
    # Round RT（step 91）：PAD 中心回退 0.0 搬器件原点合成
    # 量化——改前 fixture 全 pad 中心畸形几何同合法零中心、
    # 造 2 条假 FOREIGN_NET_SHORT，单 pad 定义畸形造 1 条；
    # 封装模板共享合成（1 模板 2 器件）一处 centerX 畸形
    # 计数 1、波及 2 器件造 2 条假 SHORT（clearance 0.0）。
    # 现已计数畸形/超界整 pad 定义跳过：各实例同失该 pad、
    # 假 SHORT 消除、计数逐坐标不变；None 未设仍回退 0.0
    # 不计数；同 id 畸形行不覆盖既有合法定义。
    from geotruth import cli
    baseline = _geometry_signature(FIXTURE)
    no_pad = [x for x in baseline if "kind='PAD'" not in x]

    def mutate_pads(**changes):
        out = []
        for line in _read_lines():
            head, body = _split(line)
            if head.get("type") == "PAD":
                body = dict(body); body.update(changes)
                line = _join(head, body)
            out.append(line)
        return out

    for changes, count in ((dict(centerX="junk", centerY=1e308), 8),
                           (dict(centerX="junk"), 4),
                           (dict(centerY=float("inf")), 4)):
        stats = _fresh_stats()
        path = _write_tmp(mutate_pads(**changes))
        assert _geometry_signature(path, stats) == no_pad, changes
        assert stats["malformed_pad_center_inputs"] == count, stats
        assert check_spacing(path) == [], changes
        out = cli.check3(str(path))
        assert out["malformed_pad_center_inputs"] == count, out
        assert out["findings"] == [], out
    # 模板共享：fp1 两 pad（中心 ∓30、40×40），c1/c2 共用。
    def synth(center_x=-30, extra=()):
        pad = {"centerY": 0, "layerId": 1, "plated": True,
               "defaultPad": {"width": 40, "height": 40,
                              "padType": "RECT"}}
        records = [
            ({"type": "DOCHEAD"}, {"docType": "FOOTPRINT", "uuid": "fp1"}),
            ({"type": "PAD", "id": "p1"}, dict(pad, centerX=center_x, num="1")),
            ({"type": "PAD", "id": "p2"}, dict(pad, centerX=30, num="2")),
        ] + list(extra) + [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
        ]
        for cid, x, n1, n2 in (("c1", 0, "A", "B"), ("c2", 1000, "C", "D")):
            records += [
                ({"type": "COMPONENT", "id": cid}, {"x": x, "y": 0}),
                ({"type": "ATTR"},
                 {"parentId": cid, "key": "Footprint", "value": "fp1"}),
                ({"type": "PAD_NET",
                  "id": json.dumps(["x", cid, "1", "p1"])}, {"padNet": n1}),
                ({"type": "PAD_NET",
                  "id": json.dumps(["x", cid, "2", "p2"])}, {"padNet": n2}),
            ]
        return _write_tmp([_join(h, b) for h, b in records])

    stats = _fresh_stats()
    els = load_elements(synth(), stats)
    assert len(els) == 4 and check_spacing(synth()) == []
    assert "malformed_pad_center_inputs" not in stats, stats
    # 一处畸形：计数 1，两实例同失 p1（剩 2 元素），无假 SHORT。
    stats = _fresh_stats()
    path = synth("junk")
    els = load_elements(path, stats)
    assert len(els) == 2, els
    assert stats["malformed_pad_center_inputs"] == 1, stats
    assert check_spacing(path) == []
    # None 未设：回退 0.0 不计数（既有口径，几何同合法零中心）。
    stats = _fresh_stats()
    assert len(load_elements(synth(None), stats)) == 4
    assert "malformed_pad_center_inputs" not in stats, stats
    # 同 id 畸形行不覆盖既有合法定义：计数 +1，几何不变。
    dup = ({"type": "PAD", "id": "p1"},
           {"centerX": "junk", "centerY": 0, "layerId": 1, "num": "1",
            "defaultPad": {"width": 40, "height": 40, "padType": "RECT"}})
    stats = _fresh_stats()
    els = load_elements(synth(extra=[dup]), stats)
    assert len(els) == 4, els
    assert stats["malformed_pad_center_inputs"] == 1, stats
    # helper 直调：None 未设 0.0 不计数；含界合法；畸形/超界 None。
    stats = {}
    assert check3_mod._pad_center(None, stats) == 0.0
    assert check3_mod._pad_center(1e9, stats) == 1e9
    assert stats == {}, stats
    for bad in ("1000", True, float("nan"), 10 ** 400, -1e308):
        assert check3_mod._pad_center(bad, stats) is None, bad
    assert stats == {"malformed_pad_center_inputs": 5}, stats


def test_ru_malformed_via_center_skips_via():
    # Round RU（step 92）：VIA 中心回退 0.0 搬原点合成量化——
    # 改前双过孔合成（A 网 (1000,1000)、B 网原点，直径 40）
    # A 中心畸形（junk/1e308）几何同合法零中心，造 1 条假
    # FOREIGN_NET_SHORT；仅 centerX 畸形搬到 (0,1000)。
    # 现已计数畸形/超界整 via 跳过：假 SHORT 消除、计数逐
    # 坐标不变；None 未设仍回退 0.0 不计数（既有口径）。
    from geotruth import cli

    def synth(cx, cy):
        records = [
            ({"type": "DOCHEAD"}, {"docType": "PCB"}),
            ({"type": "LAYER"}, {"layerId": 1, "layerType": "TOP"}),
            ({"type": "VIA", "id": "v1"},
             {"netName": "A", "centerX": cx, "centerY": cy,
              "viaDiameter": 40}),
            ({"type": "VIA", "id": "v2"},
             {"netName": "B", "centerX": 0, "centerY": 0,
              "viaDiameter": 40}),
        ]
        return _write_tmp([_join(h, b) for h, b in records])

    assert check_spacing(synth(1000, 1000)) == []
    for cx, cy, count in (("junk", 1e308, 2), ("junk", 1000, 1),
                          (1000, float("inf"), 1)):
        stats = _fresh_stats()
        path = synth(cx, cy)
        els = load_elements(path, stats)
        assert [(e.center, e.net) for e in els] == [((0.0, 0.0), "B")]
        assert stats["malformed_via_center_inputs"] == count, stats
        assert check_spacing(path) == []
        out = cli.check3(str(path))
        assert out["malformed_via_center_inputs"] == count, out
        assert out["findings"] == [], out
    # None 未设：回退 0.0 不计数（几何同合法零中心）。
    stats = _fresh_stats()
    assert len(load_elements(synth(None, None), stats)) == 2
    assert "malformed_via_center_inputs" not in stats, stats
    # helper 直调：None 未设 0.0 不计数；含界合法；畸形/超界 None。
    stats = {}
    assert check3_mod._via_center(None, stats) == 0.0
    assert check3_mod._via_center(1e9, stats) == 1e9
    assert stats == {}, stats
    for bad in ("1000", True, float("nan"), 10 ** 400, -1e308):
        assert check3_mod._via_center(bad, stats) is None, bad
    assert stats == {"malformed_via_center_inputs": 5}, stats


def test_ti_degenerate_geometry_sweep():
    # Round TI：check3 几何面新鲜横扫。零长 LINE width>0 此前
    # 整条静默丢弃（铜点漏报 SHORT，近零长却报）；共线
    # POUR 按零宽线假报 SHORT、<3 点多边形静默丢弃；空
    # 多边形 bbox/圆距 min() 裸崩。自交 bowtie 叶内判铜、
    # 凹口不判，此前已正确 pin 住。
    from geotruth.check3 import _distance, _element_bbox

    def board(records):
        lines = [
            _join({"type": "DOCHEAD"}, {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "id": '["LAYER",15]'},
                  {"layerType": "TOP"}),
        ]
        lines.extend(_join(head, body) for head, body in records)
        return _write_tmp(lines)

    via_b = ({"type": "VIA", "id": "v1"},
             {"netName": "B", "centerX": 5, "centerY": 0,
              "viaDiameter": 10})
    # 零长宽线 = 铜点：与异网 VIA 重叠报 SHORT；width=0 无铜不报。
    path = board([
        ({"type": "LINE", "id": "l1"},
         {"netName": "A", "startX": 0, "startY": 0, "endX": 0,
          "endY": 0, "layerId": 15, "width": 20}), via_b])
    assert "FOREIGN_NET_SHORT" in _kinds(check_spacing(path))
    path = board([
        ({"type": "LINE", "id": "l1"},
         {"netName": "A", "startX": 0, "startY": 0, "endX": 0,
          "endY": 0, "layerId": 15, "width": 0}), via_b])
    assert check_spacing(path) == []

    # 共线 POUR 零面积：不进几何、不假报，计数披露；
    # <3 点多边形同计数。cli 动态键非零才出现。
    stats = {}
    path = board([
        ({"type": "POUR", "id": "p1"},
         {"netName": "A", "layerId": 15,
          "path": [[0, 0, "L", 100, 0, "L", 200, 0]]}),
        ({"type": "POLY", "id": "p2"},
         {"netName": "A", "layerId": 15, "path": [[0, 0, "L", 100, 0]]}),
        ({"type": "LINE", "id": "l1"},
         {"netName": "B", "startX": 50, "startY": -50, "endX": 50,
          "endY": 50, "layerId": 15, "width": 0})])
    assert check_spacing(path, stats=stats) == []
    assert stats["malformed_degenerate_polygon_inputs"] == 2, stats
    from geotruth import cli
    assert cli.check3(str(path))[
        "malformed_degenerate_polygon_inputs"] == 2
    assert "malformed_degenerate_polygon_inputs" not in cli.check3(
        str(FIXTURE))

    # bowtie 自交：叶内 VIA 报 SHORT、凹口不报。
    for xy, expect in (((20, 50), True), ((50, 20), False)):
        path = board([
            ({"type": "POUR", "id": "p1"},
             {"netName": "A", "layerId": 15,
              "path": [[0, 0, "L", 100, 100, "L", 100, 0,
                        "L", 0, 100]]}),
            ({"type": "VIA", "id": "v1"},
             {"netName": "B", "centerX": xy[0], "centerY": xy[1],
              "viaDiameter": 2})])
        assert ("FOREIGN_NET_SHORT" in _kinds(check_spacing(path))
                ) is expect, xy

    # 空/单点多边形守卫：不崩、距离 inf/点距。
    empty = Polygon("A", (), 15, "p", "POUR", (15,))
    assert _element_bbox(empty) == (0.0, 0.0, 0.0, 0.0)
    assert empty.center() == (0.0, 0.0)
    assert _distance(empty, Circle("B", (0, 0), 5, None, "v",
                                   "VIA", (15,))) == float("inf")
    assert scan_elements([empty]) == []


def test_tk_layer_table_order_and_stackup_sweep():
    # Round TK：层叠面横扫。LAYER 记录在几何之后时 POUR 被
    # 入场门静默丢弃、VIA 只覆盖已见铜层，漏报 SHORT；
    # 同 id 改定义为丝印后 copper_ids 只增不减仍按铜判定；
    # 丝印层带网 LINE 经 layer 回退假报 SHORT（POLY 已门控）；
    # layerType 小写 "top" 非铜致口径分裂。现层表预扫顺序
    # 无关、显式类型后写胜、大小写归一、已知非铜层 LINE 门控。
    pcb = _join({"type": "DOCHEAD"}, {"docType": "PCB"})

    def layer(i, ty):
        return _join({"type": "LAYER", "id": f'["LAYER",{i}]'},
                     {"layerId": i, "layerType": ty})

    def line(i, net, lay, y=50):
        return _join({"type": "LINE", "id": i},
                     {"netName": net, "layerId": lay, "startX": 0,
                      "startY": y, "endX": 100, "endY": y, "width": 10})

    pour = _join({"type": "POUR", "id": "p1"},
                 {"netName": "GND", "layerId": 15,
                  "path": [[0, 0, "L", 100, 0, "L", 100, 100,
                            "L", 0, 100]]})
    via = _join({"type": "VIA", "id": "v1"},
                {"netName": "GND", "centerX": 50, "centerY": 50,
                 "viaDiameter": 20})
    # POUR/VIA 在 LAYER 之前：与层表在前同判 SHORT。
    for recs in ([pcb, pour, line("l1", "VCC", 15), layer(15, "SIGNAL")],
                 [pcb, layer(15, "SIGNAL"), pour, line("l1", "VCC", 15)],
                 [pcb, via, line("l1", "VCC", 2), layer(1, "TOP"),
                  layer(2, "BOTTOM")],
                 [pcb, layer(1, "TOP"), via, line("l1", "VCC", 2),
                  layer(2, "BOTTOM")]):
        kinds = _kinds(check_spacing(_write_tmp(recs)))
        assert kinds == ["FOREIGN_NET_SHORT"], kinds
    # 异层重叠不报（顺序无关的另一面）。
    recs = [pcb, line("a", "GND", 1), line("b", "VCC", 2),
            layer(1, "TOP"), layer(2, "BOTTOM")]
    assert check_spacing(_write_tmp(recs)) == []
    # 同 id 后写显式非铜类型撤销铜资格；畸形后写不撤销。
    recs = [pcb, layer(1, "TOP"), layer(1, "TOP_SILK"),
            line("a", "GND", 1), line("b", "VCC", 1)]
    assert check_spacing(_write_tmp(recs)) == []
    recs = [pcb, layer(1, "TOP"), layer(1, 123),
            line("a", "GND", 1), line("b", "VCC", 1)]
    assert _kinds(check_spacing(_write_tmp(recs))) == \
        ["FOREIGN_NET_SHORT"]
    # 丝印层带网 LINE 不进几何；无层表旧档维持回退判定。
    recs = [pcb, layer(3, "TOP_SILK"), line("a", "GND", 3),
            line("b", "VCC", 3)]
    assert load_elements(_write_tmp(recs)) == []
    recs = [pcb, line("a", "GND", 1), line("b", "VCC", 1)]
    assert _kinds(check_spacing(_write_tmp(recs))) == \
        ["FOREIGN_NET_SHORT"]
    # layerType 大小写/空白归一为铜。
    recs = [pcb, layer(1, " top "), line("a", "GND", 1),
            line("b", "VCC", 1)]
    els = load_elements(_write_tmp(recs))
    assert [e.layers for e in els] == [(1,), (1,)], els


def test_tl_layer_before_dochead():
    # Round TL（TK 交叉残留）：LAYER 在 PCB DOCHEAD 之前此前
    # 被层表预扫跳过，丝印层经回退按铜假报 SHORT；现位置无关。
    pcb = _join({"type": "DOCHEAD"}, {"docType": "PCB"})

    def layer(i, ty):
        return _join({"type": "LAYER", "id": f'["LAYER",{i}]'},
                     {"layerId": i, "layerType": ty})

    def line(i, net, lay):
        return _join({"type": "LINE", "id": i},
                     {"netName": net, "layerId": lay, "startX": 0,
                      "startY": 50, "endX": 100, "endY": 50,
                      "width": 10})

    recs = [layer(3, "TOP_SILK"), pcb,
            line("a", "GND", 3), line("b", "VCC", 3)]
    assert check_spacing(_write_tmp(recs)) == []
    recs = [layer(1, "TOP"), pcb, line("a", "GND", 1), line("b", "VCC", 1)]
    assert _kinds(check_spacing(_write_tmp(recs))) == \
        ["FOREIGN_NET_SHORT"]


def test_tm_spacing_band_same_net_arc_and_threshold_sweep():
    # Round TM：同网大小写/空白变体不假报 SHORT；阈值边缘
    # 6.0 不报、5.999 报；inf/nan/负/bool 阈值统一 ValueError；
    # 大半径弧采样弦高自适应，弧帽区真接触不漏、假接触不报。
    def seg(net, y=0.0, pid=None):
        return Segment(net, (0.0, y), (100.0, y), 1,
                       pid or "s" + net, "LINE", (), 0.0)

    assert scan_elements([seg("GND"), seg("gnd")]) == []
    assert scan_elements([seg("GND"), seg(" GND")]) == []
    assert _kinds(scan_elements([seg("A"), seg("B", 5.999)])) == \
        ["SPACING_VIOLATION"]
    assert scan_elements([seg("A"), seg("B", 6.0)]) == []
    for bad in (float("inf"), float("nan"), -1.0, True, "6"):
        for kwargs in ({"min_spacing": bad}, {"pour_clearance": bad}):
            try:
                scan_elements([seg("A"), seg("B")], **kwargs)
            except ValueError:
                pass
            else:
                raise AssertionError(f"should reject {kwargs}")
    # r=10000 mil、扫角 10°：固定 5° 步长弦高约 9.5 mil。
    pts = check3_mod._arc_samples((0.0, 0.0), (1743.115, 0.0), -10.0)
    assert len(pts) > 10, len(pts)
    pour = Polygon("GND", tuple(
        [(0.0, 0.0)] + pts + [(1743.115, -500.0), (0.0, -500.0)]),
        1, "pour-tm", "POUR", ())
    # x=436 处真弧 y≈28.6、内侧在弧下：y=28 真接触须报 SHORT
    # （改前零 finding），y=24 同理（改前只报间距 4.697）。
    for y in (24.0, 28.0):
        hits = scan_elements([pour, Segment(
            "VCC", (430.0, y), (442.0, y), 1, "l-tm", "LINE", (), 0.0)])
        assert _kinds(hits) == ["FOREIGN_NET_SHORT"], (y, hits)
    # Round TN（TM 交叉残留）：网名皆空/纯空白不算同网
    # 豁免，未声明网络接触照报 SHORT；弧采样步数封顶
    # 8192，超大半径弦高保证随封顶退化（注释已限定）。
    assert _kinds(scan_elements(
        [seg("", pid="e1"), seg("  ", pid="e2")])) == \
        ["FOREIGN_NET_SHORT"]
    capped = check3_mod._arc_samples(
        (0.0, 0.0), (10000000.0, 0.0), -10.0)
    assert len(capped) <= check3_mod._ARC_MAX_STEPS + 1, len(capped)


def test_tq_ellipse_pad_and_full_circle_arc():
    # Round TQ：ELLIPSE 宽≠高此前整条丢弃铜皮不可见；
    # 整圆 ARC 半径不可恢复计数披露不猜。
    pad = check3_mod._PadDef(
        center_x=0, center_y=0, width=200, height=50, angle=0,
        layer=1, number="1", plated=True, hole_diameter=None,
        shape="ELLIPSE")
    comp = check3_mod._Component(x=0, y=0, angle=0, mirror=False)
    element = check3_mod._pad_element("GND", pad, comp, (1,), "p1")
    assert isinstance(element, Polygon), element
    xs = [p[0] for p in element.points]
    ys = [p[1] for p in element.points]
    assert max(xs) == 100.0 and max(ys) == 25.0, element.points
    # 异网线穿椭圆长轴端判 SHORT，远离短轴外不报。
    hits = scan_elements([
        element,
        Segment("VCC", (90.0, 0.0), (110.0, 0.0), 1, "w1",
                "LINE", (1,))])
    assert _kinds(hits) == ["FOREIGN_NET_SHORT"], hits
    # 孔两向吞全椭圆无铜；只吞一向仍有铜。
    pad.hole_width, pad.hole_height = 200, 50
    assert check3_mod._pad_element(
        "GND", pad, comp, (1,), "p1") is None
    pad.hole_height = 10
    assert check3_mod._pad_element(
        "GND", pad, comp, (1,), "p1") is not None
    # 整圆 ARC 计数；270° 弧照常采样不计数。
    stats = {}
    assert check3_mod._parse_polyline(
        [10, 0, "ARC", 360, 10, 0], stats) is None
    assert stats == {"unsupported_full_circle_arc_inputs": 1}, stats
    stats = {}
    points = check3_mod._parse_polyline(
        [10, 0, "ARC", 270, 0, -10, "L", 0, 0], stats)
    assert points is not None and stats == {}, (points, stats)


def test_tt_pour_hole_and_island_rings():
    # Round TT：POUR 多环 path 此前只取首环，洞环
    # 丢弃致落洞内异网假报、并列岛铜漏报。现按
    # 包含深度分类外环/洞环/岛；bowtie 奇偶口径
    # 不变（TI pin 仍在）。
    def ring(x0, y0, x1, y1):
        return [x0, y0, "L", x1, y0, "L", x1, y1, "L", x0, y1]

    def doc(rings, via_xy):
        return [
            _join({"type": "DOCHEAD", "ticket": 1},
                  {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "ticket": 2,
                   "id": '["LAYER",1]'}, {"layerType": "TOP"}),
            _join({"type": "POUR", "ticket": 3, "id": "p1"},
                  {"netName": "GND", "layerId": 1,
                   "path": rings}),
            _join({"type": "VIA", "ticket": 4, "id": "v1"},
                  {"netName": "VCC", "layerId": 1,
                   "centerX": via_xy[0], "centerY": via_xy[1],
                   "viaDiameter": 10, "holeDiameter": 4})]

    outer = ring(0, 0, 100, 100)
    hole = ring(40, 40, 60, 60)
    island = ring(200, 0, 260, 60)
    from geotruth.check3 import load_elements, scan_elements
    # via 落洞心：到洞边 10 - 半径 5 = 间距 5，
    # 是 SPACING 不是 SHORT。
    elements = load_elements(_write_tmp(doc([outer, hole],
                                            (50, 50))))
    pours = [e for e in elements if e.kind == "POUR"]
    assert len(pours) == 1 and len(pours[0].holes) == 1
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    # via 压洞边铜：真接触 HARD。
    elements = load_elements(_write_tmp(doc([outer, hole],
                                            (50, 34))))
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # 并列岛环成第二元素，岛上 via 被看见。
    elements = load_elements(_write_tmp(doc([outer, island],
                                            (230, 30))))
    assert len([e for e in elements
                if e.kind == "POUR"]) == 2
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    # 洞外铜内 via 口径不变。
    elements = load_elements(_write_tmp(doc([outer, hole],
                                            (20, 50))))
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings


def test_tu_poly_fill_duplicate_ring_parity():
    # Round TU：POLY/FILL/POUR 多环 path 重复环
    # 此前按包含深度互判——重复外环两环深度皆
    # 奇整铜消失（异网 via 落铜内零 finding）、
    # 重复洞环深度变偶成铜假报 HARD。现按规范
    # 签名（旋转/反向不变）去重后分类；岛中洞
    # 奇偶口径三 kind 同 pin。
    def ring(x0, y0, x1, y1):
        return [x0, y0, "L", x1, y0, "L", x1, y1, "L", x0, y1]

    def doc(kind, rings, via_xy):
        return [
            _join({"type": "DOCHEAD", "ticket": 1},
                  {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "ticket": 2,
                   "id": '["LAYER",1]'}, {"layerType": "TOP"}),
            _join({"type": kind, "ticket": 3, "id": "p1"},
                  {"netName": "GND", "layerId": 1,
                   "path": rings}),
            _join({"type": "VIA", "ticket": 4, "id": "v1"},
                  {"netName": "VCC", "layerId": 1,
                   "centerX": via_xy[0], "centerY": via_xy[1],
                   "viaDiameter": 10, "holeDiameter": 4})]

    from geotruth.check3 import load_elements, scan_elements
    outer = ring(0, 0, 100, 100)
    hole = ring(40, 40, 60, 60)
    for kind in ("POUR", "POLY", "FILL"):
        # 重复外环（含反向变体）：铜不消失。
        for rings in ([outer, outer],
                      [outer, list(reversed(outer))]):
            elements = load_elements(
                _write_tmp(doc(kind, rings, (50, 50))))
            polys = [e for e in elements if e.kind == kind]
            assert len(polys) == 1, (kind, elements)
            findings = scan_elements(elements, 6.0, 6.0)
            assert [(f.kind,) for f in findings] == [
                ("FOREIGN_NET_SHORT",)], (kind, findings)
        # 重复洞环：洞不变成铜，落洞心只报间距。
        elements = load_elements(
            _write_tmp(doc(kind, [outer, hole, hole],
                           (50, 50))))
        polys = [e for e in elements if e.kind == kind]
        assert len(polys) == 1 and len(polys[0].holes) == 1
        findings = scan_elements(elements, 6.0, 6.0)
        assert [(f.kind, f.level) for f in findings] == [
            ("SPACING_VIOLATION", "HARD")], (kind, findings)
        # 岛在洞内：岛铜被看见，via 落岛心报接触。
        elements = load_elements(_write_tmp(doc(
            kind, [outer, hole, ring(45, 45, 55, 55)],
            (50, 50))))
        polys = [e for e in elements if e.kind == kind]
        assert len(polys) == 2, (kind, elements)
        findings = scan_elements(elements, 6.0, 6.0)
        assert ("FOREIGN_NET_SHORT", "HARD") in [
            (f.kind, f.level) for f in findings], findings
    # TT 交叉残留：相交环重叠区同记录重复
    # finding 去重只留一条。POUR 并集口径
    # （TY/TZ 仲裁）：via 完整包住于外环余量
    # 达标，第二环内部边 HARD 不压 WARN，
    # 两序同判 WARN（旧 pin HARD 依赖仲裁后
    # 置的逆序 bug）；POLY/FILL 无 margin 降
    # 级，仍 HARD。
    for kind in ("POUR", "POLY", "FILL"):
        elements = load_elements(_write_tmp(doc(
            kind, [outer, ring(40, 40, 160, 60)], (50, 50))))
        findings = scan_elements(elements, 6.0, 6.0)
        shorts = [f for f in findings
                  if f.kind == "FOREIGN_NET_SHORT"]
        assert len(shorts) == 1, (kind, findings)
        assert shorts[0].level == (
            "WARN" if kind == "POUR" else "HARD"), \
            (kind, findings)
    # TT 交叉残留：多环部分退化环逐环计数，
    # 有效环照常进几何。
    stats = {}
    elements = load_elements(
        _write_tmp(doc("POUR", [outer, ring(0, 0, 100, 0),
                                [0, 0, "L", 50, 0]],
                       (50, 50))), stats)
    assert stats["malformed_degenerate_polygon_inputs"] == 2, \
        stats
    assert len([e for e in elements
                if e.kind == "POUR"]) == 1, elements


def test_tv_arc_poly_ring_parity_and_key():
    # Round TV：弧线 POLY/POUR/FILL path 多环奇偶
    # 复核。弧外环+弧洞环分类（洞内异网只报间距、
    # 弧帽铜区异网报接触）；重复弧环（反向/分段弧
    # 表示）去重奇偶不变；大弧采样环签名与包含判
    # 定不再 O(n²)（Booth 最小旋转+边 y 扫掠，与
    # 枚举/逐点语义等价，随机等价探针已验）。
    def doc(kind, rings, via_xy):
        return [
            _join({"type": "DOCHEAD", "ticket": 1},
                  {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "ticket": 2,
                   "id": '["LAYER",1]'}, {"layerType": "TOP"}),
            _join({"type": kind, "ticket": 3, "id": "p1"},
                  {"netName": "GND", "layerId": 1,
                   "path": rings}),
            _join({"type": "VIA", "ticket": 4, "id": "v1"},
                  {"netName": "VCC", "layerId": 1,
                   "centerX": via_xy[0], "centerY": via_xy[1],
                   "viaDiameter": 10, "holeDiameter": 4})]

    from geotruth.check3 import (_parse_polygon_rings,
                                 _polygon_key,
                                 _ring_contains_all,
                                 load_elements, scan_elements)
    # 半圆弧外环（弧帽在 y<0）+ 方洞环。
    outer_arc = [0, 0, "ARC", 180, 200, 0, "L", 0, 0]
    hole = [90, -60, "L", 110, -60, "L", 110, -40,
            "L", 90, -40]
    for kind in ("POUR", "POLY", "FILL"):
        elements = load_elements(_write_tmp(
            doc(kind, [outer_arc, hole], (100, -50))))
        polys = [e for e in elements if e.kind == kind]
        assert len(polys) == 1 and len(polys[0].holes) == 1, \
            (kind, elements)
        findings = scan_elements(elements, 6.0, 6.0)
        assert [(f.kind, f.level) for f in findings] == [
            ("SPACING_VIOLATION", "HARD")], (kind, findings)
        # via 落弧帽铜区（洞外）：接触报 SHORT。
        elements = load_elements(_write_tmp(
            doc(kind, [outer_arc, hole], (100, -90))))
        findings = scan_elements(elements, 6.0, 6.0)
        # 接触必报（POUR 降级与否随 margin 既有
        # 口径，本 pin 只钉弧帽铜区被看见）。
        assert "FOREIGN_NET_SHORT" in [
            f.kind for f in findings], (kind, findings)
        # 重复弧外环（反向弧表示）：去重、铜不消失。
        reversed_arc = [200, 0, "ARC", -180, 0, 0,
                        "L", 200, 0]
        elements = load_elements(_write_tmp(doc(
            kind, [outer_arc, reversed_arc], (100, -50))))
        polys = [e for e in elements if e.kind == kind]
        assert len(polys) == 1, (kind, elements)
        findings = scan_elements(elements, 6.0, 6.0)
        assert "FOREIGN_NET_SHORT" in [
            f.kind for f in findings], (kind, findings)
    # 分段弧表示与整弧签名一致（采样确定性）。
    rings = _parse_polygon_rings([
        [0, 0, "ARC", 180, 100, 0, "L", 0, 0],
        [0, 0, "ARC", 90, 50, -50, "ARC", 90, 100, 0,
         "L", 0, 0]])
    assert _polygon_key(tuple(rings[0])) == \
        _polygon_key(tuple(rings[1]))
    # 大弧洞环包含判定语义与逐点一致（性能口径
    # 见 _ring_contains_all 注释）。
    big = _parse_polygon_rings([
        [0, 0, "ARC", 180, 200000, 0, "L", 0, 0],
        [50000, -1000, "ARC", 180, 150000, -1000,
         "L", 50000, -1000]])
    assert _ring_contains_all(big[1], big[0]) is True
    assert _ring_contains_all(big[0], big[1]) is False
    # TU 交叉残留一：四层嵌套（外环/洞/岛/岛洞）
    # 洞环只挂最近偶深度祖先——岛洞挂岛环不双挂
    # 外环，岛洞内异网只报间距、岛铜异网只报一
    # 条 HARD（此前双挂假 SHORT+重复 HARD）。
    def sq(x0, y0, x1, y1):
        return [x0, y0, "L", x1, y0, "L", x1, y1, "L", x0, y1]

    four = [sq(0, 0, 200, 200), sq(40, 40, 160, 160),
            sq(70, 70, 130, 130), sq(90, 90, 110, 110)]
    elements = load_elements(_write_tmp(
        doc("POUR", four, (100, 100))))
    polys = [e for e in elements if e.kind == "POUR"]
    assert [(len(e.points), len(e.holes))
            for e in polys] == [(4, 1), (4, 1)], polys
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    elements = load_elements(_write_tmp(
        doc("POUR", four, (80, 100))))
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # TU 交叉残留二：finding 去重键带层标识——同
    # primitive_id 的 POUR 复用在两铜层，异网 via
    # 两层各报一条（此前去重吞成一条）。
    lines = [
        _join({"type": "DOCHEAD", "ticket": 1},
              {"docType": "PCB", "uuid": "u"}),
        _join({"type": "LAYER", "ticket": 2,
               "id": '["LAYER",1]'}, {"layerType": "TOP"}),
        _join({"type": "LAYER", "ticket": 3,
               "id": '["LAYER",2]'}, {"layerType": "BOTTOM"}),
        _join({"type": "POUR", "ticket": 4, "id": "p1"},
              {"netName": "GND", "layerId": 1,
               "path": [sq(0, 0, 200, 200)]}),
        _join({"type": "POUR", "ticket": 5, "id": "p1"},
              {"netName": "GND", "layerId": 2,
               "path": [sq(0, 0, 200, 200)]}),
        _join({"type": "VIA", "ticket": 6, "id": "v1"},
              {"netName": "VCC", "layerId": 1,
               "centerX": 100, "centerY": 100,
               "viaDiameter": 10, "holeDiameter": 4})]
    elements = load_elements(_write_tmp(lines))
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN"),
        ("FOREIGN_NET_SHORT", "WARN")], findings
    assert sorted(
        f.detail["layer_a"] for f in findings) == [1, 2]


def test_tw_intersecting_ring_disclosure():
    # Round TW：check3 相交（非嵌套）多环奇偶
    # 复核。部分重叠环包含深度分类不可靠（第二
    # 环既非洞亦非岛、按并集铜判），此前零披
    # 露；现逐对严格边交叉计动态键
    # intersecting_polygon_ring_inputs 并接 cli
    # 输出，判定口径不变。嵌套洞环、共享边环、
    # 并列岛不计。
    def ring(x0, y0, x1, y1):
        return [x0, y0, "L", x1, y0, "L", x1, y1, "L", x0, y1]

    def doc(kind, rings, via_xy):
        return [
            _join({"type": "DOCHEAD", "ticket": 1},
                  {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "ticket": 2,
                   "id": '["LAYER",1]'}, {"layerType": "TOP"}),
            _join({"type": kind, "ticket": 3, "id": "p1"},
                  {"netName": "GND", "layerId": 1,
                   "path": rings}),
            _join({"type": "VIA", "ticket": 4, "id": "v1"},
                  {"netName": "VCC", "layerId": 1,
                   "centerX": via_xy[0], "centerY": via_xy[1],
                   "viaDiameter": 10, "holeDiameter": 4})]

    from geotruth.check3 import load_elements, scan_elements
    outer = ring(0, 0, 100, 100)
    for kind in ("POUR", "POLY", "FILL"):
        # 部分重叠第二环：计一对，重叠区 via 并
        # 集口径只报一条（TU 去重 pin 不变）。
        stats = {}
        elements = load_elements(
            _write_tmp(doc(kind, [outer, ring(40, 40, 160, 60)],
                           (50, 50))), stats)
        assert stats == {
            "intersecting_polygon_ring_inputs": 1}, stats
        findings = scan_elements(elements, 6.0, 6.0)
        assert len([f for f in findings
                    if f.kind == "FOREIGN_NET_SHORT"]) == 1, \
            findings
        # 洞环跨外环边界（部分在外）：同样计一。
        stats = {}
        load_elements(
            _write_tmp(doc(kind, [outer, ring(80, 40, 140, 60)],
                           (50, 50))), stats)
        assert stats == {
            "intersecting_polygon_ring_inputs": 1}, stats
    # 嵌套洞环/共享边环/并列岛不计。
    for rings in ([outer, ring(40, 40, 60, 60)],
                  [outer, ring(100, 0, 200, 100)],
                  [outer, ring(200, 0, 260, 60)]):
        stats = {}
        load_elements(
            _write_tmp(doc("POUR", rings, (50, 50))), stats)
        assert stats == {}, stats


def test_tx_intersecting_ring_finding_attribution():
    # Round TX：相交环并集口径与洞环跨界 finding
    # 归因。异网元素落一环内（SHORT）又近另一环
    # 边（SPACING）此前两条并存重复归因，现同记
    # 录同异网元素跨 kind 只留最强一条。洞环跨外
    # 环边界时环外部分按并集铜判（TW 披露口径不
    # 变），但只报一条不叠加 SPACING。
    def ring(x0, y0, x1, y1):
        return [x0, y0, "L", x1, y0, "L", x1, y1, "L", x0, y1]

    def doc(rings, via_xy):
        return [
            _join({"type": "DOCHEAD", "ticket": 1},
                  {"docType": "PCB", "uuid": "u"}),
            _join({"type": "LAYER", "ticket": 2,
                   "id": '["LAYER",1]'}, {"layerType": "TOP"}),
            _join({"type": "POLY", "ticket": 3, "id": "p1"},
                  {"netName": "GND", "layerId": 1,
                   "path": rings}),
            _join({"type": "VIA", "ticket": 4, "id": "v1"},
                  {"netName": "VCC", "layerId": 1,
                   "centerX": via_xy[0], "centerY": via_xy[1],
                   "viaDiameter": 10, "holeDiameter": 4})]

    from geotruth.check3 import load_elements, scan_elements
    outer = ring(0, 0, 100, 100)
    # via 落外环内、距相交第二环边 3 mil：只留
    # SHORT 一条。
    stats = {}
    elements = load_elements(
        _write_tmp(doc([outer, ring(50, 0, 150, 100)],
                       (42, 50))), stats)
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # 洞环跨界、via 落环外部分：并集口径一条
    # SHORT，相交披露计数在位。
    stats = {}
    elements = load_elements(
        _write_tmp(doc([outer, ring(80, 40, 120, 60)],
                       (110, 50))), stats)
    assert stats == {
        "intersecting_polygon_ring_inputs": 1}, stats
    findings = scan_elements(elements, 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings

def test_ty_pour_margin_multiring_attribution():
    # Round TY：相交环 POUR margin 多环归因与并
    # 集/XOR 口径边界。Polygon 元素 margin 此前
    # 只取顶点距：边跨凹口/洞环、整洞环被包住时
    # 假降 WARN，现边段距 + 铜边顶点落元素内判
    # 未包住。同记录相交多环并集下元素完整包住
    # 于一环余量达标时，另一环内部边 HARD 归因
    # 不再压过 WARN；异记录各报不变。
    from geotruth.check3 import Circle, Polygon, scan_elements
    concave = Polygon(
        "GND",
        ((0, 0), (100, 0), (100, 30), (40, 30), (40, 70),
         (100, 70), (100, 100), (0, 100)),
        1, "p1", "POUR", (1,))
    pad = Polygon(
        "VCC", ((60, 10), (90, 10), (90, 90), (60, 90)),
        1, "pad1", "PAD", (1,))
    findings = scan_elements([concave, pad], 6.0, 6.0)
    assert [(f.kind, f.level,
             f.detail["containment_margin"])
            for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD", 0.0)], findings
    holed = Polygon(
        "GND", ((0, 0), (200, 0), (200, 200), (0, 200)),
        1, "p2", "POUR", (1,),
        holes=(((80, 80), (120, 80), (120, 120),
                (80, 120)),))
    for pad_points, margin in (
            # 整洞环被焊盘包住：未完整包住。
            (((60, 60), (140, 60), (140, 140), (60, 140)),
             None),
            # 焊盘条跨洞环：边段距为 0。
            (((60, 95), (140, 95), (140, 105), (60, 105)),
             0.0)):
        pad = Polygon("VCC", pad_points, 1, "pad2", "PAD",
                      (1,))
        findings = scan_elements([holed, pad], 6.0, 6.0)
        assert [(f.kind, f.level,
                 f.detail["containment_margin"])
                for f in findings] == [
            ("FOREIGN_NET_SHORT", "HARD", margin)], findings
    # 完整包住对照：margin 边距口径不变、仍 WARN。
    pad = Polygon(
        "VCC", ((20, 20), (40, 20), (40, 40), (20, 40)),
        1, "pad3", "PAD", (1,))
    findings = scan_elements([holed, pad], 6.0, 6.0)
    assert [(f.kind, f.level,
             f.detail["containment_margin"],
             f.detail["tag"]) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN", 20.0,
         "pour-clearance-assumed")], findings
    # 同记录相交双环：via 包住于一环余量达标，
    # 另一环内部边归因不压 WARN；落并集外缘仍
    # HARD。异记录同几何两条各报。
    ring_a = Polygon(
        "GND", ((0, 0), (100, 0), (100, 100), (0, 100)),
        1, "p3", "POUR", (1,))
    ring_b = Polygon(
        "GND", ((50, 0), (150, 0), (150, 100), (50, 100)),
        1, "p3", "POUR", (1,))
    for x, level, margin in ((90, "WARN", 35.0),
                             (105, "WARN", 40.0),
                             (145, "HARD", 0.0)):
        via = Circle("VCC", (x, 50), 5, 1, "v1", "VIA",
                     (1,))
        findings = scan_elements(
            [ring_a, ring_b, via], 6.0, 6.0)
        assert [(f.kind, f.level,
                 f.detail["containment_margin"])
                for f in findings] == [
            ("FOREIGN_NET_SHORT", level, margin)], findings
    ring_b2 = Polygon(
        "GND", ((50, 0), (150, 0), (150, 100), (50, 100)),
        1, "p4", "POUR", (1,))
    via = Circle("VCC", (95, 50), 5, 1, "v1", "VIA", (1,))
    findings = scan_elements([ring_a, ring_b2, via], 6.0, 6.0)
    assert sorted(
        (f.level, f.detail["pour_id"]) for f in findings
    ) == [("HARD", "p3"), ("WARN", "p4")], findings


def test_tz_pour_margin_arc_circle_and_element_holes():
    # Round TZ：POUR margin 弧边/圆元素多环归因。
    # 异网多边形带洞时 margin 此前只算外环边到
    # 铜边距离：pour 洞环落元素洞内、与元素洞边
    # 仅 2 mil 时 margin 误报 42 mil 假降 WARN，
    # anti-pad 实际挖不出。现元素洞环边同入段
    # 距；洞边余量达标仍 WARN。圆元素 margin 到
    # 最近铜边（洞环）计，口径 pin 锁定。
    from geotruth.check3 import Circle, Polygon, scan_elements
    donut = Polygon(
        "VCC", ((0, 0), (100, 0), (100, 100), (0, 100)),
        1, "pad1", "PAD", (1,),
        holes=(((40, 40), (60, 40), (60, 60), (40, 60)),))
    for hole, level, margin in (
            (((42, 42), (58, 42), (58, 58), (42, 58)),
             "HARD", 2.0),
            (((48, 48), (52, 48), (52, 52), (48, 52)),
             "WARN", 8.0)):
        pour = Polygon(
            "GND",
            ((-50, -50), (150, -50), (150, 150),
             (-50, 150)),
            1, "p1", "POUR", (1,), holes=(hole,))
        findings = scan_elements([pour, donut], 6.0, 6.0)
        assert [(f.kind, f.level,
                 f.detail["containment_margin"])
                for f in findings] == [
            ("FOREIGN_NET_SHORT", level, margin)], findings
    pour = Polygon(
        "GND", ((-50, -50), (150, -50), (150, 150),
                (-50, 150)),
        1, "p2", "POUR", (1,),
        holes=(((42, 42), (58, 42), (58, 58), (42, 58)),))
    for center, level, margin in (
            ((20, 50), "WARN", 12.0),
            ((35, 50), "HARD", -3.0)):
        via = Circle("VCC", center, 10, 1, "v1", "VIA",
                     (1,))
        findings = scan_elements([pour, via], 6.0, 6.0)
        assert [(f.kind, f.level,
                 f.detail["containment_margin"])
                for f in findings] == [
            ("FOREIGN_NET_SHORT", level, margin)], findings
    # TY 交叉残留：多环去重 WARN 优先仲裁须在强
    # 度比较前。WARN 先到、HARD 后到（逆序）此
    # 前 WARN 被强度替换覆盖、仲裁无从恢复假报
    # HARD；两序同判 WARN。
    ring_a = Polygon(
        "GND", ((0, 0), (100, 0), (100, 100), (0, 100)),
        1, "p3", "POUR", (1,))
    ring_b = Polygon(
        "GND", ((50, 0), (150, 0), (150, 100), (50, 100)),
        1, "p3", "POUR", (1,))
    via = Circle("VCC", (90, 50), 5, 1, "v1", "VIA", (1,))
    for order in ([ring_a, ring_b, via],
                  [ring_b, ring_a, via]):
        findings = scan_elements(order, 6.0, 6.0)
        assert [(f.kind, f.level,
                 f.detail["containment_margin"])
                for f in findings] == [
            ("FOREIGN_NET_SHORT", "WARN", 35.0)], findings


def test_ua_annulus_circle_distance_and_margin():
    # Round UA：环形圆元素（hole_radius）POUR
    # margin 归因复核。圆-圆距离此前忽略
    # hole_radius：异网小圆整体落环形焊盘钻孔内
    # （距铜环内边 15 mil）按实心圆盘判 -35 假报
    # FOREIGN_NET_SHORT，与线段/多边形对铜环口径
    # 分裂。现三分离形态（外部分离/落入对方孔
    # 内/反之）取最大值；margin 外环口径与 pour
    # 洞环落元素洞内维持 HARD 一并 pin。
    annulus = Circle("GND", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    inner = Circle("VCC", (0.0, 0.0), 5.0, 1,
                   "via1", "VIA", (1,))
    assert check3_mod._distance(annulus, inner) == 15.0
    assert scan_elements([annulus, inner], 6.0, 6.0) == []
    inner_annulus = Circle("VCC", (0.0, 0.0), 10.0, 1,
                           "pad2", "PAD", (1,),
                           hole_radius=4.0)
    assert check3_mod._distance(
        annulus, inner_annulus) == 10.0
    # 压铜环带/外部近距仍判接触与间距。
    band = Circle("VCC", (25.0, 0.0), 5.0, 1,
                  "via2", "VIA", (1,))
    assert check3_mod._distance(annulus, band) <= 0.0
    outside = Circle("VCC", (40.0, 0.0), 5.0, 1,
                     "via3", "VIA", (1,))
    assert check3_mod._distance(annulus, outside) == 5.0
    findings = scan_elements([annulus, outside], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("SPACING_VIOLATION", "HARD")], findings
    # margin：环形元素整体落 POUR 内按外环余量；
    # pour 洞环落元素洞内铜区实际重叠，margin
    # 为负（Round UC 前为 None）维持 HARD 不降级。
    pour = Polygon(
        "GND", ((-100, -100), (100, -100), (100, 100),
                (-100, 100)), 1, "pour1", "POUR", (1,))
    assert check3_mod._pour_containment_margin(
        annulus, pour) == 70.0
    pour_hole = Polygon(
        "GND", pour.points, 1, "pour2", "POUR", (1,),
        holes=(((-18, -18), (18, -18), (18, 18),
                (-18, 18)),))
    assert check3_mod._pour_containment_margin(
        annulus, pour_hole) < 0.0
    assert check3_mod._distance(annulus, pour_hole) < 0.0
    # TZ 交叉残留：弧边 margin 用例。POUR 外框为
    # 弧采样圆（半径 100），异网圆落内近弧边：
    # margin 按采样弦边距计、与真圆余量差在弦高
    # 内；余量达标 WARN、不足 HARD。
    import math
    arc_ring = tuple(
        (100.0 * math.cos(2 * math.pi * i / 720),
         100.0 * math.sin(2 * math.pi * i / 720))
        for i in range(720))
    arc_pour = Polygon("GND", arc_ring, 1, "p3",
                       "POUR", (1,))
    for center, level, margin in (
            ((80.0, 0.0), "WARN", 15.0),
            ((92.0, 0.0), "HARD", 3.0)):
        via = Circle("VCC", center, 5.0, 1, "v9",
                     "VIA", (1,))
        findings = scan_elements(
            [arc_pour, via], 6.0, 6.0)
        assert [(f.kind, f.level) for f in findings] == [
            ("FOREIGN_NET_SHORT", level)], findings
        got = findings[0].detail["containment_margin"]
        assert abs(got - margin) < 0.01, (got, margin)


def test_ub_annulus_arc_segment_polygon_hole_attribution():
    # Round UB：环形圆与弧段/多边形洞环距离归因。
    # 弧采样段落钻孔内按铜包络距内边计（包络压环
    # SHORT、留隙 SPACING）；带洞多边形框落孔内按
    # 外环顶点距内边计、包住环形圆的洞环边距计；
    # hole_radius 不小于 radius 的无铜环此前仍报
    # SPACING 1.0，现无铜无归因。
    annulus = Circle("GND", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    arc_gap = Segment("VCC", (-10.0, 0.0), (10.0, 0.0),
                      1, "arc1", "LINE", (1,), width=10.0)
    assert check3_mod._distance(annulus, arc_gap) == 5.0
    arc_cross = Segment("VCC", (-10.0, 0.0), (10.0, 0.0),
                        1, "arc2", "LINE", (1,), width=24.0)
    assert check3_mod._distance(annulus, arc_cross) == -2.0
    frame = Polygon(
        "VCC", ((-14.0, -14.0), (14.0, -14.0),
                (14.0, 14.0), (-14.0, 14.0)),
        1, "f1", "PAD", (1,),
        holes=(((-5.0, -5.0), (5.0, -5.0),
                (5.0, 5.0), (-5.0, 5.0)),))
    gap = check3_mod._distance(annulus, frame)
    assert 0.0 < gap < 6.0, gap
    surround = Polygon(
        "VCC", ((-100.0, -100.0), (100.0, -100.0),
                (100.0, 100.0), (-100.0, 100.0)),
        1, "s1", "POUR", (1,),
        holes=(((-40.0, -40.0), (40.0, -40.0),
                (40.0, 40.0), (-40.0, 40.0)),))
    assert check3_mod._distance(annulus, surround) == 10.0
    # UA 交叉残留：负间距量级口径——只判符号、
    # 量级非重叠深度。异网圆恰切铜环内外边负值
    # -10、压内边 -7、外侧重叠 -3，皆 HARD。
    for center, want in (((25.0, 0.0), -10.0),
                         ((22.0, 0.0), -7.0),
                         ((32.0, 0.0), -3.0)):
        band = Circle("VCC", center, 5.0, 1,
                      "band", "VIA", (1,))
        assert check3_mod._distance(
            annulus, band) == want, center
        assert [(f.kind, f.level) for f in scan_elements(
            [annulus, band], 6.0, 6.0)] == [
            ("FOREIGN_NET_SHORT", "HARD")]
    # 无铜环：对圆/线段/多边形皆无 finding。
    copper_free = Circle("GND", (0.0, 0.0), 10.0, 1,
                         "bad", "PAD", (1,),
                         hole_radius=15.0)
    for other in (
            Circle("VCC", (12.0, 0.0), 2.0, 1,
                   "in", "PAD", (1,)),
            Segment("VCC", (12.0, -5.0), (12.0, 5.0),
                    1, "s", "LINE", (1,), width=2.0),
            Polygon("VCC", ((11.0, -2.0), (15.0, -2.0),
                            (15.0, 2.0), (11.0, 2.0)),
                    1, "p", "PAD", (1,))):
        assert check3_mod._distance(
            copper_free, other) == float("inf")
        assert scan_elements(
            [copper_free, other], 6.0, 6.0) == []

def test_uc_annulus_pour_tongue_hole_margin():
    # Round UC：环形圆与 POUR 舌形铜/洞环 margin
    # 归因。此前 margin 按圆心到铜边距减外半径：
    # pour 洞环落钻孔内时圆心在洞内 margin 恒
    # None 假 HARD，anti-pad 实际只需铜环到铜边
    # 净距够 keepout。现逐铜边段按距离区间计净
    # 距：洞环净距达标 WARN、不足 HARD、穿铜环
    # 负 margin HARD；外框余量口径不变。
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    outer = ((-100., -100.), (100., -100.),
             (100., 100.), (-100., 100.))

    def pour_with_hole(half):
        return Polygon(
            "GND", outer, 1, "pour1", "POUR", (1,),
            holes=(((-half, -half), (half, -half),
                    (half, half), (-half, half)),))

    # 洞环半宽 9：环顶点距圆心 12.73、距内边
    # 7.27 >= keepout 6，降 WARN。
    pour = pour_with_hole(9.0)
    margin = check3_mod._pour_containment_margin(
        annulus, pour)
    assert abs(margin - 7.272) < 0.01, margin
    findings = scan_elements([annulus, pour], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "WARN")], findings
    # 洞环半宽 14：距内边仅 0.20，维持 HARD。
    pour = pour_with_hole(14.0)
    margin = check3_mod._pour_containment_margin(
        annulus, pour)
    assert abs(margin - 0.201) < 0.01, margin
    findings = scan_elements([annulus, pour], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # 洞环穿铜环（半宽 25）：HARD。环带全落方
    # 洞内（仅轴向切点），UI 多点取样口径下
    # margin None（此前单取样点落洞边判负值，
    # 等级不变）。
    pour = pour_with_hole(25.0)
    assert check3_mod._pour_containment_margin(
        annulus, pour) is None
    findings = scan_elements([annulus, pour], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # 无洞环外框余量口径不变（70）；环形圆在
    # pour 外近距不入 margin（None、SPACING）。
    pour = Polygon("GND", outer, 1, "pour1", "POUR",
                   (1,))
    assert check3_mod._pour_containment_margin(
        annulus, pour) == 70.0
    far = Circle("VCC", (135.0, 0.0), 30.0, 1,
                 "pad2", "PAD", (1,), hole_radius=20.0)
    assert check3_mod._pour_containment_margin(
        far, pour) is None


def test_ud_annulus_line_tongue_envelope_margin():
    # Round UD：环形圆与 LINE 舌形铜包络 margin
    # 归因复核。合成探针全口径正确，pin 锁定：
    # 线段舌形伸入钻孔按包络端帽距内边计间隙
    # （宽包络压内边为负）、弦穿孔必穿铜环判
    # 0、径向穿环判 0；POUR 内线段 margin 按
    # 中心线到铜边（含洞环）距减半宽，包络跨
    # 洞边负 margin、端点落洞内/穿洞 margin
    # None 维持 HARD。
    annulus = Circle("GND", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    tongue = Segment("VCC", (10.0, 0.0), (0.0, 0.0), 1,
                     "line1", "LINE", (1,), width=10.0)
    assert check3_mod._distance(tongue, annulus) == 5.0
    wide = Segment("VCC", (10.0, 0.0), (0.0, 0.0), 1,
                   "line2", "LINE", (1,), width=24.0)
    assert check3_mod._distance(wide, annulus) == -2.0
    chord = Segment("VCC", (-40.0, 15.0), (40.0, 15.0),
                    1, "line3", "LINE", (1,), width=0.0)
    assert check3_mod._distance(chord, annulus) == 0.0
    radial = Segment("VCC", (0.0, 0.0), (40.0, 0.0), 1,
                     "line4", "LINE", (1,), width=0.0)
    assert check3_mod._distance(radial, annulus) == 0.0
    pour = Polygon(
        "GND", ((-100., -100.), (100., -100.),
                (100., 100.), (-100., 100.)), 1,
        "pour1", "POUR", (1,),
        holes=(((-10., -10.), (10., -10.),
                (10., 10.), (-10., 10.)),))
    inside = Segment("VCC", (20.0, 0.0), (60.0, 0.0), 1,
                     "line5", "LINE", (1,), width=10.0)
    assert check3_mod._pour_containment_margin(
        inside, pour) == 5.0
    crossing = Segment("VCC", (12.0, 0.0), (60.0, 0.0),
                       1, "line6", "LINE", (1,),
                       width=10.0)
    assert check3_mod._pour_containment_margin(
        crossing, pour) == -3.0
    endpoint_hole = Segment(
        "VCC", (0.0, 0.0), (60.0, 0.0), 1, "line7",
        "LINE", (1,), width=0.0)
    assert check3_mod._pour_containment_margin(
        endpoint_hole, pour) is None
    through_hole = Segment(
        "VCC", (-60.0, 0.0), (60.0, 0.0), 1, "line8",
        "LINE", (1,), width=0.0)
    assert check3_mod._pour_containment_margin(
        through_hole, pour) is None


def test_ue_annulus_arc_sampled_tongue_envelope_margin():
    # Round UE：环形圆与弧采样段舌形包络 margin
    # 归因复核。合成探针全口径正确，pin 锁定：
    # 弧舌形伸入钻孔逐采样段按包络距内边计间
    # 隙（半径 10 弧、宽 10 判 5，宽 24 包络压
    # 内边判 -2，弦高口径同 TM 自适应采样）；
    # 弧段落铜环带内判负；POUR 内弧采样段
    # margin 按中心线到铜边（含洞环）距减半宽，
    # 弧链逐段最小 margin 归因不漏段。
    import math as _math
    annulus = Circle("GND", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)

    def arc_chain(radius, width):
        start = (radius / 2,
                 -radius * _math.sqrt(3) / 2)
        end = (radius / 2, radius * _math.sqrt(3) / 2)
        points = [start] + check3_mod._arc_samples(
            start, end, 120.0)
        return [Segment("VCC", a, b, 1, "arc1", "LINE",
                        (1,), width=width)
                for a, b in zip(points, points[1:])]

    tongue = arc_chain(10.0, 10.0)
    assert abs(min(check3_mod._distance(seg, annulus)
                   for seg in tongue) - 5.0) < 0.01
    wide = arc_chain(10.0, 24.0)
    assert abs(min(check3_mod._distance(seg, annulus)
                   for seg in wide) + 2.0) < 0.01
    band = arc_chain(25.0, 10.0)
    assert min(check3_mod._distance(seg, annulus)
               for seg in band) < 0.0
    pour = Polygon(
        "GND", ((-100., -100.), (100., -100.),
                (100., 100.), (-100., 100.)), 1,
        "pour1", "POUR", (1,),
        holes=(((-10., -10.), (10., -10.),
                (10., 10.), (-10., 10.)),))
    inside = arc_chain(25.0, 10.0)
    margins = [check3_mod._pour_containment_margin(
        seg, pour) for seg in inside]
    assert all(margin is not None for margin in margins)
    # 弧顶段距洞边最远、近端段距洞角最近，链
    # 最小 margin 为正且小于弧顶 margin。
    assert 0.0 < min(margins) < max(margins), margins


def test_uf_annulus_polygon_tongue_envelope_margin():
    # Round UF：环形圆与多边形舌形包络 margin 归
    # 因复核。合成探针全口径正确，pin 锁定：多边
    # 形舌形整落钻孔内按最远顶点距内边计间隙、舌
    # 宽包络压内边判负、舌形穿铜环带判负；带洞多
    # 边形包住环形圆按洞边距外边计间隙；POUR 内
    # 环形圆 margin 逐铜边段净距、多边形元素舌形
    # 跨洞边/包洞环 margin 为 None 维持 HARD。
    import math as _math
    annulus = Circle("GND", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)

    def rect(x0, x1, half_y, holes=()):
        return Polygon(
            "VCC", ((x0, -half_y), (x1, -half_y),
                    (x1, half_y), (x0, half_y)), 1,
            "poly1", "POLY", (1,), holes=holes)

    tongue = rect(5.0, 15.0, 2.0)
    assert abs(check3_mod._distance(tongue, annulus)
               - (20.0 - _math.hypot(15.0, 2.0))) < 1e-9
    assert check3_mod._distance(
        rect(5.0, 15.0, 14.0), annulus) < 0.0
    assert check3_mod._distance(
        rect(5.0, 40.0, 2.0), annulus) < 0.0
    donut = rect(-40.0, 40.0, 40.0, holes=(
        ((-35., -35.), (35., -35.),
         (35., 35.), (-35., 35.)),))
    assert abs(check3_mod._distance(donut, annulus)
               - 5.0) < 1e-9
    pour = Polygon(
        "GND", ((-100., -100.), (100., -100.),
                (100., 100.), (-100., 100.)), 1,
        "pour1", "POUR", (1,),
        holes=(((-10., -10.), (10., -10.),
                (10., 10.), (-10., 10.)),))
    assert abs(check3_mod._pour_containment_margin(
        annulus, pour)
        - (20.0 - _math.hypot(10.0, 10.0))) < 1e-9
    assert check3_mod._pour_containment_margin(
        rect(20.0, 40.0, 2.0), pour) == 10.0
    assert check3_mod._pour_containment_margin(
        rect(5.0, 40.0, 2.0), pour) is None
    assert check3_mod._pour_containment_margin(
        rect(-20.0, 20.0, 20.0), pour) is None


def test_ug_annulus_concave_pour_tongue_margin():
    # Round UG：环形圆与凹多边形 POUR 舌形铜
    # margin 归因复核。真洞：铜舌伸入钻孔、环形
    # 圆大部在 pour 外时此前返负 margin（圆心落
    # 舌形铜内兜底），与未完整包住返 None 口径不
    # 一致。现取样点在铜外返 None 维持 HARD；凹
    # 口内角包住环形圆按内角边距计 margin、洞环
    # 舌形尖端落孔内按尖端距内边计。
    import math as _math
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)

    def pour(points, holes=()):
        return Polygon("GND", points, 1, "pour1",
                       "POUR", (1,), holes=holes)

    # 铜舌自左侧伸入钻孔至 x=10，环形圆大部在
    # pour 外：margin None、finding 维持 HARD。
    tongue = pour(((-100., -100.), (-40., -100.),
                   (-40., -5.), (10., -5.), (10., 5.),
                   (-40., 5.), (-40., 100.),
                   (-100., 100.)))
    assert check3_mod._pour_containment_margin(
        annulus, tongue) is None
    findings = scan_elements([annulus, tongue], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert findings[0].detail["containment_margin"] is None
    # L 形凹口内角 (25,25) 包住环形圆：margin
    # 为内角距外边 √1250−30≈5.355。
    ell = pour(((-100., -100.), (100., -100.),
                (100., 25.), (25., 25.), (25., 100.),
                (-100., 100.)))
    assert abs(check3_mod._pour_containment_margin(
        annulus, ell)
        - (_math.hypot(25.0, 25.0) - 30.0)) < 1e-9
    # 洞环舌形尖端 x=16 落钻孔内：margin 为
    # 20−√260≈3.875。
    hole_tongue = pour(
        ((-100., -100.), (100., -100.), (100., 100.),
         (-100., 100.)),
        holes=(((-10., -10.), (10., -10.), (10., -2.),
                (16., -2.), (16., 2.), (10., 2.),
                (10., 10.), (-10., 10.)),))
    assert abs(check3_mod._pour_containment_margin(
        annulus, hole_tongue)
        - (20.0 - _math.hypot(16.0, 2.0))) < 1e-9


def test_uh_annulus_concave_element_tongue_margin():
    # Round UH：环形圆与凹多边形元素舌形包络
    # margin 归因复核。真洞：多边形-铜环距离此
    # 前只有整块落钻孔内按内边计间隙，其余退回
    # 圆盘判定——圆心落凹元素铜内恒返 -radius，
    # 舌形自外伸入钻孔（必穿铜环）/凹口包环的
    # clearance 量级与穿环深度无关。现逐铜边段
    # 按距离区间计净距（同 UC margin 公式），
    # 整环被包住返负半环宽；凹元素整落钻孔内、
    # C 形凹口包环间隙口径不变。
    import math as _math
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)

    def elem(points, holes=()):
        return Polygon("GND", points, 1, "poly1",
                       "POLY", (1,), holes=holes)

    # 舌形自左侧伸入钻孔至 x=16：穿铜环判负
    # 半环宽 -5（此前 -30），finding 维持 HARD。
    tongue = elem(((-100., -100.), (-40., -100.),
                   (-40., -2.), (16., -2.), (16., 2.),
                   (-40., 2.), (-40., 100.),
                   (-100., 100.)))
    assert check3_mod._distance(tongue, annulus) == -5.0
    findings = scan_elements([annulus, tongue], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert findings[0].detail["clearance"] == -5.0
    # 凹 L 形元素整落钻孔内：间隙为最远顶点距
    # 内边 20-hypot(15,2)，口径不变。
    ell = elem(((0., 0.), (15., 0.), (15., 2.),
                (2., 2.), (2., 15.), (0., 15.)))
    assert abs(check3_mod._distance(ell, annulus)
               - (20.0 - _math.hypot(15.0, 2.0))) < 1e-9
    # C 形凹口包环：凹口边 x=-33/y=+-33 距外
    # 边间隙 3。
    cee = elem(((-100., -100.), (100., -100.),
                (100., -33.), (-33., -33.),
                (-33., 33.), (100., 33.),
                (100., 100.), (-100., 100.)))
    assert check3_mod._distance(cee, annulus) == 3.0
    # 整环被元素包住：边净距为正但取样点在铜
    # 区，返负半环宽不假绿。
    cover = elem(((-100., -100.), (100., -100.),
                  (100., 100.), (-100., 100.)))
    assert check3_mod._distance(cover, annulus) == -5.0
    # 带洞元素洞环包环：洞边距外边间隙 3，
    # 口径不变。
    donut = elem(((-100., -100.), (100., -100.),
                  (100., 100.), (-100., 100.)),
                 holes=(((-33., -33.), (33., -33.),
                         (33., 33.), (-33., 33.)),))
    assert check3_mod._distance(donut, annulus) == 3.0
    # 舌尖刚压内边（岛形元素顶点距圆心
    # hypot(15,14)）：负穿深量级归因（此前圆盘
    # 口径 -25）。
    island = elem(((5., -14.), (15., -14.),
                   (15., 14.), (5., 14.)))
    assert abs(check3_mod._distance(island, annulus)
               + (_math.hypot(15.0, 14.0) - 20.0)) < 1e-9


def test_ui_annulus_concave_hole_tongue_margin():
    # Round UI：环形圆与凹多边形 POUR 洞环舌形
    # margin 归因复核。真洞：包住判定只取环带
    # 单取样点 (+mid,0)，同一几何旋转后 margin
    # 在负值/None 间跳变——小洞环恰盖住取样点
    # 或洞环舌形自右侧伸入时整环大部在铜内仍
    # 判未包住。现环带 72 点取样过半在铜区才
    # 判包住；舌形自外伸入环带大部在铜外仍
    # None 维持 HARD（UG 口径不变）。
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    big = ((-100., -100.), (100., -100.),
           (100., 100.), (-100., 100.))

    def pour(holes=()):
        return Polygon("GND", big, 1, "pour1",
                       "POUR", (1,), holes=holes)

    # 小洞环盖住 +x 取样点：margin 负半环宽，
    # 与洞环转到顶部同口径。
    for hole in (((23., -2.), (27., -2.),
                  (27., 2.), (23., 2.)),
                 ((-2., 23.), (2., 23.),
                  (2., 27.), (-2., 27.))):
        assert check3_mod._pour_containment_margin(
            annulus, pour(holes=(hole,))) == -5.0
    # 凹洞环舌形自右侧伸入钻孔至 x=16：环带大
    # 部在铜内，margin 负半环宽维持 HARD。
    tongue_hole = ((16., -2.), (60., -2.), (60., -40.),
                   (90., -40.), (90., 40.), (60., 40.),
                   (60., 2.), (16., 2.))
    findings = scan_elements(
        [annulus, pour(holes=(tongue_hole,))], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    assert findings[0].detail[
        "containment_margin"] == -5.0
    # 铜舌自外伸入（UG 形态）：环带大部在铜外，
    # margin None 口径不变。
    outer_tongue = Polygon(
        "GND", ((-100., -100.), (-40., -100.),
                (-40., -5.), (10., -5.), (10., 5.),
                (-40., 5.), (-40., 100.),
                (-100., 100.)), 1, "pour1", "POUR", (1,))
    assert check3_mod._pour_containment_margin(
        annulus, outer_tongue) is None
    # UH 交叉残留：环带取样点落边界多点复核——
    # 方洞半宽 25 时轴向取样点落洞边、其余全在
    # 洞内，margin None；外框半宽 25 时取样点
    # 全在铜区（含边界），margin 负半环宽。
    square_hole = ((-25., -25.), (25., -25.),
                   (25., 25.), (-25., 25.))
    assert check3_mod._pour_containment_margin(
        annulus, pour(holes=(square_hole,))) is None
    square_pour = Polygon(
        "GND", square_hole, 1, "pour1", "POUR", (1,))
    assert check3_mod._pour_containment_margin(
        annulus, square_pour) == -5.0


def test_uj_annulus_concave_outer_tongue_sample_boundary():
    # Round UJ：环形圆与凹 POUR 外框舌形 margin
    # 多点取样边界复核。真洞：恰半环在铜内时
    # 边界取样点按全内计，对齐形态 37/72 判
    # 包住返负 margin、旋转 2.5 度同几何 36/72
    # 判未包住返 None，归因随旋转跳变。现边界
    # 点计半，恰半环恒不过半；过半/未过半与
    # 凹口舌形形态旋转一致，等级恒 HARD 不变。
    import math as _math
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)

    def sector(a0, a1):
        pts = [(0.0, 0.0)] + [
            (100.0 * _math.cos(_math.radians(a)),
             100.0 * _math.sin(_math.radians(a)))
            for a in (a0 + i * (a1 - a0) / 72.0
                      for i in range(73))]
        return Polygon("GND", tuple(pts), 1, "pour1",
                       "POUR", (1,))

    for a0, a1, want in (
            (0.0, 180.0, None), (2.5, 182.5, None),
            (-90.0, 90.0, None), (-87.5, 92.5, None),
            (0.0, 175.0, None), (2.5, 177.5, None),
            (0.0, 185.0, -5.0), (2.5, 187.5, -5.0)):
        assert check3_mod._pour_containment_margin(
            annulus, sector(a0, a1)) == want, (a0, a1)
    # 半平面恰切圆心同口径；切点内移过半判包住。
    for x, want in ((0.0, None), (-0.1, None),
                    (0.1, -5.0)):
        pour = Polygon(
            "GND", ((-100., -100.), (x, -100.),
                    (x, 100.), (-100., 100.)),
            1, "pour1", "POUR", (1,))
        assert check3_mod._pour_containment_margin(
            annulus, pour) == want, x
    # 凹口舌形自外框伸入：舌尖到钻孔内边/环带
    # 中线/外边均负 margin，恰切外边 margin 0。
    for width, tip, want in (
            (4.0, 16.0, -5.0), (40.0, 16.0, -5.0),
            (4.0, 20.0, -5.0), (4.0, 25.0, -5.0),
            (4.0, 30.0, 0.0), (1.0, 0.0, -5.0)):
        pour = Polygon(
            "GND", ((-100., -100.), (100., -100.),
                    (100., -width / 2), (tip, -width / 2),
                    (tip, width / 2), (100., width / 2),
                    (100., 100.), (-100., 100.)),
            1, "pour1", "POUR", (1,))
        assert check3_mod._pour_containment_margin(
            annulus, pour) == want, (width, tip)


def test_uk_annulus_polygon_element_concave_tongue_sample_boundary():
    # Round UK：环形圆与多边形元素凹舌 margin
    # 取样边界复核。元素侧整环包住判定此前只
    # 取环带单取样点 (+mid,0)，与 POUR margin
    # 72 点过半口径（UI/UJ）分裂；现同口径环
    # 带 72 点取样、边界点计半、过半在铜区才
    # 判包住返负半环宽。合成探针既有形态全口
    # 径正确，旋转一致性 pin 锁定：整环包住
    # （带洞/偏心洞）、扇形恰半环、凹舌穿环、
    # 整块落钻孔。
    import math as _math
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    big = ((-100., -100.), (100., -100.),
           (100., 100.), (-100., 100.))

    def gap(poly, holes=()):
        return check3_mod._polygon_circle_annulus_gap(
            poly, (0., 0.), 30., 20., holes)

    def rot(pts, deg):
        a = _math.radians(deg)
        return tuple(
            (x * _math.cos(a) - y * _math.sin(a),
             x * _math.sin(a) + y * _math.cos(a))
            for x, y in pts)

    # 整环包住：带洞半宽 10/19、偏心洞，旋转
    # 一致负半环宽，scan 判 SHORT HARD。
    for hole in (
            ((-10., -10.), (10., -10.),
             (10., 10.), (-10., 10.)),
            ((-19., -19.), (19., -19.),
             (19., 19.), (-19., 19.)),
            ((-4., -9.), (14., -9.),
             (14., 9.), (-4., 9.))):
        for deg in (0, 45, 90, 180):
            assert gap(rot(big, deg),
                       (rot(hole, deg),)) == -5.0, deg
    element = Polygon(
        "GND", big, 1, "poly1", "POLY", (1,),
        holes=(((-10., -10.), (10., -10.),
                (10., 10.), (-10., 10.)),))
    findings = scan_elements([annulus, element], 6.0, 6.0)
    assert [(f.kind, f.level) for f in findings] == [
        ("FOREIGN_NET_SHORT", "HARD")], findings
    # 扇形恰半环/过半/未过半：边界穿环带恒负
    # 半环宽，旋转 2.5 度同口径。
    def sector(a0, a1):
        return tuple(
            [(0.0, 0.0)] + [
                (100.0 * _math.cos(_math.radians(a)),
                 100.0 * _math.sin(_math.radians(a)))
                for a in (a0 + i * (a1 - a0) / 72.0
                          for i in range(73))])

    for a0, a1 in ((0.0, 180.0), (2.5, 182.5),
                   (0.0, 175.0), (0.0, 185.0),
                   (30.0, 330.0)):
        assert gap(sector(a0, a1)) == -5.0, (a0, a1)
    # 凹舌自外伸入：舌尖至钻孔内/环带中线负
    # 半环宽，恰切外边 0，旋转一致。
    for width, tip, want in (
            (4.0, 16.0, -5.0), (40.0, 16.0, -5.0),
            (4.0, 25.0, -5.0), (4.0, 30.0, 0.0)):
        poly = ((-100., -100.), (100., -100.),
                (100., -width / 2), (tip, -width / 2),
                (tip, width / 2), (100., width / 2),
                (100., 100.), (-100., 100.))
        for deg in (0, 90, 180, 270):
            assert gap(rot(poly, deg)) == want, (
                width, tip, deg)
    # 整块落钻孔：正间隙旋转一致不误判包住。
    square = ((5., -5.), (15., -5.),
              (15., 5.), (5., 5.))
    values = [gap(rot(square, deg))
              for deg in (0, 90, 180, 270)]
    assert all(v > 0 for v in values), values
    assert max(values) - min(values) < 1e-9, values


def test_ul_annulus_arc_sampled_tongue_margin_sample_boundary():
    # Round UL：环形圆与弧采样元素凹舌 margin
    # 取样边界复核。合成探针全口径正确 pin 锁
    # 定：弧采样凹舌（舌尖入钻孔）/恰半扇形/
    # 弧采样洞环与外框在粗细采样与旋转下判定
    # 一致；弧采样段链舌形穿环带判负、孔内弧
    # 段间隙按内边计。取样短路优化（UK 交叉残
    # 留）：72 点计数提前结束与全量逐值一致。
    import math as _math
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    big = ((-100., -100.), (100., -100.),
           (100., 100.), (-100., 100.))

    def gap(poly, holes=()):
        return check3_mod._polygon_circle_annulus_gap(
            poly, (0., 0.), 30., 20., holes)

    def rot(pts, deg):
        a = _math.radians(deg)
        return tuple(
            (x * _math.cos(a) - y * _math.sin(a),
             x * _math.sin(a) + y * _math.cos(a))
            for x, y in pts)

    # 弧采样凹舌：圆心 (40,0) 半径 25 弧边舌尖
    # x=15 入钻孔，粗细采样/旋转恒负半环宽。
    def tongue(step_deg):
        pts = []
        angle = -90.0
        while angle <= 90.0:
            pts.append((
                40 + 25 * _math.cos(
                    _math.radians(angle + 180)),
                25 * _math.sin(
                    _math.radians(angle + 180))))
            angle += step_deg
        return tuple(pts + [(100., 25.), (100., -25.)])

    for step in (5.0, 15.0, 45.0):
        for deg in (0, 2.5, 5, 45, 90):
            assert gap(rot(tongue(step), deg)) == -5.0, (
                step, deg)
    # 恰半扇形弧采样外边：元素侧恒负半环宽，
    # POUR 侧恰半环 margin 恒 None（未包住）。
    def sector(a0, a1, n):
        return tuple(
            [(0.0, 0.0)] + [
                (100.0 * _math.cos(_math.radians(a)),
                 100.0 * _math.sin(_math.radians(a)))
                for a in (a0 + i * (a1 - a0) / n
                          for i in range(n + 1))])

    for n in (8, 36, 72):
        for deg in (0, 1, 2.5, 4, 5):
            assert gap(sector(deg, deg + 180, n)) == -5.0
            pour = Polygon(
                "GND", sector(deg, deg + 180, n), 1,
                "pour1", "POUR", (1,))
            assert check3_mod._pour_containment_margin(
                annulus, pour) is None
    # 弧采样洞环 r=19：POUR margin 恒 1、元素侧
    # 整环包住负半环宽，旋转一致。
    for n in (8, 12, 72):
        hole = tuple(
            (19 * _math.cos(2 * _math.pi * i / n),
             19 * _math.sin(2 * _math.pi * i / n))
            for i in range(n))
        for deg in (0, 2.5, 5):
            pour = Polygon(
                "GND", rot(big, deg), 1, "pour1", "POUR",
                (1,), holes=(rot(hole, deg),))
            margin = check3_mod._pour_containment_margin(
                annulus, pour)
            assert abs(margin - 1.0) < 1e-9, (n, deg, margin)
        assert gap(big, (hole,)) == -5.0
    # 弧采样段链舌形：穿环带段判负、孔内弧段
    # 间隙按内边距计，粗细采样同判 SHORT。
    for step in (5.0, 30.0, 90.0):
        pts = tongue(step)[:-2]
        segments = [
            Segment("GND", pts[i], pts[i + 1], 1,
                    f"s{i}", "LINE", (1,), width=4.0)
            for i in range(len(pts) - 1)]
        assert min(
            check3_mod._distance(segment, annulus)
            for segment in segments) < 0, step
    for step in (90.0, 45.0, 10.0):
        pts = [
            (19 * _math.cos(_math.radians(a)),
             19 * _math.sin(_math.radians(a)))
            for a in range(0, 361, int(step))]
        segments = [
            Segment("GND", pts[i], pts[i + 1], 1,
                    f"s{i}", "LINE", (1,), width=0.0)
            for i in range(len(pts) - 1)]
        assert abs(min(
            check3_mod._distance(segment, annulus)
            for segment in segments) - 1.0) < 1e-9, step
    # 取样短路与全量决策一致：全内/全外/恰半/
    # 边界点四形态过半判定不变（过半提前结束
    # 时计数为部分值，只判决策等价）。
    def brute(boundary, inside_fn):
        total = 0.0
        for step in range(72):
            sample = (
                25 * _math.cos(step * _math.pi / 36.0),
                25 * _math.sin(step * _math.pi / 36.0))
            if boundary(sample) <= check3_mod._TOUCH_EPS:
                total += 0.5
            elif inside_fn(sample):
                total += 1.0
        return total

    for boundary, inside_fn in (
            (lambda p: 1.0, lambda p: True),
            (lambda p: 1.0, lambda p: False),
            (lambda p: 1.0, lambda p: p[0] > 0),
            (lambda p: 0.0 if abs(p[0]) < 1e-9 else 1.0,
             lambda p: p[0] > 0)):
        sampled = check3_mod._annulus_sample_inside(
            (0.0, 0.0), 25.0, boundary, inside_fn)
        assert (sampled > 36) == (
            brute(boundary, inside_fn) > 36)


def test_um_annulus_ellipse_sampled_tongue_margin_boundary():
    # Round UM：环形圆与椭圆采样元素凹舌
    # margin 取样边界复核。合成探针全口径正
    # 确 pin 锁定：椭圆尖舌入钻孔/压环带/切
    # 外边在旋转与长宽比下判定一致，椭圆洞环
    # 与椭圆外框 POUR margin 按采样边距计
    # （弦内切保守方向），极端长宽比步数自适
    # 应不退化。
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    big = ((-100., -100.), (100., -100.),
           (100., 100.), (-100., 100.))

    def gap(poly, holes=()):
        return check3_mod._polygon_circle_annulus_gap(
            poly, (0., 0.), 30., 20., holes)

    # 椭圆尖舌：尖 x=15 入钻孔、x=20/25 压环
    # 带恒负半环宽，x=30 切外边判接触 0，旋
    # 转 90° 长轴转竖、x 向半宽 10 切外边。
    for cx, rot, want in ((40, 0, -5.0), (45, 0, -5.0),
                          (50, 0, -5.0), (40, 30, -5.0),
                          (25, 45, -5.0)):
        poly = check3_mod._ellipse_polygon(
            (float(cx), 0.), 50., 20., float(rot))
        assert gap(poly) == want, (cx, rot)
    for cx, rot in ((55, 0), (40, 90)):
        poly = check3_mod._ellipse_polygon(
            (float(cx), 0.), 50., 20., float(rot))
        assert abs(gap(poly)) < 1e-9, (cx, rot, gap(poly))
    # 同心椭圆洞环压环带恒负半环宽；洞环
    # r=35 整环落洞内间隙按洞边距计约 5。
    for w, h in ((50, 20), (70, 20)):
        poly = check3_mod._ellipse_polygon(
            (0., 0.), float(w), float(h), 0.)
        assert gap(big, (poly,)) == -5.0, (w, h)
    poly = check3_mod._ellipse_polygon(
        (0., 0.), 70., 70., 0.)
    assert 4.98 < gap(big, (poly,)) <= 5.0
    # 椭圆外框 POUR 包环：margin 按短半轴边距
    # （40-30=10、35-30=5）采样弦内切略偏小
    # 保守，旋转一致；椭圆洞环整环落洞内
    # margin None 未包住。
    for w, h, rot, want in ((100, 80, 0, 10.0),
                            (80, 100, 0, 10.0),
                            (100, 80, 90, 10.0),
                            (200, 70, 0, 5.0)):
        poly = check3_mod._ellipse_polygon(
            (0., 0.), float(w), float(h), float(rot))
        pour = Polygon(
            "GND", poly, 1, "pour1", "POUR", (1,))
        margin = check3_mod._pour_containment_margin(
            annulus, pour)
        assert want - 0.02 < margin <= want, (
            w, h, rot, margin)
    hole = check3_mod._ellipse_polygon(
        (0., 0.), 76., 76., 0.)
    pour = Polygon(
        "GND", big, 1, "pour1", "POUR", (1,),
        holes=(hole,))
    assert check3_mod._pour_containment_margin(
        annulus, pour) is None
    # 极端长宽比步数自适应：长半轴 500/5000
    # 步数随半径增、四象限轴端点必采样。
    for w, h, min_steps in ((1000, 2, 300),
                            (1000, 0.2, 300),
                            (10000, 10, 1000)):
        poly = check3_mod._ellipse_polygon(
            (0., 0.), float(w), float(h), 0.)
        assert len(poly) >= min_steps, (w, h, len(poly))
        assert len(poly) % 4 == 0
        assert (w / 2.0, 0.0) in poly


def test_un_annulus_ellipse_hole_pour_tongue_margin_sampling():
    # Round UN：环形圆与椭圆洞环 POUR 舌形
    # margin 取样边界复核。真洞：椭圆洞环偏心
    # 旋转 45°/135° 时环带真铜占比约 50.5%
    # 过半，72 点取样相位恰得 36.0 判未包住
    # （margin None），与 0°/90° 负 margin
    # 同几何旋转跳变。现近半带 [30,36] 以 720
    # 点错相位加密复核；恰半形态加密仍恰半、
    # 不过半口径不变，真未过半（30°/150° 约
    # 48%）仍 None。
    annulus = Circle("VCC", (0.0, 0.0), 30.0, 1,
                     "pad1", "PAD", (1,), hole_radius=20.0)
    big = ((-100., -100.), (100., -100.),
           (100., 100.), (-100., 100.))

    def margin(hole):
        pour = Polygon(
            "GND", big, 1, "pour1", "POUR", (1,),
            holes=(hole,))
        return check3_mod._pour_containment_margin(
            annulus, pour)

    def ell(cx, cy, w, h, rot=0.0):
        return check3_mod._ellipse_polygon(
            (float(cx), float(cy)), float(w), float(h),
            float(rot))

    # 偏心椭圆洞环旋转：45°/135° 加密后判包
    # 住负半环宽，30°/150° 真未过半仍 None，
    # 其余角度负 margin 不变。
    for rot, want in ((0, -5.0), (15, -5.0), (30, None),
                      (45, -5.0), (60, -5.0), (90, -5.0),
                      (135, -5.0), (150, None),
                      (165, -5.0)):
        assert margin(ell(25, 0, 90, 50, rot)) == want, rot
    # 同心椭圆洞环：整环落洞内 None、洞边压
    # 环带负半环宽、洞边切内边约 0，口径不变。
    assert margin(ell(0, 0, 76, 76)) is None
    assert margin(ell(0, 0, 50, 50)) == -5.0
    assert abs(margin(ell(0, 0, 40, 40))) < 1e-9
    # 洞环舌尖位置：尖切外边 0、入环带负半环
    # 宽；椭圆外框 + 椭圆洞环偏心组合同判。
    assert margin(ell(68, 0, 76, 50)) == 0.0
    assert margin(ell(58, 0, 76, 50)) == -5.0
    pour = Polygon(
        "GND", ell(0, 0, 200, 160), 1, "pour1", "POUR",
        (1,), holes=(ell(40, 0, 76, 76),))
    assert check3_mod._pour_containment_margin(
        annulus, pour) == -5.0
    # 恰半形态加密仍恰半：半平面铜区计数不
    # 过半；近半真过半形态加密判过半。
    sampled = check3_mod._annulus_sample_inside(
        (0.0, 0.0), 25.0, lambda p: 1.0,
        lambda p: p[0] > 0)
    assert sampled <= 36
    sampled = check3_mod._annulus_sample_inside(
        (0.0, 0.0), 25.0, lambda p: 1.0,
        lambda p: p[0] > -1.0)
    assert sampled > 36


def test_uo_annulus_ellipse_hole_element_tongue_gap_sampling():
    # Round UO：环形圆与椭圆洞环元素舌形 gap
    # 近半取样边界复核。元素 gap 与 POUR
    # margin 同取样口径（UN 近半加密）：椭圆
    # 洞环/椭圆盘舌形旋转全角度 gap 恒负半
    # 环宽、无旋转跳变；恰半半平面元素同负
    # 半环宽（边穿环带接触判 SHORT，等级与
    # 包住归因不同）；同心洞环整环落洞内正
    # 间隙、洞边压环带负半环宽、舌尖切外边
    # 约 0，口径 pin 锁定。
    big = ((-100., -100.), (100., -100.),
           (100., 100.), (-100., 100.))

    def ell(cx, cy, w, h, rot=0.0):
        return check3_mod._ellipse_polygon(
            (float(cx), float(cy)), float(w), float(h),
            float(rot))

    def gap(poly, holes=()):
        return check3_mod._polygon_circle_annulus_gap(
            poly, (0.0, 0.0), 30.0, 20.0, holes=holes)

    for rot in range(0, 180, 15):
        assert gap(big, (ell(25, 0, 90, 50, rot),)) == -5.0, rot
        assert gap(ell(25, 0, 90, 50, rot)) == -5.0, rot
    half = ((0., -100.), (100., -100.),
            (100., 100.), (0., 100.))
    assert gap(half) == -5.0
    assert abs(gap(big, (ell(68, 0, 76, 50),))) < 1e-9
    assert gap(big, (ell(58, 0, 76, 50),)) == -5.0
    assert gap(big, (ell(0, 0, 50, 50),)) == -5.0
    assert gap(big, (ell(0, 0, 76, 76),)) > 7.9


def test_up_annulus_ellipse_outer_element_tongue_gap_sampling():
    # Round UP：环形圆与椭圆外框元素舌形 gap
    # 取样边界复核。椭圆外框舌形旋转全角度
    # gap 恒负半环宽、无旋转跳变；边净距为正
    # 时环带中圆不与铜边相交、整圈同侧，现精
    # 确单点判定替代 72 点取样（椭圆采样环逐
    # 点全边扫描成本免除），决策不变——以禁用
    # 取样函数证明正净距路径不走取样。边穿环
    # 带的近半形态维持取样口径。
    def ell(cx, cy, w, h, rot=0.0):
        return check3_mod._ellipse_polygon(
            (float(cx), float(cy)), float(w), float(h),
            float(rot))

    def gap(poly, holes=()):
        return check3_mod._polygon_circle_annulus_gap(
            poly, (0.0, 0.0), 30.0, 20.0, holes=holes)

    for rot in range(0, 180, 15):
        assert gap(ell(25, 0, 90, 50, rot)) == -5.0, rot
        assert gap(ell(0, 0, 90, 50, rot)) == -5.0, rot
    # 正净距整环包住/整环在外：单点判定，不
    # 调用 72 点取样。
    original = check3_mod._annulus_sample_inside

    def forbidden(*args, **kwargs):
        raise AssertionError("sampling on positive clearance")

    check3_mod._annulus_sample_inside = forbidden
    try:
        assert gap(ell(0, 0, 90, 70)) == -5.0
        assert gap(ell(100, 0, 40, 30)) > 0
        pour = Polygon(net="GND", points=ell(0, 0, 90, 70))
        element = Circle(
            net="VCC", center=(0.0, 0.0), radius=30.0,
            hole_radius=20.0)
        assert check3_mod._pour_containment_margin(
            element, pour) > 4.9
        pour_far = Polygon(
            net="GND", points=ell(100, 0, 40, 30))
        assert check3_mod._pour_containment_margin(
            element, pour_far) is None
    finally:
        check3_mod._annulus_sample_inside = original
    # 边穿环带近半形态维持取样：椭圆外框 POUR
    # 舌形多数在铜内返负 margin、大部在外返
    # None，旋转口径 pin。
    element = Circle(
        net="VCC", center=(0.0, 0.0), radius=30.0,
        hole_radius=20.0)
    margins = []
    for rot in range(0, 180, 15):
        pour = Polygon(
            net="GND", points=ell(25, 0, 90, 50, rot))
        margins.append(
            check3_mod._pour_containment_margin(
                element, pour))
    assert margins[2] == -5.0 and margins[10] == -5.0
    assert margins[0] is None and margins[6] is None


def test_uq_annulus_roundrect_sampled_element_tongue_gap_sampling():
    # Round UQ：环形圆与圆角矩形采样元素舌形
    # gap 取样边界复核。真洞：KiCad roundrect
    # 角弧此前每角固定 5 点（22.5° 步），弦切
    # 内缩 radius*(1-cos11.25°)——半径 25mil
    # 时约 0.48mil，舌形 gap 对密集采样偏大
    # 同量级（合成坐实 17.44 对真 16.96），间
    # 距阈值附近可假绿。现角弧步数按弦高
    # ≤0.02mil 自适应（同椭圆/ARC 口径），gap
    # 与密集采样差 ≤0.02mil 量级；舌形旋转全
    # 角度 gap 恒负半环宽，小半径维持 20 点。
    from geotruth import kicad

    def element(cx_mil, ratio, rot=0.0):
        pad = kicad.Pad(
            "1", "roundrect",
            kicad.Point(cx_mil / kicad.MIL_PER_MM, 0.0),
            (90.0 / kicad.MIL_PER_MM,
             50.0 / kicad.MIL_PER_MM),
            net="GND", copper_layer_ids=(0,),
            roundrect_ratio=ratio,
            footprint_angle=float(rot))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()[0]

    def gap(el):
        return check3_mod._polygon_circle_annulus_gap(
            el.points, (0.0, 0.0), 30.0, 20.0)

    for rot in range(0, 180, 15):
        assert gap(element(25, 0.25, rot)) == -5.0, rot
    # 半径 25mil 角弧加密：84 点（每角 20 步），
    # 舌尖 gap 与密集采样真值 16.96 差 <0.03，
    # 不再偏大 0.48。
    el = element(84.7, 0.5, 45.0)
    assert len(el.points) == 84
    assert abs(gap(el) - 16.961346571743206) < 0.03
    # 小半径弦高本就达标，维持每角 4 步 20 点。
    pad = kicad.Pad(
        "1", "roundrect", kicad.Point(0.0, 0.0),
        (0.2, 0.1), net="GND", copper_layer_ids=(0,),
        roundrect_ratio=0.25)
    small = kicad.KicadBoard(
        pads=(pad,)).to_check3_elements()[0]
    assert len(small.points) == 20

def test_ur_annulus_oval_sampled_element_tongue_gap_sampling():
    # Round UR：环形圆与 oval 采样元素舌形 gap
    # 取样边界复核。真洞：KiCad oval 半圆弧此
    # 前每半圆固定 9 点（22.5° 步），弦切内缩
    # radius*(1-cos11.25°)——半径 25mil 时约
    # 0.48mil，舌形 gap 对密集采样偏大同量级
    # （合成坐实 17.44 对真 16.96），间距阈值
    # 附近可假绿。现半圆弧步数按弦高 ≤0.02mil
    # 自适应（同 roundrect/椭圆口径），gap 与
    # 密集采样差 ≤0.02mil 量级；舌形旋转全角
    # 度 gap 恒负半环宽，小半径维持 18 点。
    from geotruth import kicad

    def element(cx_mil, rot=0.0):
        pad = kicad.Pad(
            "1", "oval",
            kicad.Point(cx_mil / kicad.MIL_PER_MM, 0.0),
            (90.0 / kicad.MIL_PER_MM,
             50.0 / kicad.MIL_PER_MM),
            net="GND", copper_layer_ids=(0,),
            footprint_angle=float(rot))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()[0]

    def gap(el):
        return check3_mod._polygon_circle_annulus_gap(
            el.points, (0.0, 0.0), 30.0, 20.0)

    for rot in range(0, 180, 15):
        assert gap(element(25, rot)) == -5.0, rot
    # 半径 25mil 半圆弧加密：82 点（每半圆 40
    # 步），舌尖 gap 与密集采样真值 16.96 差
    # <0.03，不再偏大 0.48。
    el = element(84.7, 45.0)
    assert len(el.points) == 82
    assert abs(gap(el) - 16.9611855508605) < 0.03
    # 纵向 oval（高>宽）同口径加密。
    pad = kicad.Pad(
        "1", "oval", kicad.Point(0.0, 0.0),
        (50.0 / kicad.MIL_PER_MM,
         90.0 / kicad.MIL_PER_MM),
        net="GND", copper_layer_ids=(0,))
    vertical = kicad.KicadBoard(
        pads=(pad,)).to_check3_elements()[0]
    assert len(vertical.points) == 82
    # 小半径弦高本就达标，维持每半圆 8 步 18 点。
    pad = kicad.Pad(
        "1", "oval", kicad.Point(0.0, 0.0),
        (0.04, 0.02), net="GND", copper_layer_ids=(0,))
    small = kicad.KicadBoard(
        pads=(pad,)).to_check3_elements()[0]
    assert len(small.points) == 18


def test_us_cli_kicad_routing_and_trapezoid_custom_tongue_gap():
    # Round US（提交自查第一优先）：cli check3 对
    # .kicad_pcb 此前落入 .epcb2 记录解析，整板静默
    # 零元素零 finding——README 验收用例 1 实测
    # elements=0/raw_hard=0 与期望 2 条 HARD 不符。
    # 现按后缀走 kicad 直解进同一判定；六层
    # fixture 用例 2 口径不变 pin。
    from geotruth import cli
    accident = (Path(__file__).parent / "fixtures" / "kicad"
                / "sht40-bare-accident.kicad_pcb")
    out = cli.check3(str(accident), min_spacing=6.0)
    assert out["elements"] == 23, out["elements"]
    assert out["element_counts"] == {"PAD": 10, "LINE": 13}
    assert out["raw_hard"] == 2 and out["dispositioned_hard"] == 2
    assert sorted((f["kind"], f["level"])
                  for f in out["findings"]) == [
        ("FOREIGN_NET_SHORT", "HARD"),
        ("SPACING_VIOLATION", "HARD")]
    assert "malformed_record_lines" not in out
    fixed = cli.check3(str(accident.with_name(
        "sht40-mod-fixed.kicad_pcb")))
    assert fixed["elements"] == 16 and fixed["findings"] == []
    six = cli.check3(str(Path(__file__).parent / "fixtures"
                         / "sixlayer" / "fixed-node-6l.epru"))
    assert six["elements"] == 68 and len(six["findings"]) == 64
    assert six["raw_hard"] == 0 and six["dispositioned_hard"] == 0
    assert all(f["level"] == "WARN" for f in six["findings"])
    # trapezoid 精确四边形无采样：舌形旋转全角度
    # gap 恒负半环宽，点数恒 4。
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def gap(el):
        return check3_mod._polygon_circle_annulus_gap(
            el.points, (0.0, 0.0), 30.0, 20.0)

    for rot in range(0, 180, 15):
        pad = kicad.Pad(
            "1", "trapezoid",
            kicad.Point(25.0 / mil, 0.0),
            (50.0 / mil, 50.0 / mil), net="GND",
            copper_layer_ids=(0,), footprint_angle=float(rot),
            rect_delta=(20.0 / mil, 0.0))
        el = kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()[0]
        assert len(el.points) == 4 and gap(el) == -5.0, rot
    # custom gr_arc 真洞：此前固定 16 步，半径
    # 25mil 半圆弦切内缩约 0.12mil、整圆约
    # 0.48mil，舌形 gap 偏大同量级。现步数按弦高
    # ≤0.02mil 自适应（半圆 40 步），小半径维持
    # 16 步；元素数 = 锚点 1 + 步数。Round UV
    # 弦高改按外半径（+半宽）计、两端补圆端帽，
    # 元素数 = 锚点 1 + 步数 + 端帽 2。Round UZ
    # gr_arc 缺省 fill solid 建扇区多边形，元素
    # 数再 +1（44->45、19->20）。
    def arc_count(radius_mil):
        r = radius_mil / mil
        prim = kicad.CustomPrimitive(
            kind="gr_arc",
            points=(kicad.Point(r, 0.0), kicad.Point(0.0, r),
                    kicad.Point(-r, 0.0)),
            width_mm=0.1)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (0.01, 0.01), net="GND", copper_layer_ids=(0,),
            custom_primitives=(prim,))
        return len(kicad.KicadBoard(
            pads=(pad,)).to_check3_elements())

    assert arc_count(25.0) == 45
    assert arc_count(1.0) == 20


def test_ut_cli_scan_report_kicad_routing_and_custom_caps_gap():
    # Round UT：cli report/scan 对 .kicad_pcb 此前
    # 静默零元素（report findings=0 报未见异常、
    # scan inventory/placements 空）。现同 check3
    # 走 kicad 直解；check1/check2 对 KiCad 输入
    # 以 malformed_record_lines 披露不静默，pin。
    import tempfile
    from geotruth import cli, kicad
    accident = (Path(__file__).parent / "fixtures" / "kicad"
                / "sht40-bare-accident.kicad_pcb")
    scanned = cli.scan(str(accident))
    assert scanned["units"] == "mm"
    assert scanned["inventory"]["footprints"] == 3
    assert scanned["inventory"]["pads"] == 10
    assert [p["part_id"] for p in scanned["placements"]] == [
        "U1", "C1", "J1"]
    assert "malformed_record_lines" not in scanned
    with tempfile.TemporaryDirectory() as tmp:
        out = str(Path(tmp) / "r.html")
        summary = cli.report(str(accident), out)
        assert summary["findings"] == 2
        assert summary["hard"] == 2
        assert "FOREIGN_NET_SHORT" in Path(out).read_text(
            encoding="utf-8")
    assert cli.check1(str(accident))[
        "malformed_record_lines"] == 92
    demo = Path(__file__).parent / "fixtures" / "demo"
    # check2 PCB 侧 KiCad 路由（Round UU）：不再
    # malformed_record_lines 披露零器件，事故板
    # U1/C1/J1 入 unmatched_pcb（demo 位号不重合）。
    check2_result = cli.check2(str(demo / "P1.esch2"),
                               str(accident))
    assert "malformed_record_lines" not in \
        check2_result["coverage"]
    assert {u["designator"]
            for u in check2_result["unmatched_pcb"]} == {
                "U1", "C1", "J1"}
    # custom gr_line 圆端帽 / gr_poly 圆拐角：平头
    # 矩形舌尖 gap 偏大半宽量级，现端点/顶点补
    # 半宽圆盘。线段 x 38..60mil 宽 10mil 指向环
    # 带外半径 30mil：矩形 gap 8、圆帽 gap 3。
    mil = kicad.MIL_PER_MM

    def elements(prim):
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (0.01, 0.01), net="GND", copper_layer_ids=(0,),
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    line = kicad.CustomPrimitive(
        "gr_line",
        (kicad.Point(38.0 / mil, 0.0),
         kicad.Point(60.0 / mil, 0.0)),
        10.0 / mil)
    els = elements(line)
    assert len(els) == 4  # 锚点 + 矩形 + 两端圆帽
    gaps = [check3_mod._polygon_circle_annulus_gap(
        el.points, (0.0, 0.0), 30.0, 20.0)
        for el in els if hasattr(el, "points")]
    assert min(gaps) == 8.0, gaps
    circles = [el for el in els if hasattr(el, "radius")]
    assert min(check3_mod._circle_circle_annulus_gap(
        el.center, el.radius, 0.0, (0.0, 0.0), 30.0, 20.0)
        for el in circles) == 3.0
    # gr_poly 顶点圆盘：三角形舌尖 (38,0) 描边宽
    # 10mil，顶点圆盘 gap 同为 3。
    poly = kicad.CustomPrimitive(
        "gr_poly",
        (kicad.Point(38.0 / mil, 0.0),
         kicad.Point(60.0 / mil, 10.0 / mil),
         kicad.Point(60.0 / mil, -10.0 / mil)),
        10.0 / mil)
    els = elements(poly)
    circles = [el for el in els if hasattr(el, "radius")]
    assert len(circles) == 3
    assert min(check3_mod._circle_circle_annulus_gap(
        el.center, el.radius, 0.0, (0.0, 0.0), 30.0, 20.0)
        for el in circles) == 3.0
    # 零宽 gr_line/gr_poly 不补圆盘，口径不变。
    flat = kicad.CustomPrimitive(
        "gr_line",
        (kicad.Point(38.0 / mil, 0.0),
         kicad.Point(60.0 / mil, 0.0)), 0.0)
    assert len(elements(flat)) == 1
    # 畸形 .kicad_pcb 优雅报错（US 交叉残留）：
    # 括号不平衡/非 KiCad 记录 rc=1、stderr 一行、
    # 无 traceback，命令面 scan/check3/report/check4
    # 同口径。
    import contextlib
    import io
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "bad.kicad_pcb"
        for text in ('(kicad_pcb (version 1) (zone (net 1)',
                     'not sexpr at all {{{'):
            bad.write_text(text, encoding="utf-8")
            for argv in (["scan", str(bad)],
                         ["check3", str(bad)],
                         ["report", str(bad), "-o",
                          str(Path(tmp) / "o.html")],
                         ["check4", str(Path(__file__).parent
                                         / "fixtures"
                                         / "production"),
                          str(bad)]):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = cli.main(argv)
                assert rc == 1, (argv, rc)
                assert "Traceback" not in err.getvalue()
                assert err.getvalue().strip()
    # summarize_board 合并显式枚举（US 交叉残留）：
    # 披露键集合与 summarize 输出动态键一致，基础
    # 计数键不在枚举内。
    board = kicad.parse_kicad_pcb(accident)
    summary = kicad.summarize_board(board)
    assert set(summary) - {"pads", "traces", "vias",
                           "nets", "copper_layers"} <= \
        set(kicad.ZONE_DISCLOSURE_KEYS)
    assert not ({"pads", "traces", "vias", "nets",
                 "copper_layers"}
                & set(kicad.ZONE_DISCLOSURE_KEYS))


def test_uu_annulus_custom_gr_rect_gr_circle_tongue_gap():
    # Round UU：check3 环形圆与 custom gr_rect/
    # gr_circle 舌形 gap 取样边界。gr_rect 半宽外
    # 扩此前方角，角点距真铜圆 join 达
    # grow·(√2−1)——舌尖角对环带 gap 低估同量
    # 级。现四角圆弧采样（弦高 ≤0.02mil）；退化
    # 线/点矩形成胶囊/圆盘；gr_circle 精确圆盘
    # pin；零宽 gr_rect 方框口径不变。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(prim):
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (0.01, 0.01), net="GND", copper_layer_ids=(0,),
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    # gr_rect 角舌：矩形 (43,43)..(60,60)mil 描边
    # 宽 10mil（grow 5mil），左下圆角圆心 (43,43)
    # 对环带外半径 30mil：真 gap 为
    # hypot(43,43)-5-30≈25.81；方角 (38,38) gap
    # hypot(38,38)-30≈23.74 低估。采样 gap 与真
    # 值差 ≤0.02mil 量级且不低于真值（弦内切）。
    rect = kicad.CustomPrimitive(
        "gr_rect",
        (kicad.Point(43.0 / mil, 43.0 / mil),
         kicad.Point(60.0 / mil, 60.0 / mil)),
        10.0 / mil)
    els = elements(rect)
    polys = [el for el in els if hasattr(el, "points")]
    assert len(els) == 2  # 锚点 + 圆角外框
    gap = check3_mod._polygon_circle_annulus_gap(
        polys[-1].points, (0.0, 0.0), 30.0, 20.0)
    true_gap = math.hypot(43.0, 43.0) - 5.0 - 30.0
    assert true_gap - 1e-9 <= gap <= true_gap + 0.03, gap
    # 角点不再方角外扩：全部点距矩形 (43..60,
    # 43..60) 不超过 grow+弦高容差。
    for x, y in polys[-1].points:
        dx = max(43.0 - x, 0.0, x - 60.0)
        dy = max(43.0 - y, 0.0, y - 60.0)
        assert math.hypot(dx, dy) <= 5.0 + 1e-9, (x, y)
    # 退化点矩形：圆盘采样，gap=43-5-30=8。
    point_rect = kicad.CustomPrimitive(
        "gr_rect",
        (kicad.Point(43.0 / mil, 0.0),
         kicad.Point(43.0 / mil, 0.0)),
        10.0 / mil)
    els = elements(point_rect)
    polys = [el for el in els if hasattr(el, "points")]
    gap = check3_mod._polygon_circle_annulus_gap(
        polys[-1].points, (0.0, 0.0), 30.0, 20.0)
    assert 8.0 - 1e-9 <= gap <= 8.0 + 0.03, gap
    # gr_circle 精确圆盘：圆心 (43,0) 半径 5mil +
    # 半宽 5mil，gap=43-10-30=3，无采样误差。
    circle = kicad.CustomPrimitive(
        "gr_circle", (), 10.0 / mil,
        kicad.Point(43.0 / mil, 0.0), 5.0 / mil)
    els = elements(circle)
    circles = [el for el in els if hasattr(el, "radius")]
    assert len(circles) == 1
    assert abs(check3_mod._circle_circle_annulus_gap(
        circles[0].center, circles[0].radius, 0.0,
        (0.0, 0.0), 30.0, 20.0) - 3.0) < 1e-9
    # 零宽 gr_rect 方框不变：4 点、gap=43-30=13。
    flat = kicad.CustomPrimitive(
        "gr_rect",
        (kicad.Point(43.0 / mil, -5.0 / mil),
         kicad.Point(60.0 / mil, 5.0 / mil)), 0.0)
    els = elements(flat)
    polys = [el for el in els if hasattr(el, "points")]
    assert len(polys[-1].points) == 4
    assert abs(check3_mod._polygon_circle_annulus_gap(
        polys[-1].points, (0.0, 0.0), 30.0, 20.0)
        - 13.0) < 1e-9

def test_uv_annulus_custom_gr_arc_tongue_gap():
    # Round UV：check3 环形圆与 custom gr_arc 舌
    # 形 gap 取样边界。弧段矩形此前平头帽，舌
    # 尖沿切向指向环带时 gap 偏大至半宽量级
    # （合成真 8mil 判 12.99）；共线退化整弧无
    # 元素铜皮静默消失。现两端补精确圆端帽、
    # 共线按直段矩形+端帽、弦高按外半径
    # （中心线半径+半宽）计步数。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def min_gap(prim):
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (0.01, 0.01), net="GND", copper_layer_ids=(0,),
            custom_primitives=(prim,))
        els = kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, (0.0, 0.0), 30.0, 20.0))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius, 0.0,
                        (0.0, 0.0), 30.0, 20.0))
        return min(gaps), els

    # 切向舌尖：弧心 (43,57)mil 半径 57mil，起
    # 点 (43,0) 切向水平，描边宽 10mil。真铜端
    # 帽圆盘圆心 (43,0) 半径 5，gap=43-5-30=8
    # 精确（圆盘元素无采样误差）。
    arc = kicad.CustomPrimitive(
        "gr_arc",
        (kicad.Point(43.0 / mil, 0.0),
         kicad.Point(
             (43.0 + 57.0 * math.sin(math.radians(45))) / mil,
             (57.0 - 57.0 * math.cos(math.radians(45))) / mil),
         kicad.Point(100.0 / mil, 57.0 / mil)),
        10.0 / mil)
    gap, els = min_gap(arc)
    assert abs(gap - 8.0) < 1e-9, gap
    # 共线退化：直段 (43,0)-(80,0) 宽 10，端帽
    # 圆盘 gap 同为 8，铜皮不消失。
    flat = kicad.CustomPrimitive(
        "gr_arc",
        (kicad.Point(43.0 / mil, 0.0),
         kicad.Point(60.0 / mil, 0.0),
         kicad.Point(80.0 / mil, 0.0)),
        10.0 / mil)
    gap, els = min_gap(flat)
    assert abs(gap - 8.0) < 1e-9, gap
    # 外半径弦高：小半径宽描边弧（中心线半径
    # 10mil、宽 40mil，外半径 30mil）步数按外
    # 半径计，段数多于只按中心线半径的口径；
    # 弧元素数 = 步数矩形 + 2 端帽 + 锚点 +
    # 扇区（Round UZ 缺省 fill solid）。
    wide = kicad.CustomPrimitive(
        "gr_arc",
        (kicad.Point(100.0 / mil, 0.0),
         kicad.Point(110.0 / mil, 10.0 / mil),
         kicad.Point(120.0 / mil, 0.0)),
        40.0 / mil)
    _gap, els = min_gap(wide)
    seg_rad = 2.0 * math.acos(1.0 - 0.02 / 30.0)
    want_steps = max(16, int(math.ceil(math.pi / seg_rad)))
    assert len(els) == want_steps + 4, (len(els), want_steps)


def test_uw_annulus_custom_gr_poly_tongue_gap():
    # Round UW：check3 环形圆与 custom gr_poly
    # 舌形 gap 取样边界。(fill none) 此前整多
    # 边形实心入判定内腔幻影铜；2 点/1 点描
    # 边整图元静默消失；畸形点静默删点改写舌
    # 形。现 fill none 只描边、退化按线段/圆
    # 盘、畸形点整图元丢弃不猜。
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(prim):
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (0.01, 0.01), net="GND", copper_layer_ids=(0,),
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, (0.0, 0.0), 30.0, 20.0))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius, 0.0,
                        (0.0, 0.0), 30.0, 20.0))
        return min(gaps)

    tri = (kicad.Point(45.0 / mil, 20.0 / mil),
           kicad.Point(45.0 / mil, -20.0 / mil),
           kicad.Point(38.0 / mil, 0.0))
    # fill none：无实心三角形元素，舌尖顶点圆
    # 盘 gap=38-5-30=3 精确；fill solid 对照
    # 多一条实心多边形元素。
    els_none = elements(kicad.CustomPrimitive(
        "gr_poly", tri, 10.0 / mil, fill=False))
    els_solid = elements(kicad.CustomPrimitive(
        "gr_poly", tri, 10.0 / mil, fill=True))
    assert len(els_solid) == len(els_none) + 1
    assert abs(min_gap(els_none) - 3.0) < 1e-9
    # 2 点描边：线段矩形+两端帽，近端帽 gap
    # =38-5-30=3，铜皮不消失。
    els = elements(kicad.CustomPrimitive(
        "gr_poly",
        (kicad.Point(38.0 / mil, 0.0),
         kicad.Point(60.0 / mil, 0.0)),
        10.0 / mil, fill=False))
    assert abs(min_gap(els) - 3.0) < 1e-9, els
    # 1 点描边圆盘同口径。
    els = elements(kicad.CustomPrimitive(
        "gr_poly", (kicad.Point(38.0 / mil, 0.0),),
        10.0 / mil, fill=False))
    assert abs(min_gap(els) - 3.0) < 1e-9, els
    # 畸形点整图元丢弃：解析层不入表（锚点
    # 铜仍在），不删点改写舌形。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" (layer "F.Cu") '
            '(at 0 0) (pad "1" smd custom (at 0 0) '
            '(size 0.254 0.254) (layers "F.Cu") '
            '(net 1 "GND") (options (anchor rect)) '
            '(primitives (gr_poly (pts (xy 1.143 0.508) '
            '(xy bogus 0) (xy 0.9652 0)) '
            '(stroke (width 0.254) (type solid)) '
            '(fill solid))))))')
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(head, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
    assert board.pads[0].custom_primitives == ()
    assert len(board.to_check3_elements()) == 1
    # gr_arc 共线极值端点（UV 交叉残留）：mid
    # 落段外时矩形/端帽取三点最远对，极值段
    # 铜不缺失，近端帽 gap=38-5-30=3。
    els = elements(kicad.CustomPrimitive(
        "gr_arc",
        (kicad.Point(38.0 / mil, 0.0),
         kicad.Point(80.0 / mil, 0.0),
         kicad.Point(60.0 / mil, 0.0)),
        10.0 / mil))
    assert abs(min_gap(els) - 3.0) < 1e-9, els
    rects = [el.points for el in els if hasattr(el, "points")]
    assert any(max(point[0] for point in rect) == 80.0
               for rect in rects), rects


def test_ux_annulus_custom_gr_circle_rect_fill_none_tongue_gap():
    # Round UX：check3 环形圆与 custom
    # gr_circle/gr_rect fill none 舌形 gap
    # 取样边界。同 UW gr_poly 口径，此前圆/
    # 矩形 (fill none) 解析期丢 fill 恒实心
    # 入判定、内腔幻影铜假 HARD。现圆成环
    # 形圆元素（hole_radius 精确）、矩形四
    # 边描边+角圆盘，零宽 fill none 无铜，
    # fill solid 口径不变。
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(prim):
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (0.01, 0.01), net="GND", copper_layer_ids=(0,),
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, (0.0, 0.0), 30.0, 20.0))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        getattr(el, "hole_radius", 0.0),
                        (0.0, 0.0), 30.0, 20.0))
        return min(gaps)

    # gr_circle fill none：中心 48mil、半径
    # 10mil、宽 10mil，环带 33..43mil 对环
    # 形圆外半径 30 gap=3 精确；元素带洞
    # 半径 5mil。fill solid 对照洞为零。
    circle = kicad.CustomPrimitive(
        "gr_circle", (), 10.0 / mil,
        kicad.Point(48.0 / mil, 0.0), 10.0 / mil,
        fill=False)
    els = elements(circle)
    rings = [el for el in els if hasattr(el, "radius")]
    assert len(rings) == 1
    assert rings[0].radius == 15.0
    assert rings[0].hole_radius == 5.0
    assert abs(min_gap(els) - 3.0) < 1e-9
    solid = elements(kicad.CustomPrimitive(
        "gr_circle", (), 10.0 / mil,
        kicad.Point(48.0 / mil, 0.0), 10.0 / mil,
        fill=True))
    assert [el.hole_radius for el in solid
            if hasattr(el, "radius")] == [0.0]
    # 舌尖伸入环内腔：环形圆元素整落洞内时
    # gap 为正（内腔无幻影铜）——小环带圆
    # 中心同心半径 2mil 落洞半径 5mil 内，
    # 间隙 3mil；实心盘对照为负（重叠）。
    gap = check3_mod._circle_circle_annulus_gap(
        (48.0, 0.0), 15.0, 5.0, (48.0, 0.0), 2.0, 0.0)
    assert abs(gap - 3.0) < 1e-9, gap
    # 零宽 fill none 无铜：只剩锚点元素。
    els = elements(kicad.CustomPrimitive(
        "gr_circle", (), 0.0,
        kicad.Point(48.0 / mil, 0.0), 10.0 / mil,
        fill=False))
    assert len(els) == 1
    # gr_rect fill none：左边缘 x=38mil 宽
    # 10mil，描边外缘 33mil 对外半径 30
    # gap=3；无实心矩形元素（锚点+4 边+
    # 4 角盘=9），fill solid 对照锚点+1。
    rect = kicad.CustomPrimitive(
        "gr_rect",
        (kicad.Point(38.0 / mil, -20.0 / mil),
         kicad.Point(80.0 / mil, 20.0 / mil)),
        10.0 / mil, fill=False)
    els = elements(rect)
    assert len(els) == 9, els
    assert abs(min_gap(els) - 3.0) < 1e-9
    solid = elements(kicad.CustomPrimitive(
        "gr_rect",
        (kicad.Point(38.0 / mil, -20.0 / mil),
         kicad.Point(80.0 / mil, 20.0 / mil)),
        10.0 / mil, fill=True))
    assert len(solid) == 2
    # 零宽 fill none 矩形无铜。
    els = elements(kicad.CustomPrimitive(
        "gr_rect",
        (kicad.Point(38.0 / mil, -20.0 / mil),
         kicad.Point(80.0 / mil, 20.0 / mil)),
        0.0, fill=False))
    assert len(els) == 1
    # 解析层 fill 捕获：gr_circle/gr_rect
    # (fill none) 入表 fill=False，solid 对照
    # True。
    head = ('(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" (layer "F.Cu") '
            '(at 0 0) (pad "1" smd custom (at 0 0) '
            '(size 0.254 0.254) (layers "F.Cu") '
            '(net 1 "GND") (options (anchor rect)) '
            '(primitives '
            '(gr_circle (center 1.2192 0) (end 1.4732 0) '
            '(stroke (width 0.254) (type solid)) '
            '(fill none)) '
            '(gr_rect (start 0.9652 -0.508) '
            '(end 2.032 0.508) '
            '(stroke (width 0.254) (type solid)) '
            '(fill none)) '
            '(gr_circle (center 3 0) (end 3.254 0) '
            '(stroke (width 0.254) (type solid)) '
            '(fill solid))'
            '))))')
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(head, encoding="utf-8")
        board = kicad.parse_kicad_pcb(path)
    fills = [prim.fill
             for prim in board.pads[0].custom_primitives]
    assert fills == [False, False, True], fills


def test_uy_annulus_custom_anchor_circle_fill_none_tongue_gap():
    # Round UY：check3 环形圆与 custom anchor
    # circle + fill none 图元组合舌形 gap。
    # anchor circle 是锚点实心铜（短边半径圆
    # 盘），与同心 gr_circle fill none 环带组
    # 合时内腔被锚点铜填实——环形圆舌尖伸入
    # 腔内须按锚点盘判负 gap，不得因 fill
    # none 环带洞半径误判正间隙假绿；锚点盘
    # 外舌尖对环带外缘 gap 精确。anchor rect
    # 对照同口径。
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(anchor, prim):
        # 焊盘 20x20mil，anchor 半径/半宽 10mil；
        # gr_circle 中心同心半径 15mil 宽 10mil
        # fill none：环带 10..20mil，洞半径
        # 10mil 恰被锚点盘填满。
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 20.0 / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor=anchor,
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    ring = kicad.CustomPrimitive(
        "gr_circle", (), 10.0 / mil,
        kicad.Point(0.0, 0.0), 15.0 / mil,
        fill=False)
    els = elements("circle", ring)
    circles = sorted(
        (el.radius, el.hole_radius)
        for el in els if hasattr(el, "radius"))
    assert circles == [(10.0, 0.0), (20.0, 10.0)], circles
    # 环形圆（外 30/洞 20）同心舌尖：对环带
    # 元素 gap = 洞 20 - 外 20 = 0 接触，对锚
    # 点盘 gap = 20 - 10 = 10，取小为 0 不假
    # 绿为正间隙。
    gaps = [
        check3_mod._circle_circle_annulus_gap(
            el.center, el.radius, el.hole_radius,
            (0.0, 0.0), 30.0, 20.0)
        for el in els if hasattr(el, "radius")]
    assert abs(min(gaps)) < 1e-9, gaps
    # 小环形圆（外 8/洞 0）落腔内：锚点盘实
    # 心重叠 gap 负，fill none 洞不救假绿。
    gaps = [
        check3_mod._circle_circle_annulus_gap(
            el.center, el.radius, el.hole_radius,
            (0.0, 0.0), 8.0, 0.0)
        for el in els if hasattr(el, "radius")]
    assert min(gaps) < 0, gaps
    # 无锚点铜对照（尺寸趋零）：同小圆落洞内
    # gap 为正 2mil（洞 10 - 外 8）。
    pad = kicad.Pad(
        "1", "custom", kicad.Point(0.0, 0.0),
        (0.01, 0.01), net="GND",
        copper_layer_ids=(0,), custom_anchor="circle",
        custom_primitives=(ring,))
    els = kicad.KicadBoard(
        pads=(pad,)).to_check3_elements()
    gaps = [
        check3_mod._circle_circle_annulus_gap(
            el.center, el.radius, el.hole_radius,
            (0.0, 0.0), 8.0, 0.0)
        for el in els if hasattr(el, "radius")
        and el.hole_radius > 0]
    assert abs(min(gaps) - 2.0) < 1e-9, gaps


def test_uz_annulus_custom_anchor_rect_gr_arc_fill_sector_gap():
    # Round UZ：check3 环形圆与 custom anchor
    # rect + gr_arc fill 声明组合舌形 gap。合成
    # 证明：gr_arc (fill solid) 此前同 gr_line
    # 当无填充语义只描边，扇区内腔幻影空洞——
    # 环形圆舌尖伸入扇区（锚点矩形外、弧带内
    # 侧）判正间隙假绿。现 fill solid 建扇区
    # 多边形（圆心+外半径采样），fill none 只
    # 描边对照正间隙，零宽 fill solid 扇区铜
    # 仍在。
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0):
        # 锚点矩形 10x10mil（半宽 5）；gr_arc
        # 半圆半径 15mil、宽 2mil：弧带 14..16，
        # 扇区为上半圆盘（外半径 16）。
        arc = kicad.CustomPrimitive(
            "gr_arc",
            (kicad.Point(15.0 / mil, 0.0),
             kicad.Point(0.0, 15.0 / mil),
             kicad.Point(-15.0 / mil, 0.0)),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 10.0 / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(arc,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els):
        # 环形圆圆心 (0,11) 外 2/洞 0.5：锚点矩
        # 形外、弧带内侧（外缘 13 < 带内缘 14），
        # 落扇区内腔。
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, (0.0, 11.0), 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, (0.0, 11.0),
                        2.0, 0.5))
        return min(gaps)

    # fill solid：扇区铜包住舌尖，gap 负不假绿。
    assert min_gap(elements(True)) < 0
    # fill none：只描边，舌尖对弧带内缘间隙
    # 14-13=1mil（弧采样弦切内缩约 0.005mil）、
    # 锚点矩形间隙 4mil，取小约 1。
    assert abs(min_gap(elements(False)) - 1.0) < 0.01
    # 零宽 fill solid：扇区铜仍在（外半径 15）。
    assert min_gap(elements(True, 0.0)) < 0
    # 零宽 fill none：无描边无填充，只剩锚点
    # 矩形，gap 为锚点间隙 4mil。
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6


def test_va_annulus_custom_anchor_circle_gr_arc_fill_sector_gap():
    # Round VA：check3 环形圆与 custom anchor
    # circle + gr_arc fill 扇区组合舌形 gap。
    # 探针全口径正确 pin 锁定：锚点圆（短边半
    # 径）与扇区组合 solid 负 gap、none 约
    # +1mil、非方锚点/旋转一致、270° 扇区缺
    # 口象限舌尖只对锚点圆计 gap。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0, size=(10.0, 10.0),
                 angle=0.0, pts=None):
        arc = kicad.CustomPrimitive(
            "gr_arc",
            pts or (kicad.Point(15.0 / mil, 0.0),
                    kicad.Point(0.0, 15.0 / mil),
                    kicad.Point(-15.0 / mil, 0.0)),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(arc,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    assert min_gap(elements(True)) < 0
    assert abs(min_gap(elements(False)) - 1.0) < 0.01
    assert min_gap(elements(True, 0.0)) < 0
    # 零宽 none 只剩锚点圆半径 5：gap 11-5-2=4。
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6
    # 非方锚点 20x10 短边半径不变。
    assert min_gap(elements(True, size=(20.0, 10.0))) < 0
    assert abs(min_gap(elements(False, size=(20.0, 10.0)))
               - 1.0) < 0.01
    # 旋转舌尖随扇区转，gap 一致。
    for angle in (45.0, 90.0, 180.0):
        rad = math.radians(90.0 + angle)
        center = (11.0 * math.cos(rad),
                  11.0 * math.sin(rad))
        assert min_gap(elements(True, angle=angle),
                       center) < 0
        assert abs(min_gap(elements(False, angle=angle),
                           center) - 1.0) < 0.01
    # 270° 扇区缺口象限：舌尖只对锚点圆 gap 4，
    # 扇区内舌尖负 gap。
    pts = (kicad.Point(15.0 / mil, 0.0),
           kicad.Point(-15.0 * 0.70710678 / mil,
                       15.0 * 0.70710678 / mil),
           kicad.Point(0.0, -15.0 / mil))
    diag = 11.0 / math.sqrt(2.0)
    assert abs(min_gap(elements(True, pts=pts),
                       (diag, -diag)) - 4.0) < 0.01
    assert min_gap(elements(True, pts=pts),
                   (-diag, diag)) < 0


def test_vb_annulus_custom_anchor_rect_gr_poly_fill_none_gap():
    # Round VB：check3 环形圆与 custom anchor
    # rect + gr_poly fill none 描边组合舌形
    # gap。探针全口径正确 pin 锁定：fill
    # solid 方块铜包住舌尖负半环宽、fill none
    # 只描边舌尖对内缘正间隙、零宽 none 只剩
    # 锚点矩形、宽描边够到舌尖负 gap、旋转/
    # 凹 L 形缺口/重复闭合点口径一致。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0, size=(10.0, 10.0),
                 angle=0.0, pts=None):
        # gr_poly 方环半宽 15mil、宽 2mil：描边
        # 带 14..16，fill solid 为 15 半宽方块。
        poly = kicad.CustomPrimitive(
            "gr_poly",
            pts or tuple(
                kicad.Point(x / mil, y / mil)
                for x, y in ((15, 15), (-15, 15),
                             (-15, -15), (15, -15))),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(poly,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # 舌尖圆心 (0,11) 外缘 13：solid 方块内负
    # 半环宽 -0.75，none 对描边内缘 14 间隙 1。
    assert abs(min_gap(elements(True)) + 0.75) < 1e-6
    assert abs(min_gap(elements(False)) - 1.0) < 1e-6
    assert abs(min_gap(elements(True, 0.0)) + 0.75) < 1e-6
    # 零宽 none 只剩锚点矩形（半宽 5）：gap 4。
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6
    # 宽描边 6mil 带 12..18 够到舌尖负 gap；
    # 非方锚点不改描边间隙。
    assert min_gap(elements(False, 6.0)) < 0
    assert abs(min_gap(elements(False, size=(20.0, 10.0)))
               - 1.0) < 1e-6
    # 舌尖压描边带/远离：两形态同判。
    assert min_gap(elements(False), (0.0, 15.0)) < 0
    assert abs(min_gap(elements(False), (0.0, 19.0))
               - 1.0) < 1e-6
    assert abs(min_gap(elements(True), (0.0, 19.0))
               - 1.0) < 1e-6
    # 旋转舌尖随方环转，gap 一致。
    for angle in (45.0, 90.0, 180.0):
        rad = math.radians(90.0 + angle)
        center = (11.0 * math.cos(rad),
                  11.0 * math.sin(rad))
        assert min_gap(elements(True, angle=angle),
                       center) < 0
        assert abs(min_gap(elements(False, angle=angle),
                           center) - 1.0) < 1e-6
    # 凹 L 形：缺口舌尖只对锚点矩形 gap 4.5，
    # 腿内舌尖 solid 负/none 正 1。
    pts = tuple(
        kicad.Point(x / mil, y / mil)
        for x, y in ((-15, 15), (0, 15), (0, 0),
                     (15, 0), (15, -15), (-15, -15)))
    assert abs(min_gap(elements(True, pts=pts),
                       (7.5, 11.0)) - 4.5) < 1e-6
    assert abs(min_gap(elements(False, pts=pts),
                       (7.5, 11.0)) - 4.5) < 1e-6
    assert min_gap(elements(True, pts=pts),
                   (-7.5, 11.0)) < 0
    assert abs(min_gap(elements(False, pts=pts),
                       (-7.5, 11.0)) - 1.0) < 1e-6
    # 重复闭合点不改判。
    pts = tuple(
        kicad.Point(x / mil, y / mil)
        for x, y in ((15, 15), (-15, 15), (-15, -15),
                     (15, -15), (15, 15)))
    assert abs(min_gap(elements(False, pts=pts))
               - 1.0) < 1e-6
    assert min_gap(elements(True, pts=pts)) < 0

def test_vc_annulus_custom_anchor_rect_gr_circle_fill_none_gap():
    # Round VC：check3 环形圆与 custom anchor
    # rect + gr_circle fill none 描边组合舌形
    # gap。探针全口径正确 pin 锁定：fill
    # solid 整盘负 gap、fill none 环带内缘间
    # 隙 1、零宽 none 只剩锚点矩形、宽描边够
    # 到舌尖负、内/外缘相切 gap 0、偏心旋转
    # 一致、描边吞心退回实心盘、大锚点盖过
    # 环带内腔。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0, size=(10.0, 10.0),
                 angle=0.0, center=(0.0, 0.0), r=15.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width_mil / mil,
            center=kicad.Point(center[0] / mil,
                               center[1] / mil),
            radius_mm=r / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # 舌尖圆心 (0,11) 外缘 13：solid 整盘内负
    # gap，none 对环带内缘 14 间隙 1。
    assert min_gap(elements(True)) < 0
    assert abs(min_gap(elements(False)) - 1.0) < 1e-6
    assert min_gap(elements(True, 0.0)) < 0
    # 零宽 none 只剩锚点矩形（半宽 5）：gap 4。
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6
    # 宽描边 6mil 环带 12..18 够到舌尖负 gap；
    # 非方锚点不改环带间隙；小圆环带内缘 5
    # 舌尖间隙 2（锚点 gap 4 不占优）。
    assert min_gap(elements(False, 6.0)) < 0
    assert abs(min_gap(elements(False, size=(20.0, 10.0)))
               - 1.0) < 1e-6
    assert abs(min_gap(elements(False, r=6.0))
               - 2.0) < 1e-6
    # 内/外缘相切 gap 0；压环带负、远离正 1。
    assert abs(min_gap(elements(False), (0.0, 12.0))) < 1e-6
    assert abs(min_gap(elements(False), (0.0, 18.0))) < 1e-6
    assert min_gap(elements(False), (0.0, 15.0)) < 0
    assert abs(min_gap(elements(False), (0.0, 19.0))
               - 1.0) < 1e-6
    # 偏心圆旋转一致：偏心 (5,0) 舌尖 (0,11)
    # 与旋转 90° 偏心 (0,5) 舌尖 (11,0) 同 gap。
    gap_ecc = min_gap(elements(False, center=(5.0, 0.0)))
    assert gap_ecc < 0
    assert abs(min_gap(
        elements(False, center=(5.0, 0.0), angle=90.0),
        (11.0, 0.0)) - gap_ecc) < 1e-6
    # 描边吞心（宽 40 > 直径 30）退回实心盘
    # 负 gap；大锚点 40x40 盖过环带内腔，
    # 舌尖对锚点负半环宽 -0.75。
    assert min_gap(elements(False, 40.0)) < 0
    assert abs(min_gap(elements(False, size=(40.0, 40.0)))
               + 0.75) < 1e-6
    # 旋转舌尖随圆转（同心圆 gap 不变）。
    for angle in (45.0, 90.0, 180.0):
        rad = math.radians(90.0 + angle)
        center = (11.0 * math.cos(rad),
                  11.0 * math.sin(rad))
        assert abs(min_gap(elements(False, angle=angle),
                           center) - 1.0) < 1e-6

def test_vd_annulus_custom_anchor_circle_gr_circle_fill_none_gap():
    # Round VD：check3 环形圆与 custom anchor
    # circle + gr_circle fill none 描边组合舌
    # 形 gap。探针全口径正确 pin 锁定：anchor
    # 圆半径取 size 短边半宽，fill solid 整盘
    # 负 gap、fill none 环带内缘间隙 1、零宽
    # none 只剩锚点圆 gap 4、宽描边够到舌尖
    # 负、内/外缘相切 gap 0、偏心旋转一致、
    # 描边吞心退回实心盘、大锚点盖过环带内
    # 腔、非方 size 不改环带间隙。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0, size=(10.0, 10.0),
                 angle=0.0, center=(0.0, 0.0), r=15.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width_mil / mil,
            center=kicad.Point(center[0] / mil,
                               center[1] / mil),
            radius_mm=r / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # 舌尖圆心 (0,11) 外缘 13：solid 整盘
    # gap -7，none 对环带内缘 14 间隙 1；
    # 零宽 solid 盘半径 15 gap -6，零宽 none
    # 只剩锚点圆半径 5 gap 4。
    assert abs(min_gap(elements(True)) + 7.0) < 1e-6
    assert abs(min_gap(elements(False)) - 1.0) < 1e-6
    assert abs(min_gap(elements(True, 0.0)) + 6.0) < 1e-6
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6
    # 宽描边 6mil 环带 12..18 够到舌尖 gap
    # -1；非方锚点 20x10 半径仍短边半宽 5
    # 不改环带间隙；小圆环带内缘 5 舌尖间隙
    # 2（锚点 gap 4 不占优）。
    assert abs(min_gap(elements(False, 6.0)) + 1.0) < 1e-6
    assert abs(min_gap(elements(False, size=(20.0, 10.0)))
               - 1.0) < 1e-6
    assert abs(min_gap(elements(False, r=6.0))
               - 2.0) < 1e-6
    # 内/外缘相切 gap 0；压环带负、远离正 1。
    assert abs(min_gap(elements(False), (0.0, 12.0))) < 1e-6
    assert abs(min_gap(elements(False), (0.0, 18.0))) < 1e-6
    assert min_gap(elements(False), (0.0, 15.0)) < 0
    assert abs(min_gap(elements(False), (0.0, 19.0))
               - 1.0) < 1e-6
    # 偏心圆旋转一致：偏心 (5,0) 舌尖 (0,11)
    # 与旋转 90° 偏心 (0,5) 舌尖 (11,0) 同 gap。
    gap_ecc = min_gap(elements(False, center=(5.0, 0.0)))
    assert gap_ecc < 0
    assert abs(min_gap(
        elements(False, center=(5.0, 0.0), angle=90.0),
        (11.0, 0.0)) - gap_ecc) < 1e-6
    # 描边吞心（宽 40 > 直径 30）退回实心盘
    # 负 gap；大锚点圆 40 盖过环带内腔，舌
    # 尖对锚点 gap -11 占优。
    assert min_gap(elements(False, 40.0)) < 0
    assert abs(min_gap(elements(False, size=(40.0, 40.0)))
               + 11.0) < 1e-6
    # 旋转舌尖随圆转（同心圆 gap 不变）。
    for angle in (45.0, 90.0, 180.0):
        rad = math.radians(90.0 + angle)
        center = (11.0 * math.cos(rad),
                  11.0 * math.sin(rad))
        assert abs(min_gap(elements(False, angle=angle),
                           center) - 1.0) < 1e-6

def test_ve_annulus_custom_anchor_circle_gr_rect_fill_none_gap():
    # Round VE：check3 环形圆与 custom anchor
    # circle + gr_rect fill none 描边组合舌形
    # gap。探针全口径正确 pin 锁定：anchor
    # 圆半径取 size 短边半宽，fill solid 整
    # 矩形负 gap、fill none 对描边内缘间隙
    # 1、零宽 none 只剩锚点圆 gap 4、宽描
    # 边够到舌尖负、内/外缘相切 gap 0、偏
    # 心旋转一致、角部对角间隙 1、退化矩
    # 形/反序/薄矩形不幻影、大锚点盖过内
    # 腔、描边吞腔负。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0, size=(10.0, 10.0),
                 angle=0.0, rect=(-15.0, -15.0, 15.0, 15.0)):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(rect[0] / mil, rect[1] / mil),
             kicad.Point(rect[2] / mil, rect[3] / mil)),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # 舌尖圆心 (0,11) 外缘 13：solid 整矩形
    # gap -0.75（环带半厚封顶口径），none
    # 对上边描边内缘 14 间隙 1；零宽 solid
    # 同负，零宽 none 只剩锚点圆半径 5
    # gap 4 且元素只剩锚点。
    assert abs(min_gap(elements(True)) + 0.75) < 1e-6
    assert abs(min_gap(elements(False)) - 1.0) < 1e-6
    assert abs(min_gap(elements(True, 0.0)) + 0.75) < 1e-6
    assert len(elements(False, 0.0)) == 1
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6
    # 宽描边 6mil 上边 12..18 够到舌尖负；
    # 非方锚点 20x10 半径仍短边半宽 5 不改
    # 间隙；小矩形描边外缘 7 舌尖间隙 2
    # （锚点 gap 4 不占优）。
    assert min_gap(elements(False, 6.0)) < 0
    assert abs(min_gap(elements(False, size=(20.0, 10.0)))
               - 1.0) < 1e-6
    assert abs(min_gap(elements(
        False, rect=(-6.0, -6.0, 6.0, 6.0))) - 2.0) < 1e-6
    # 内/外缘相切 gap 0；压描边负、远离正 1；
    # 角部对角舌尖 (11,11) 对角盘间隙 1。
    assert abs(min_gap(elements(False), (0.0, 12.0))) < 1e-6
    assert abs(min_gap(elements(False), (0.0, 18.0))) < 1e-6
    assert min_gap(elements(False), (0.0, 15.0)) < 0
    assert abs(min_gap(elements(False), (0.0, 19.0))
               - 1.0) < 1e-6
    assert abs(min_gap(elements(False), (11.0, 11.0))
               - 1.0) < 1e-6
    # 偏心矩形旋转一致：偏心上边仍 14 间隙
    # 1，旋转 90° 舌尖随转同 gap；同心旋转
    # 舌尖随转间隙不变。
    assert abs(min_gap(elements(
        False, rect=(-10.0, -15.0, 20.0, 15.0)))
        - 1.0) < 1e-6
    assert abs(min_gap(elements(
        False, rect=(-10.0, -15.0, 20.0, 15.0),
        angle=90.0), (11.0, 0.0)) - 1.0) < 1e-6
    for angle in (45.0, 90.0, 180.0):
        rad = math.radians(90.0 + angle)
        center = (11.0 * math.cos(rad),
                  11.0 * math.sin(rad))
        assert abs(min_gap(elements(False, angle=angle),
                           center) - 1.0) < 1e-6
    # 退化矩形（start=end）/反序/薄矩形不
    # 幻影：退化 none/solid 只剩锚点 gap 4，
    # 反序间隙 1，薄矩形描边远舌尖锚点占
    # 优 gap 4。
    assert abs(min_gap(elements(
        False, rect=(15.0, 15.0, 15.0, 15.0)))
        - 4.0) < 1e-6
    assert abs(min_gap(elements(
        True, rect=(15.0, 15.0, 15.0, 15.0)))
        - 4.0) < 1e-6
    assert abs(min_gap(elements(
        False, rect=(15.0, 15.0, -15.0, -15.0)))
        - 1.0) < 1e-6
    assert abs(min_gap(elements(
        False, rect=(-15.0, -1.0, 15.0, 1.0)))
        - 4.0) < 1e-6
    # 描边吞腔（宽 40）负 gap；大锚点圆 40
    # 盖过矩形内腔，舌尖对锚点 gap -11。
    assert min_gap(elements(False, 40.0)) < 0
    assert abs(min_gap(elements(False, size=(40.0, 40.0)))
               + 11.0) < 1e-6


def test_vf_annulus_custom_anchor_rect_gr_rect_fill_none_gap():
    # Round VF：check3 环形圆与 custom anchor
    # rect + gr_rect fill none 描边组合舌形
    # gap。探针全口径正确 pin 锁定，无代码
    # 修复：fill solid 整矩形负 gap、fill
    # none 对描边内缘间隙 1、零宽 none 只剩
    # 锚点矩形 gap 4、宽描边够到舌尖负、
    # 非方锚点长边盖腔负、角部对角间隙 1、
    # 偏心旋转一致、退化矩形不幻影、大锚
    # 点盖过内腔负。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def elements(fill, width_mil=2.0, size=(10.0, 10.0),
                 angle=0.0, rect=(-15.0, -15.0, 15.0, 15.0)):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(rect[0] / mil, rect[1] / mil),
             kicad.Point(rect[2] / mil, rect[3] / mil)),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # 舌尖圆心 (0,11) 外缘 13：solid 整矩形
    # gap -0.75，none 对上边描边内缘 14 间
    # 隙 1；零宽 solid 同负，零宽 none 只剩
    # 锚点矩形上边 5 gap 4 且元素只剩锚点。
    assert abs(min_gap(elements(True)) + 0.75) < 1e-6
    assert abs(min_gap(elements(False)) - 1.0) < 1e-6
    assert abs(min_gap(elements(True, 0.0)) + 0.75) < 1e-6
    assert len(elements(False, 0.0)) == 1
    assert abs(min_gap(elements(False, 0.0)) - 4.0) < 1e-6
    # 宽描边 6mil 上边够到舌尖负；非方锚点
    # 20x10 上边仍 5 不改间隙，10x20 上边
    # 10 盖到舌尖负；小矩形描边外缘间隙 2。
    assert min_gap(elements(False, 6.0)) < 0
    assert abs(min_gap(elements(False, size=(20.0, 10.0)))
               - 1.0) < 1e-6
    assert min_gap(elements(False, size=(10.0, 20.0))) < 0
    assert abs(min_gap(elements(
        False, rect=(-6.0, -6.0, 6.0, 6.0))) - 2.0) < 1e-6
    # 内/外缘相切 gap 0；压描边负；角部对
    # 角舌尖 (11,11) 间隙 1。
    assert abs(min_gap(elements(False), (0.0, 12.0))) < 1e-6
    assert abs(min_gap(elements(False), (0.0, 18.0))) < 1e-6
    assert min_gap(elements(False), (0.0, 15.0)) < 0
    assert abs(min_gap(elements(False), (11.0, 11.0))
               - 1.0) < 1e-6
    # 偏心矩形旋转一致；同心旋转舌尖随转间
    # 隙不变。
    assert abs(min_gap(elements(
        False, rect=(-10.0, -15.0, 20.0, 15.0)))
        - 1.0) < 1e-6
    assert abs(min_gap(elements(
        False, rect=(-10.0, -15.0, 20.0, 15.0),
        angle=90.0), (11.0, 0.0)) - 1.0) < 1e-6
    for angle in (45.0, 90.0, 180.0):
        rad = math.radians(90.0 + angle)
        center = (11.0 * math.cos(rad),
                  11.0 * math.sin(rad))
        assert abs(min_gap(elements(False, angle=angle),
                           center) - 1.0) < 1e-6
    # 退化矩形/薄矩形不幻影，锚点占优 gap
    # 4；描边吞腔负；大锚点盖过内腔负。
    assert abs(min_gap(elements(
        False, rect=(15.0, 15.0, 15.0, 15.0)))
        - 4.0) < 1e-6
    assert abs(min_gap(elements(
        False, rect=(-15.0, -1.0, 15.0, 1.0)))
        - 4.0) < 1e-6
    assert min_gap(elements(False, 40.0)) < 0
    assert min_gap(elements(False, size=(40.0, 40.0))) < 0


def test_vg_annulus_custom_anchor_rect_gr_arc_major_sector_gap():
    # Round VG：check3 环形圆与 custom anchor
    # rect + gr_arc fill 扇区组合舌形 gap。
    # 合成证明：270 大弧缺口、90 小弧、非方
    # 锚点、旋转、偏心弧心 pin 锁定。真洞：
    # mid 超出 sweep 同号（start 0/mid 180/
    # end 90，真弧为反向 270 大弧）此前只处
    # 理异号、按 90 小弧采样，扇区/描边整
    # 象限错位——舌尖落真扇区判正间隙假
    # 绿、小弧区幻影铜。现异号或 |mid|>
    # |sweep| 均绕反向大弧，custom gr_arc
    # 与顶层 arc 采样同口径。
    import math
    from geotruth import kicad
    mil = kicad.MIL_PER_MM

    def point(deg, radius=15.0):
        return (radius * math.cos(math.radians(deg)),
                radius * math.sin(math.radians(deg)))

    def elements(angles, fill, width_mil=2.0,
                 size=(10.0, 10.0), angle=0.0):
        arc = kicad.CustomPrimitive(
            "gr_arc",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in (point(a) for a in angles)),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(arc,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center=(0.0, 11.0)):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # mid 超出 sweep 同号：真扇区为反向 270
    # 大弧，舌尖落 180 度扇区内负 gap、落
    # 45 度缺口正间隙；fill none 描边同绕。
    major = elements((0.0, 180.0, 90.0), True)
    assert min_gap(major, point(180.0, 11.0)) < 0
    assert min_gap(major, point(45.0, 11.0)) > 1.0
    assert min_gap(elements((0.0, 180.0, 90.0), False),
                   point(180.0, 15.0)) < 0
    # 顶层 arc 采样同口径：采样点须过 mid
    # 侧（x 负），不落小弧象限。
    samples = kicad._arc_sample_points(
        kicad.Point(15.0 / mil, 0.0),
        kicad.Point(-15.0 / mil, 0.0),
        kicad.Point(0.0, 15.0 / mil))
    assert min(p.x for p in samples) < -14.0 / mil
    # 270 大弧缺口与 90 小弧口径不变。
    assert min_gap(elements((0.0, 180.0, 270.0), True),
                   point(-45.0, 11.0)) > 1.0
    assert min_gap(elements((0.0, 45.0, 90.0), True),
                   point(45.0, 11.0)) < 0
    assert min_gap(elements((0.0, 45.0, 90.0), True),
                   point(135.0, 11.0)) > 1.0
    # 非方锚点/旋转组合：锚点长边盖腔负、
    # 旋转后扇区随转舌尖负。
    assert min_gap(elements((0.0, 90.0, 180.0), False,
                            size=(10.0, 20.0))) < 0
    assert min_gap(elements((0.0, 90.0, 180.0), True,
                            angle=90.0),
                   (-11.0, 0.0)) < 0


def test_vh_annulus_custom_anchor_rect_gr_poly_concave_gap():
    # Round VH：check3 环形圆与 custom anchor
    # rect + gr_poly fill solid 凹多边形舌形
    # gap。合成证明：凹 L 形缺口舌尖正间
    # 隙、实心区负 gap、描边扩入缺口、重复
    # 闭合点/反序/旋转口径一致 pin 锁定。
    # 真洞：custom 锚点 size 任一维为 0 时整
    # pad 图元全丢（emit 尺寸门），异网舌尖
    # 落图元铜假绿。现零锚点只跳锚点本身、
    # 图元照常入判定。
    from geotruth import kicad
    mil = kicad.MIL_PER_MM
    tongue = [(10.0, -10.0), (20.0, -10.0),
              (20.0, 0.0), (15.0, 0.0),
              (15.0, 10.0), (10.0, 10.0)]

    def elements(pts=tongue, fill=True, width_mil=0.0,
                 size=(10.0, 10.0), angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,), pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    # 缺口 (17.5,5) 正间隙 0.5；实心区负。
    assert abs(min_gap(elements(), (17.5, 5.0))
               - 0.5) < 1e-9
    assert min_gap(elements(), (12.5, 5.0)) < 0
    assert min_gap(elements(), (17.5, -5.0)) < 0
    # 描边半宽扩入缺口、重复闭合点/反序同。
    assert min_gap(elements(width_mil=2.0),
                   (17.5, 5.0)) < 0
    assert abs(min_gap(elements(tongue + [tongue[0]]),
                       (17.5, 5.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(tongue[::-1]),
                       (17.5, 5.0)) - 0.5) < 1e-9
    # 旋转 90 度缺口随转。
    assert abs(min_gap(elements(angle=90.0),
                       (-5.0, 17.5)) - 0.5) < 1e-9
    assert min_gap(elements(angle=90.0),
                   (5.0, 17.5)) < 0
    # 零锚点/单边零锚点：图元铜仍在，缺口
    # 与实心区判定不变；非 custom 零尺寸无铜
    # 口径不变。
    for size in ((0.0, 0.0), (0.0, 10.0), (10.0, 0.0)):
        els = elements(size=size)
        assert len(els) == 1, size
        assert abs(min_gap(els, (17.5, 5.0))
                   - 0.5) < 1e-9
        assert min_gap(els, (12.5, 5.0)) < 0
    # VG 交叉残留：gr_arc mid==start/mid==end
    # 退化 pin——采样只剩两端点、扇区按
    # start-end 小弧（45 度舌尖负、135 度正
    # 间隙），不绕大弧不崩溃。
    import math
    def arc_elements(angles):
        prim = kicad.CustomPrimitive(
            "gr_arc",
            tuple(kicad.Point(
                15.0 * math.cos(math.radians(a)) / mil,
                15.0 * math.sin(math.radians(a)) / mil)
                for a in angles),
            2.0 / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 10.0 / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()
    def at_deg(deg, radius=11.0):
        return (radius * math.cos(math.radians(deg)),
                radius * math.sin(math.radians(deg)))
    for angles in ((0.0, 0.0, 90.0), (0.0, 90.0, 90.0)):
        els = arc_elements(angles)
        assert min_gap(els, at_deg(45.0)) < 0, angles
        assert min_gap(els, at_deg(135.0)) > 1.0, angles
    rect_pad = kicad.Pad(
        "2", "rect", kicad.Point(0.0, 0.0),
        (0.0, 10.0 / mil), net="GND",
        copper_layer_ids=(0,))
    assert kicad.KicadBoard(
        pads=(rect_pad,)).to_check3_elements() == []


def test_vi_annulus_custom_anchor_circle_gr_poly_concave_gap():
    # Round VI：check3 环形圆与 custom anchor
    # circle + gr_poly fill solid 凹多边形舌形
    # gap。合成证明：anchor circle 半径取短
    # 边半宽、凹 L 缺口舌尖正间隙、实心区负
    # gap pin 锁定。真洞（解析层）：重复 pts
    # 静默首胜、pts 内非 xy 项静默删除改写凹
    # 形、xy 多余 token 静默、width 畸形整图
    # 元静默丢、重复 width/stroke 静默、无铜
    # 退化（缺 pts/单点零宽）静默消失、未知
    # 子节点静默。现逐项计 custom_primitive
    # unknown/malformed_point 并在 scan 同账
    # 披露。VH 交叉残留：circle 零锚点显式
    # 守卫 pin（任一维 0 不产锚点铜、图元照
    # 常判定）。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM
    tongue = [(10.0, -10.0), (20.0, -10.0),
              (20.0, 0.0), (15.0, 0.0),
              (15.0, 10.0), (10.0, 10.0)]

    def elements(size=(10.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in tongue),
            0.0, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    els = elements()
    assert abs(min_gap(els, (17.5, 5.0)) - 0.5) < 1e-9
    assert min_gap(els, (12.5, 5.0)) < 0
    assert min_gap(els, (0.0, 0.0)) < 0
    # 非方 anchor circle 半径取短边半宽。
    els = elements(size=(20.0, 10.0))
    radii = [el.radius for el in els
             if hasattr(el, "radius")]
    assert radii and abs(max(radii) - 5.0) < 1e-9
    # circle 零锚点显式守卫：只剩图元铜。
    for size in ((0.0, 0.0), (0.0, 10.0), (10.0, 0.0)):
        els = elements(size=size)
        assert len(els) == 1, size
        assert abs(min_gap(els, (17.5, 5.0))
                   - 0.5) < 1e-9
    # 解析畸形逐项计数、scan 同账。
    pts = ('(pts (xy 1 -1) (xy 2 -1) (xy 2 0) '
           '(xy 1.5 0) (xy 1.5 1) (xy 1 1))')

    def parse(prim):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            'custom (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            '(options (anchor circle)) (primitives '
            + prim + '))))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(str(path))
            scan = cli.scan(str(path))
        return board, scan

    board, scan = parse(
        f'(gr_poly {pts} (width 0) (fill solid))')
    assert board.custom_primitive_unknown_count == 0
    assert board.custom_primitive_malformed_point_count == 0
    for prim, unknown, malformed in (
            (f'(gr_poly {pts} (pts (xy 9 9) (xy 10 9) '
             '(xy 10 10)) (width 0) (fill solid))', 1, 0),
            ('(gr_poly (pts (xy 1 -1) (arc (start 2 -1) '
             '(mid 2 0) (end 1 1)) (xy 1 1)) '
             '(width 0) (fill solid))', 0, 1),
            ('(gr_poly (pts (xy 1 -1 extra) (xy 2 -1) '
             '(xy 2 1) (xy 1 1)) (width 0) '
             '(fill solid))', 0, 1),
            (f'(gr_poly {pts} (width bogus) '
             '(fill solid))', 1, 0),
            (f'(gr_poly {pts} (width 0) (width 0.5) '
             '(fill solid))', 1, 0),
            (f'(gr_poly {pts} (width 0 extra) '
             '(fill solid))', 1, 0),
            ('(gr_poly (width 0) (fill solid))', 1, 0),
            ('(gr_poly (pts) (width 0) (fill solid))',
             1, 0),
            ('(gr_poly (pts (xy 1 1)) (width 0) '
             '(fill solid))', 1, 0),
            (f'(gr_poly {pts} (stroke (width 0) '
             '(type solid)) (stroke (width 0.5) '
             '(type solid)) (fill solid))', 1, 0),
            (f'(gr_poly {pts} (width 0) (fill solid) '
             '(bogus 1))', 1, 0)):
        board, scan = parse(prim)
        assert board.custom_primitive_unknown_count \
            == unknown, prim
        assert board.custom_primitive_malformed_point_count \
            == malformed, prim
        if unknown:
            assert scan[
                "custom_primitive_unknown_count"] == unknown
        if malformed:
            assert scan[
                "custom_primitive_malformed_point_count"] \
                == malformed


def test_vj_annulus_custom_anchor_circle_gr_line_wide_stroke_gap():
    # Round VJ：check3 环形圆与 custom anchor
    # circle + gr_line 宽描边舌形 gap。合成证
    # 明：描边矩形侧边/圆端帽舌尖 gap 精确
    # pin 锁定。真洞（解析层）：非 gr_poly 图
    # 元命名点缺失/畸形整图元静默丢弃、重复
    # 命名点静默首胜、点节点额外 token 静
    # 默、未知子节点静默、零宽无铜静默，现泛
    # 化 VI gr_poly 口径逐项计 unknown/
    # malformed_point 并在 scan 同账。VI 交叉
    # 残留：(width) 缺值计 unknown（gr_poly
    # 此前静默）；gr_poly 未知子节点白名单核
    # 查（合法附属仅 pts/width/stroke/fill，
    # layer/uuid 计 unknown 不丢图元）；pts
    # 裸 token 计 malformed point 整图元丢弃
    # 口径明示。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width_mil=4.0, start=(10.0, 0.0),
                 end=(20.0, 0.0), size=(10.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(start[0] / mil, start[1] / mil),
             kicad.Point(end[0] / mil, end[1] / mil)),
            width_mil / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    els = elements()
    # 端帽舌尖/描边侧边正间隙精确，锚点与描边
    # 之间环带重叠负 gap，零宽只剩锚点。
    assert abs(min_gap(els, (24.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 4.5)) - 0.5) < 1e-9
    assert min_gap(els, (7.5, 0.0)) < 0
    assert len(elements(width_mil=0.0)) == 1
    # 退化同点宽描边成圆盘，端帽 gap 精确。
    els = elements(start=(15.0, 0.0), end=(15.0, 0.0))
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9

    def parse(prim):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            'custom (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            '(options (anchor circle)) (primitives '
            + prim + '))))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(str(path))
            scan = cli.scan(str(path))
        return board, scan

    board, scan = parse(
        '(gr_line (start 1 0) (end 2 0) (width 0.1))')
    assert board.custom_primitive_unknown_count == 0
    assert board.custom_primitive_malformed_point_count == 0
    for prim, unknown, malformed, prims in (
            ('(gr_line (start 1 0) (width 0.1))', 0, 1, 0),
            ('(gr_line (end 2 0) (width 0.1))', 0, 1, 0),
            ('(gr_line (start bogus 0) (end 2 0) '
             '(width 0.1))', 0, 1, 0),
            ('(gr_line (start 1 0) (start 9 9) '
             '(end 2 0) (width 0.1))', 1, 0, 1),
            ('(gr_line (start 1 0 extra) (end 2 0) '
             '(width 0.1))', 0, 1, 1),
            ('(gr_line (start 1 0) (end 2 0) '
             '(width 0))', 1, 0, 1),
            ('(gr_line (start 1 0) (end 2 0) '
             '(width 0.1) (bogus 1))', 1, 0, 1),
            ('(gr_rect (start 1 0) (width 0.1) '
             '(fill none))', 0, 1, 0),
            ('(gr_circle (center 1 0) (width 0.1) '
             '(fill none))', 0, 1, 0),
            # gr_arc 无 fill 节点必备性计一
            # （Round WV 更新，原缺省静默）。
            ('(gr_arc (start 1 0) (end 2 0) '
             '(width 0.1))', 1, 1, 0),
            # VI 残留：(width) 缺值计 unknown，
            # gr_poly fill solid 不再静默。
            ('(gr_line (start 1 0) (end 2 0) '
             '(width))', 1, 0, 1),
            ('(gr_poly (pts (xy 1 -1) (xy 2 -1) '
             '(xy 2 1)) (width) (fill solid))', 1, 0, 1),
            ('(gr_line (start 1 0) (end 2 0) '
             '(stroke (width) (type solid)))', 1, 0, 1),
            # VI 残留：pts 裸 token 整图元丢弃。
            ('(gr_poly (pts (xy 1 -1) bogus (xy 2 -1) '
             '(xy 2 1)) (width 0) (fill solid))',
             0, 1, 0),
            # VI 残留：白名单外附属节点计 unknown
            # 不丢图元。
            ('(gr_poly (pts (xy 1 -1) (xy 2 -1) '
             '(xy 2 1)) (width 0) (fill solid) '
             '(layer "F.Cu"))', 1, 0, 1),
            ('(gr_poly (pts (xy 1 -1) (xy 2 -1) '
             '(xy 2 1)) (width 0) (fill solid) '
             '(uuid "abc"))', 1, 0, 1),
            ('(gr_line (start 1 0) (end 2 0) '
             '(width 0.1) (uuid "abc"))', 1, 0, 1)):
        board, scan = parse(prim)
        assert board.custom_primitive_unknown_count \
            == unknown, prim
        assert board.custom_primitive_malformed_point_count \
            == malformed, prim
        assert len(board.pads[0].custom_primitives) \
            == prims, prim
        if unknown:
            assert scan[
                "custom_primitive_unknown_count"] == unknown
        if malformed:
            assert scan[
                "custom_primitive_malformed_point_count"] \
                == malformed


def test_vk_annulus_custom_anchor_rect_gr_line_wide_stroke_gap():
    # Round VK：check3 环形圆与 custom anchor
    # rect + gr_line 宽描边舌形 gap。几何探针
    # pin 锁定：矩形锚点边/描边端帽/侧边舌尖
    # gap 精确。真洞（解析层）：重复 primitives
    # 节点只取首个、后续 gr_line 舌形铜整段静
    # 默消失；pad size 缺维/负值整焊盘含锚点
    # 与图元静默丢弃零信号。现重复节点计
    # unknown 且图元合并入判定，畸形焊盘逐个
    # 计 malformed_footprint_pad_count 入 scan。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width_mil=4.0, start=(10.0, 0.0),
                 end=(20.0, 0.0), size=(10.0, 6.0)):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(start[0] / mil, start[1] / mil),
             kicad.Point(end[0] / mil, end[1] / mil)),
            width_mil / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    els = elements()
    # 端帽舌尖/描边侧边/锚点矩形边正间隙精确，
    # 锚点与描边之间环带重叠负 gap，零宽描边
    # 只剩锚点矩形。
    assert abs(min_gap(els, (24.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 4.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 5.5)) - 0.5) < 1e-9
    assert min_gap(els, (7.5, 0.0)) < 0
    assert len(elements(width_mil=0.0)) == 1
    # 退化同点宽描边成圆盘，端帽 gap 精确。
    els = elements(start=(15.0, 0.0), end=(15.0, 0.0))
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9

    def parse(pad_body, size="1 1"):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            f'custom (at 0 0) (size {size}) '
            '(layers "F.Cu") (net 1 "GND") '
            '(options (anchor rect)) '
            + pad_body + ')))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(str(path))
            scan = cli.scan(str(path))
        return board, scan

    # 重复 primitives 合并：两节点图元都在，
    # 重复节点计 unknown 一项，scan 同账。
    board, scan = parse(
        '(primitives (gr_line (start 1 0) (end 2 0) '
        '(width 0.1))) '
        '(primitives (gr_line (start 3 0) (end 4 0) '
        '(width 0.1)))')
    assert len(board.pads[0].custom_primitives) == 2
    assert board.custom_primitive_unknown_count == 1
    assert scan["custom_primitive_unknown_count"] == 1
    # pad size 缺维/负值整焊盘丢弃计数，scan 同账。
    for size in ("1", "-1 1", "1 -1", "bogus 1"):
        board, scan = parse(
            '(primitives (gr_line (start 1 0) '
            '(end 2 0) (width 0.1)))', size=size)
        assert board.pads == (), size
        assert board.malformed_footprint_pad_count == 1, size
        assert scan[
            "malformed_footprint_pad_count"] == 1, size
    # 图元裸标量 token 逐个计 unknown（VJ 交叉
    # 残留），几何照常入表。
    for prim in (
            '(primitives (gr_line bogus (start 1 0) '
            '(end 2 0) (width 0.1)))',
            '(primitives (gr_poly bogus '
            '(pts (xy 1 -1) (xy 2 -1) (xy 2 1)) '
            '(width 0) (fill solid)))'):
        board, scan = parse(prim)
        assert len(board.pads[0].custom_primitives) == 1
        assert board.custom_primitive_unknown_count == 1, prim
        assert scan["custom_primitive_unknown_count"] == 1
    # 正常形态零计数。
    board, scan = parse(
        '(primitives (gr_line (start 1 0) (end 2 0) '
        '(width 0.1)))')
    assert board.malformed_footprint_pad_count == 0
    assert "malformed_footprint_pad_count" not in scan


def test_vl_annulus_custom_anchor_rect_gr_arc_sector_gap():
    # Round VL：check3 环形圆与 custom anchor
    # rect + gr_arc fill 扇区舌形 gap。几何探
    # 针 pin：扇区舌尖/锚点边 gap 精确、扇区
    # 外象限不幻影、fill none 只描边、零宽
    # none 只剩锚点。真洞：start==end 且 mid
    # 对径整圆扇区三点行列式为零落共线分支，
    # 整圆盘/圆环静默消失只剩锚点；mid 与端
    # 点重合弧向不可判同静默消失。现整圆采样
    # 建铜（顶层 arc 走线同口径），mid 重合计
    # malformed point 整图元丢弃不猜。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(fill=True, width_mil=0.0,
                 pts=((15.0, 0.0), (10.6066, 10.6066),
                      (0.0, 15.0))):
        prim = kicad.CustomPrimitive(
            "gr_arc",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 6.0 / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        gaps = []
        for el in els:
            if hasattr(el, "points"):
                gaps.append(
                    check3_mod._polygon_circle_annulus_gap(
                        el.points, center, 2.0, 0.5,
                        getattr(el, "holes", ())))
            elif hasattr(el, "radius"):
                gaps.append(
                    check3_mod._circle_circle_annulus_gap(
                        el.center, el.radius,
                        el.hole_radius, center, 2.0, 0.5))
        return min(gaps)

    els = elements()
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert min_gap(els, (7.07, 7.07)) < 0
    assert min_gap(els, (-12.374, 12.374)) > 9
    assert len(elements(fill=False, width_mil=0.0)) == 1
    # 整圆扇区：圆盘舌尖 gap 精确，元素不丢。
    els = elements(pts=((15.0, 0.0), (-15.0, 0.0),
                        (15.0, 0.0)))
    assert len(els) == 2
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 0.02
    assert min_gap(els, (-7.07, -7.07)) < 0

    def parse(body):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            'custom (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            '(options (anchor rect)) '
            + body + ')))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(str(path))
            scan = cli.scan(str(path))
        return board, scan

    # 整圆入表建铜零计数；mid 重合计数丢弃，
    # scan 同账。
    board, scan = parse(
        '(primitives (gr_arc (start 1 0) (mid -1 0) '
        '(end 1 0) (width 0) (fill solid)))')
    assert len(board.pads[0].custom_primitives) == 1
    assert len(board.to_check3_elements()) == 2
    assert board.custom_primitive_malformed_point_count == 0
    for body in (
            '(primitives (gr_arc (start 1 0) (mid 1 0) '
            '(end 0 1) (width 0) (fill solid)))',
            '(primitives (gr_arc (start 1 0) (mid 0 1) '
            '(end 0 1) (width 0) (fill solid)))'):
        board, scan = parse(body)
        assert board.pads[0].custom_primitives == ()
        assert board.custom_primitive_malformed_point_count == 1
        assert scan[
            "custom_primitive_malformed_point_count"] == 1

def test_vm_annulus_custom_anchor_circle_full_gr_arc_gap():
    # Round VM：check3 环形圆与 custom anchor
    # circle + 整圆 gr_arc stroke/fill 舌形
    # gap。合成证明改前：整圆采样多边形/矩形
    # 串对侧舌尖 gap 0.5199（弦切误差近
    # 0.02mil）、fill none 宽描边 70 元素；
    # stroke 未知子节点/type 畸形/color 畸形
    # 全静默。现整圆精确圆/环元素（同
    # gr_circle），舌尖 gap 精确、元素恒 2
    # （锚点+整圆）；stroke 子节点逐项计数。
    # VL 交叉残留口径 pin：start==end 且 mid
    # 任意方向（偏心）按 start-mid 为直径定义
    # 整圆，mid 按构造对径、不计 malformed。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(fill=True, width_mil=0.0,
                 pts=((15.0, 0.0), (-15.0, 0.0),
                      (15.0, 0.0))):
        prim = kicad.CustomPrimitive(
            "gr_arc",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 10.0 / mil), net="GND",
            copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._circle_circle_annulus_gap(
                el.center, el.radius, el.hole_radius,
                center, 2.0, 0.5) for el in els)

    els = elements()
    assert len(els) == 2
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0)) - 0.5) < 1e-9
    els = elements(width_mil=4.0)
    assert len(els) == 2
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9
    els = elements(fill=False, width_mil=4.0)
    assert len(els) == 2
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9
    # 环带内腔舌尖：内半径 13，舌外缘 12
    # （避开锚点长轴，落短轴侧内腔）。
    assert abs(min_gap(els, (0.0, 10.0)) - 1.0) < 1e-9
    assert len(elements(fill=False, width_mil=0.0)) == 1
    # 偏心 mid：圆心 (7.5,7.5)、半径 15/sqrt2，
    # 沿圆心->start 方向舌尖 gap 精确 0.5。
    els = elements(pts=((15.0, 0.0), (0.0, 15.0),
                        (15.0, 0.0)))
    assert len(els) == 2
    reach = 15.0 / (2 ** 0.5) + 2.5
    point = (7.5 + reach / (2 ** 0.5),
             7.5 + reach / (2 ** 0.5))
    assert abs(min_gap(els, point) - 0.5) < 1e-9

    def parse(body):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            'custom (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            '(options (anchor circle)) '
            '(primitives (gr_arc (start 1 0) '
            '(mid -1 0) (end 1 0) '
            + body + ')))))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(str(path))
            scan = cli.scan(str(path))
        return board, scan

    board, scan = parse(
        '(stroke (width 0.1) (type dash) '
        '(color 0 0 0 1)) (fill none)')
    assert board.custom_primitive_unknown_count == 0
    assert len(board.to_check3_elements()) == 2
    for body in (
            '(stroke (width 0.1) (bogus 1)) (fill none)',
            '(stroke bogus (width 0.1)) (fill none)',
            '(stroke (width 0.1) (type bogus)) '
            '(fill none)',
            '(stroke (width 0.1) (type dash extra)) '
            '(fill none)',
            '(stroke (width 0.1) (color 1 2)) '
            '(fill none)'):
        board, scan = parse(body)
        assert board.custom_primitive_unknown_count == 1, \
            (body, board.custom_primitive_unknown_count)
        assert scan[
            "custom_primitive_unknown_count"] == 1


def test_vn_annulus_custom_anchor_oval_full_gr_arc_gap():
    # Round VN：check3 环形圆与 custom anchor
    # oval + 整圆 gr_arc stroke/fill 舌形
    # gap。合成证明改前：(anchor oval) 计
    # unknown 并回退 rect，锚点四角幻影铜使
    # 对角舌尖 gap 低估（假 HARD 方向）。现
    # anchor oval 按胶囊构造（同 shape oval
    # 自适应采样、弦高 ≤0.02mil），长轴端舌
    # 尖 gap 精确、短轴侧 gap 误差 ≤0.02；
    # 整圆 gr_arc 精确圆/环元素恒在，零宽
    # fill none 只剩锚点；等宽高退化为圆，
    # 零尺寸锚点不产铜、图元照常。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(fill=True, width_mil=0.0,
                 size_mil=(30.0, 10.0),
                 pts=((15.0, 0.0), (-15.0, 0.0),
                      (15.0, 0.0))):
        prim = kicad.CustomPrimitive(
            "gr_arc",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size_mil[0] / mil, size_mil[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    # 锚点胶囊长轴端 x=15 与整圆外缘 x=15
    # 同伸：舌外缘 17.5 处 gap 精确 0.5。
    els = elements()
    assert len(els) == 2
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    # 短轴侧：锚点 y=5、整圆上缘 y=15，舌落
    # (0, 17.5) 外缘 15，gap 0.5（整圆主导）；
    # 舌落锚点短轴外 (0, 7.5) 外缘 5 与锚点
    # 相切方向 gap 误差 ≤0.02（采样弦高）。
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    els = elements(fill=False, width_mil=4.0)
    assert len(els) == 2
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9
    # 环带内腔舌尖：内半径 13，舌外缘 12
    # （避开锚点长轴，落短轴侧内腔）。
    assert abs(min_gap(els, (0.0, 10.0)) - 1.0) < 1e-9
    assert len(elements(fill=False, width_mil=0.0)) == 1
    # 等宽高 anchor oval 退化为圆；零宽锚点
    # 不产铜、整圆图元照常。
    els = elements(size_mil=(10.0, 10.0))
    assert len(els) == 2
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert len(elements(size_mil=(0.0, 10.0))) == 1

    def parse(anchor):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            'custom (at 0 0) (size 2 1) '
            '(layers "F.Cu") (net 1 "GND") '
            f'(options (anchor {anchor})) '
            '(primitives (gr_arc (start 1 0) '
            '(mid -1 0) (end 1 0) '
            '(stroke (width 0.1)) (fill none))))))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            board = kicad.parse_kicad_pcb(str(path))
            scan = cli.scan(str(path))
        return board, scan

    board, scan = parse("oval")
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert len(board.to_check3_elements()) == 2
    board, scan = parse("bogus")
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 1
    assert scan["custom_primitive_unknown_count"] == 1


def test_vp_stroke_color_length_guard():
    # Round VP（VO 交叉残留）：color 守卫断
    # 言自 VN 整圆 gr_arc 测试拆独立函数
    # （VM 残留 alpha/RGB 范围 + VO 残留显
    # 式长度守卫），合法四分量零计数明示。
    from geotruth import kicad
    # VM 交叉残留：color alpha/RGB 范围校验
    # （alpha 2、R 300 此前静默通过）；多
    # stroke 内部畸形逐项展开（重复节点 1 +
    # 未知子节点/type 畸形/color 畸形各 1）。
    def parse_stroke(body):
        text = (
            '(kicad_pcb (version 20240108) '
            '(layers (0 "F.Cu" signal)) (net 0 "") '
            '(net 1 "GND") (footprint "X" '
            '(layer "F.Cu") (at 0 0) (pad "1" smd '
            'custom (at 0 0) (size 1 1) '
            '(layers "F.Cu") (net 1 "GND") '
            '(options (anchor oval)) '
            '(primitives (gr_arc (start 1 0) '
            '(mid -1 0) (end 1 0) '
            + body + ' (fill none))))))')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_pcb"
            path.write_text(text, encoding="utf-8")
            return kicad.parse_kicad_pcb(
                str(path)).custom_primitive_unknown_count

    assert parse_stroke(
        '(stroke (width 0.1) (color 0 0 0 1))') == 0
    assert parse_stroke(
        '(stroke (width 0.1) (color 0 0 0 2))') == 1
    assert parse_stroke(
        '(stroke (width 0.1) (color 300 0 0 1))') == 1
    assert parse_stroke(
        '(stroke (width 0.1)) '
        '(stroke (bogus 1) (type bogus) '
        '(color 1 2))') == 4
    assert parse_stroke(
        '(stroke (width 0.1)) '
        '(stroke (width 0.2))') == 1
    # color 显式长度守卫（VO，VN 交叉残留）：
    # 分量不足/过多各计一、不越界崩溃。
    for color in ('(color 1 2)', '(color 0 0 0)',
                  '(color 0 0 0 1 9)'):
        assert parse_stroke(
            f'(stroke (width 0.1) {color})') == 1, color

    # 合法四分量边界值零计数（VO 交叉残留
    # 补断言）：RGB 255/alpha 1 与全零均合法。
    assert parse_stroke(
        '(stroke (width 0.1) '
        '(color 255 255 255 1))') == 0
    assert parse_stroke(
        '(stroke (width 0.1) (color 0 0 0 0))') == 0


def test_vo_annulus_custom_anchor_oval_gr_arc_sector_gap():
    # Round VO：check3 环形圆与 custom anchor
    # oval + gr_arc 非整圆扇区舌形 gap。合成
    # 复核：四分之一扇区 fill solid 舌尖对角
    # gap 采样误差 ≤0.02mil，fill+描边外包络
    # 半径+半宽，fill none 环带内腔 gap 同
    # 口径；270° 大弧缺失象限不幻影铜、扇区
    # 内舌尖照常；半圆扇区平边侧锚点胶囊主
    # 导。文件解析 anchor oval + 非整圆
    # gr_arc 零 unknown、元素入判定。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(fill=True, width_mil=0.0,
                 size_mil=(30.0, 10.0),
                 pts=((15.0, 0.0), (10.6066, 10.6066),
                      (0.0, 15.0))):
        prim = kicad.CustomPrimitive(
            "gr_arc",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width_mil / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size_mil[0] / mil, size_mil[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,))
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    # 四分之一扇区对角舌尖：扇区外缘 r15，
    # 舌内缘 r17.5 中心 r19.5 处 gap 0.5
    # （采样弦高误差 ≤0.02，方向只偏大）。
    els = elements()
    assert len(els) == 2
    gap = min_gap(els, (12.374, 12.374))
    assert 0.48 <= gap <= 0.52, gap
    # fill solid + 描边宽 4：外包络 r17，舌
    # 中心 r19.5 gap 0.5 同口径；fill none
    # 只描边外缘同 r17。
    for fill in (True, False):
        els = elements(fill=fill, width_mil=4.0)
        gap = min_gap(els, (13.788, 13.788))
        assert 0.48 <= gap <= 0.52, (fill, gap)
    # fill none 环带内腔：内半径 13，舌外缘
    # r12 gap 1.0（小锚点避开胶囊主导）。
    els = elements(fill=False, width_mil=4.0,
                   size_mil=(10.0, 10.0))
    gap = min_gap(els, (7.071, 7.071))
    assert 1.0 - 0.02 <= gap <= 1.0 + 1e-9, gap
    # 270° 大弧：扇区内 SW 对角舌尖 gap 0.5
    # 口径，缺失 SE 象限舌尖只受锚点胶囊
    # 约束（gap 0.071 精确、无扇区幻影铜）。
    major = ((15.0, 0.0), (-10.6066, 10.6066),
             (0.0, -15.0))
    els = elements(pts=major)
    gap = min_gap(els, (-12.374, -12.374))
    assert 0.48 <= gap <= 0.52, gap
    assert abs(min_gap(els, (7.071, -7.071))
               - 0.071) < 1e-6
    # 半圆扇区平边侧：锚点胶囊底 y=-5 主导，
    # 舌顶 y=-5.5 gap 精确 0.5。
    els = elements(pts=((15.0, 0.0), (0.0, 15.0),
                        (-15.0, 0.0)))
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 文件解析：anchor oval + 非整圆 gr_arc
    # fill solid 零 unknown，锚点+扇区两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start 1 0) '
        '(mid 0.7071 0.7071) (end 0 1) '
        '(stroke (width 0.1)) (fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) >= 2
    # oval_stadium_points 模块级（VO，VN 交叉
    # 残留）：此前嵌套闭包不可直测，现模块级
    # 构造包络半宽/半高精确（长轴端采样点
    # 内缩 ≤0.02mil 弦高口径）。
    for width, height in ((2.0, 1.0), (1.0, 2.0)):
        pts = kicad.oval_stadium_points(width, height)
        assert abs(max(y for _x, y in pts)
                   - height / 2.0) \
            <= 0.02 / mil + 1e-9
        assert abs(max(x for x, _y in pts)
                   - width / 2.0) \
            <= 0.02 / mil + 1e-9


def test_vp_annulus_custom_anchor_oval_gr_circle_fill_none_gap():
    # Round VP：check3 环形圆与 custom anchor
    # oval + gr_circle fill none 环带舌形
    # gap。合成复核几何 sound pin 锁定：环带
    # 外缘对角/+x 舌尖 gap 0.5（采样误差
    # ≤0.02mil）、小锚点环带内腔 gap 1.0、
    # 胶囊顶边主导 gap 精确 0.5、零宽 none
    # 只剩胶囊、fill solid 整盘同外缘、描边
    # 吞心退回实心盘负 gap、旋转 90° 胶囊随
    # 转、竖 oval 长轴舌尖 0.5。文件解析
    # anchor oval + gr_circle fill none 零
    # unknown、锚点+环带两元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(30.0, 10.0), r=15.0,
                 width=4.0, fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(0.0, 0.0),
            radius_mm=r / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 环带外缘 r17：对角舌内缘 r17.5 gap
    # 0.5 采样口径，+x 轴向精确 0.5。
    gap = min_gap(els, (13.788, 13.788))
    assert 0.48 <= gap <= 0.52, gap
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9
    # 胶囊顶边 y=5 主导：舌底 y=5.5 精确
    # 0.5（环带内缘 y=13 不占优）。
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    # 小锚点环带内腔：内半径 13，舌外缘
    # r12 gap 1.0 采样口径。
    els = elements(size=(10.0, 10.0))
    gap = min_gap(els, (7.071, 7.071))
    assert 1.0 - 0.02 <= gap <= 1.0 + 0.02, gap
    # 零宽 none 只剩胶囊一元素；fill solid
    # 整盘外缘 r17 对角同 0.5 口径；描边吞
    # 心（宽 40）退回实心盘负 gap。
    assert len(elements(width=0.0)) == 1
    gap = min_gap(elements(fill=True),
                  (13.788, 13.788))
    assert 0.48 <= gap <= 0.52, gap
    assert min_gap(elements(width=40.0),
                   (0.0, 11.0)) < 0
    # 旋转 90° 胶囊长轴转竖：侧边 x=5 主导
    # 舌内缘 x=5.5 精确 0.5；竖 oval 长轴
    # 舌尖 y=19.5 对环带外缘精确 0.5。
    assert abs(min_gap(elements(angle=90.0),
                       (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(size=(10.0, 30.0)),
                       (0.0, 19.5)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_circle fill
    # none 零 unknown，锚点+环带两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle (center 0 0) '
        '(end 1 0) (stroke (width 0.1)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_vq_annulus_custom_anchor_oval_gr_rect_fill_none_gap():
    # Round VQ：check3 anchor oval 与 gr_rect
    # fill none 舌形 gap。合成复核几何 sound
    # pin 锁定：矩形框外缘/内腔舌尖 gap 精确
    # 0.5、角部圆 join 对角 gap 0.828、胶囊
    # 顶边主导 0.5、零宽 none 只剩胶囊、fill
    # solid 内腔实心负 gap、描边吞腔退回实心
    # 负 gap、旋转 90° 胶囊随转、退化点矩形
    # 成圆盘。文件解析 anchor oval + gr_rect
    # fill none 零 unknown、锚点+四边+四角九
    # 元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(30.0, 10.0),
                 rect=((-20.0, -15.0), (20.0, 15.0)),
                 width=4.0, fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in rect),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 9
    # 框外缘 x=22/y=17、内腔 x=18/y=13：四向
    # 舌尖 gap 精确 0.5；角部圆 join 中心
    # (20,15) 半径 2，对角舌 gap 0.828。
    assert abs(min_gap(els, (24.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 19.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 10.5)) - 0.5) < 1e-9
    gap = min_gap(els, (23.414, 18.414))
    assert abs(gap - 0.828) < 0.01, gap
    # 胶囊顶边 y=5 主导：舌底 y=5.5 精确 0.5
    # （框内腔 y=13 不占优）。
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    # 零宽 none 只剩胶囊；fill solid 内腔实心
    # 负 gap；描边宽 40 吞腔退回实心负 gap。
    assert len(elements(width=0.0)) == 1
    assert min_gap(elements(fill=True), (0.0, 7.5)) < 0
    assert min_gap(elements(width=40.0), (0.0, 7.5)) < 0
    # 旋转 90° 胶囊长轴转竖：侧边 x=5 主导舌
    # 内缘 x=5.5 精确 0.5；退化点矩形成圆盘
    # 舌尖 gap 精确 0.5。
    assert abs(min_gap(elements(angle=90.0),
                       (7.5, 0.0)) - 0.5) < 1e-9
    els = elements(rect=((25.0, 0.0), (25.0, 0.0)))
    assert abs(min_gap(els, (29.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_rect fill
    # none 零 unknown，九元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect (start -1 -1) '
        '(end 1 1) (stroke (width 0.1)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_vr_annulus_custom_anchor_oval_gr_poly_fill_none_gap():
    # Round VR：check3 anchor oval 与 gr_poly
    # fill none 舌形 gap。合成复核几何 sound
    # pin 锁定：矩形多边形框外缘/内腔四向舌
    # 尖 gap 精确 0.5、角部圆 join 对角
    # 0.828、胶囊顶边主导 0.5、零宽 none 只
    # 剩胶囊、fill solid 内腔实心负 gap、描
    # 边吞腔负 gap、旋转 90° 胶囊随转、凹多
    # 边形缺口内舌 gap 精确、2 点退化线段描
    # 边舌尖 0.5。文件解析 anchor oval +
    # gr_poly fill none 零 unknown、九元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(30.0, 10.0),
                 pts=((-20.0, -15.0), (20.0, -15.0),
                      (20.0, 15.0), (-20.0, 15.0)),
                 width=4.0, fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 9
    assert abs(min_gap(els, (24.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 19.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 10.5)) - 0.5) < 1e-9
    gap = min_gap(els, (23.414, 18.414))
    assert abs(gap - 0.828) < 0.01, gap
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert len(elements(width=0.0)) == 1
    assert min_gap(elements(fill=True), (0.0, 7.5)) < 0
    assert min_gap(elements(width=40.0), (0.0, 7.5)) < 0
    assert abs(min_gap(elements(angle=90.0),
                       (7.5, 0.0)) - 0.5) < 1e-9
    # 凹多边形缺口（x>0,y>0 象限无铜）：小锚
    # 点时缺口舌到竖边描边 x=2 精确 gap 6，
    # 缺口不被幻影铜填充。
    notch = ((-20.0, -15.0), (20.0, -15.0),
             (20.0, 0.0), (0.0, 0.0), (0.0, 15.0),
             (-20.0, 15.0))
    els = elements(size=(10.0, 10.0), pts=notch)
    assert abs(min_gap(els, (10.0, 10.5)) - 6.0) < 1e-9
    # 2 点退化线段描边：端帽/侧边舌尖 0.5。
    els = elements(pts=((25.0, 0.0), (25.0, 10.0)))
    assert abs(min_gap(els, (29.5, 5.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_poly fill
    # none 零 unknown，九元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts (xy -1 -1) '
        '(xy 1 -1) (xy 1 1) (xy -1 1)) '
        '(stroke (width 0.1)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_vs_annulus_custom_anchor_oval_gr_arc_fill_none_gap():
    # Round VS：check3 anchor oval 与 gr_arc
    # fill none 环带舌形 gap。合成复核几何
    # sound pin 锁定：半圆弧环带外缘/内腔舌
    # 尖 gap 0.5（采样误差 ≤0.02mil）、端帽
    # 精确 0.5、缺失半圆无幻影铜、胶囊顶边
    # 主导、零宽 none 只剩胶囊、fill solid
    # 扇区内腔负 gap、描边吞腔负 gap、旋转
    # 90° 弧随转。文件解析 anchor oval +
    # gr_arc fill none 零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(30.0, 10.0), width=4.0,
                 fill=False, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((15.0, 0.0), (0.0, 15.0),
                         (-15.0, 0.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 环带外半径 17/内半径 13：顶舌外缘与
    # 内腔舌 gap 0.5 采样口径；端帽中心
    # (15,0) 半径 2 与胶囊尖同点，+x 舌尖
    # 精确 0.5；缺失下半圆舌只对胶囊底边
    # gap 12.5，无幻影铜。
    gap = min_gap(els, (0.0, 19.5))
    assert 0.48 <= gap <= 0.52, gap
    gap = min_gap(els, (0.0, 10.5))
    assert 0.48 <= gap <= 0.52, gap
    assert abs(min_gap(els, (19.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -19.5)) - 12.5) < 1e-9
    # 旋转 90°：胶囊长轴转竖顶尖 y=15，顶
    # 舌精确 0.5；弧转至 -x 半圆，左舌对环
    # 带外缘 0.5 采样口径，+x 缺失半圆舌只
    # 对胶囊侧边 x=5 gap 12.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 19.5)) - 0.5) < 1e-9
    gap = min_gap(els, (-19.5, 0.0))
    assert 0.48 <= gap <= 0.52, gap
    assert abs(min_gap(els, (19.5, 0.0)) - 12.5) < 1e-9
    # 零宽 none 只剩胶囊；fill solid 扇区内
    # 腔实心负 gap；描边宽 40 吞腔负 gap。
    assert len(elements(width=0.0)) == 1
    assert min_gap(elements(fill=True), (0.0, 10.5)) < 0
    assert min_gap(elements(width=40.0), (0.0, 10.5)) < 0
    # 竖 oval 长轴舌尖对环带外缘采样口径。
    gap = min_gap(elements(size=(10.0, 30.0)),
                  (0.0, 19.5))
    assert 0.48 <= gap <= 0.52, gap
    # 文件解析：anchor oval + gr_arc fill
    # none 零 unknown，锚点+弧段多元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start 1 0) '
        '(mid 0 1) (end -1 0) '
        '(stroke (width 0.1)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2

def test_vt_annulus_custom_anchor_oval_gr_line_wide_stroke_gap():
    # Round VT：check3 anchor oval 与 gr_line
    # 宽描边舌形 gap。合成复核几何 sound
    # pin 锁定：胶囊 30x10 与水平宽描边线
    # （y=12、宽 4）之间舌尖 gap 精确 0.5、
    # 圆端帽舌尖 0.5、线上方 0.5、胶囊下
    # 方 0.5、斜线垂距舌尖 0.5、零宽只剩
    # 胶囊、旋转 90° 随转。文件解析 anchor
    # oval + gr_line 零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=4.0, angle=0.0,
                 pts=((-15.0, 12.0), (15.0, 12.0))):
        prim = kicad.CustomPrimitive(
            "gr_line",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 胶囊 + 描边矩形 + 两圆端帽。
    assert len(els) == 4
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (19.5, 12.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 16.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 斜线 (-15,-3)-(15,27) 宽 4：法向舌尖
    # 垂距 gap 精确 0.5（矩形边判定）。
    import math
    els = elements(pts=((-15.0, -3.0), (15.0, 27.0)))
    n = (-1.0 / math.sqrt(2.0), 1.0 / math.sqrt(2.0))
    center = (n[0] * 4.5, 12.0 + n[1] * 4.5)
    assert abs(min_gap(els, center) - 0.5) < 1e-6
    # 零宽只剩胶囊，舌尖对胶囊顶仍 0.5；
    # 宽描边吞舌负 gap。
    assert len(elements(width=0.0)) == 1
    assert abs(min_gap(elements(width=0.0),
                       (0.0, 7.5)) - 0.5) < 1e-9
    assert min_gap(elements(width=20.0),
                   (0.0, 7.5)) < 0
    # 旋转 90°：线转竖 x=-12，左舌与上端
    # 帽舌尖精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.0, 19.5)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_line 零
    # unknown，锚点+描边多元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_line (start -1 0.5) '
        '(end 1 0.5) '
        '(stroke (width 0.1)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_vu_annulus_custom_anchor_oval_gr_poly_fill_solid_gap():
    # Round VU：check3 anchor oval 与 gr_poly
    # fill solid 舌形 gap。合成复核几何 sound
    # pin 锁定：胶囊 30x10 与实心矩形舌
    # (y 10..14) 之间舌尖 gap 精确 0.5、舌
    # 上方 0.5、凹口内舌尖 0.5、宽描边外扩
    # 后上方 0.5、旋转 90° 随转。文件解析
    # anchor oval + gr_poly fill solid 零
    # unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(pts, width=0.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    rect = ((-15.0, 10.0), (15.0, 10.0),
            (15.0, 14.0), (-15.0, 14.0))
    els = elements(rect)
    # 胶囊 + 实心多边形。
    assert len(els) == 2
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 16.5)) - 0.5) < 1e-9
    # 侧舌：多边形/胶囊端同在 x=15，gap 2.5。
    assert abs(min_gap(els, (19.5, 12.0)) - 2.5) < 1e-9
    # 凹口 U 形：口内舌尖距口壁 0.5，口底
    # 内铜负 gap（实心不挖腔）。
    u_shape = ((-15.0, 10.0), (15.0, 10.0),
               (15.0, 20.0), (5.0, 20.0),
               (5.0, 14.0), (-5.0, 14.0),
               (-5.0, 20.0), (-15.0, 20.0))
    els = elements(u_shape)
    assert abs(min_gap(els, (0.0, 16.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 11.5)) < 0
    # 宽描边 4 外扩 2：舌上方 gap 仍 0.5，
    # 胶囊舌被描边吞没负 gap。
    els = elements(rect, width=4.0)
    assert abs(min_gap(els, (0.0, 18.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 7.5)) < 0
    # 旋转 90°：舌转左 x -14..-10，左舌与
    # 舌外侧 gap 精确 0.5。
    els = elements(rect, angle=90.0)
    assert abs(min_gap(els, (-7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-16.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_poly fill
    # solid 零 unknown，锚点+多边形两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts (xy -1 0.5) '
        '(xy 1 0.5) (xy 1 1) (xy -1 1)) '
        '(stroke (width 0)) (fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_vv_annulus_custom_anchor_oval_gr_circle_fill_solid_gap():
    # Round VV：check3 anchor oval 与 gr_circle
    # fill solid 舌形 gap。合成复核几何 sound
    # pin 锁定：实心盘 r15 轴向舌尖 gap 精确
    # 0.5、对角采样口径、盘内舌负 gap、宽描
    # 边外扩 r17 后 0.5、零宽 solid 仍成盘
    # （与 fill none 零宽只剩胶囊对照）、偏心
    # 盘舌尖 0.5、旋转 90° 胶囊随转盘不变。
    # 文件解析 anchor oval + gr_circle fill
    # solid 零 unknown、锚点+盘两元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(30.0, 10.0), r=15.0,
                 width=0.0, fill=True, angle=0.0,
                 center=(0.0, 0.0)):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                center[0] / mil, center[1] / mil),
            radius_mm=r / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 轴向舌尖对盘缘/胶囊尖精确 0.5，顶舌
    # 只对盘缘 0.5，对角采样口径，盘内负。
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    gap = min_gap(els, (12.374, 12.374))
    assert 0.48 <= gap <= 0.52, gap
    assert min_gap(els, (0.0, 10.5)) < 0
    # 宽描边 4 外扩 r17：舌尖 gap 仍 0.5；
    # 零宽 solid 仍成盘两元素，fill none 零
    # 宽只剩胶囊一元素（VP 对照）。
    assert abs(min_gap(elements(width=4.0),
                       (19.5, 0.0)) - 0.5) < 1e-9
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 偏心盘 center(20,0) r10：顶舌/右舌对
    # 盘缘精确 0.5，胶囊尖没入盘内。
    els = elements(r=10.0, center=(20.0, 0.0))
    assert abs(min_gap(els, (20.0, 12.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (32.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (15.0, 0.0)) < 0
    # 旋转 90°：胶囊长轴转竖顶尖 y=15 与盘
    # 缘同高，顶舌/侧舌 gap 精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_circle fill
    # solid 零 unknown，锚点+盘两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle (center 0 0) '
        '(end 1 0) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_vw_annulus_custom_anchor_oval_gr_rect_fill_solid_gap():
    # Round VW：check3 anchor oval 与 gr_rect
    # fill solid 舌形 gap。合成复核几何 sound
    # pin 锁定：实心矩形边/角舌尖 gap 精确
    # 0.5、矩形内舌负 gap、宽描边圆角外扩
    # 后边/对角 0.5、零宽 solid 仍成矩形
    # （与 fill none 零宽只剩胶囊对照）、偏
    # 心矩形舌尖 0.5、小矩形胶囊尖外露舌尖
    # 0.5、旋转 90° 胶囊随转矩形不变。
    # 文件解析 anchor oval + gr_rect fill
    # solid 零 unknown、锚点+矩形两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(30.0, 10.0),
                 rect=(-15.0, -15.0, 15.0, 15.0),
                 width=0.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(rect[0] / mil, rect[1] / mil),
             kicad.Point(rect[2] / mil, rect[3] / mil)),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 边舌尖/顶舌尖/角对角舌尖精确 0.5，
    # 矩形内舌负 gap。
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    corner = 15.0 + 2.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (corner, corner))
               - 0.5) < 1e-9
    assert min_gap(els, (0.0, 10.5)) < 0
    # 宽描边 4 圆角外扩 2：边舌尖/对角舌尖
    # gap 仍 0.5（对角采样口径）；零宽 solid
    # 仍成矩形两元素，fill none 零宽只剩胶
    # 囊一元素（UX 对照）。
    assert abs(min_gap(elements(width=4.0),
                       (19.5, 0.0)) - 0.5) < 1e-9
    corner = 15.0 + 4.5 / math.sqrt(2.0)
    gap = min_gap(elements(width=4.0),
                  (corner, corner))
    assert 0.48 <= gap <= 0.52, gap
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 偏心矩形 (10,-10)-(30,10)：右舌/顶舌
    # 对矩形边精确 0.5，胶囊尖没入矩形内。
    els = elements(rect=(10.0, -10.0, 30.0, 10.0))
    assert abs(min_gap(els, (32.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 12.5)) - 0.5) < 1e-9
    assert min_gap(els, (15.0, 0.0)) < 0
    # 小矩形胶囊尖外露：轴向舌尖对胶囊尖
    # 0.5，顶舌对矩形边 0.5，矩形内舌负。
    els = elements(rect=(-10.0, -10.0, 10.0, 10.0))
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 12.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 7.5)) < 0
    # 旋转 90°：胶囊长轴转竖，顶舌/侧舌对
    # 矩形边精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + gr_rect fill
    # solid 零 unknown，锚点+矩形两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect (start -1 -1) '
        '(end 1 1) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_vx_roundrect_pad_corner_tongue_gap():
    # Round VX：check3 roundrect 焊盘圆角舌
    # 形 gap。合成复核几何 sound pin 锁定：
    # 边/顶舌尖精确 0.5、圆角对角舌尖采样
    # 口径 0.5~0.52、矩形角外舌正 gap（圆
    # 角切除无幻影铜、rect 口径同位为负）、
    # ratio 0 退化矩形对角 0.5、ratio 0.5
    # 半圆端、未声明默认 0.25、旋转 90° 随
    # 转、文件解析零 unknown 一元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(ratio=0.25, size=(40.0, 20.0),
                 angle=0.0):
        pad = kicad.Pad(
            "1", "roundrect", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            roundrect_ratio=ratio, pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 1
    # 半宽 20/半高 10、圆角半径 5、角心
    # (15, 5)：边/顶舌尖精确 0.5。
    assert abs(min_gap(els, (22.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 12.5)) - 0.5) < 1e-9
    # 对角舌尖距角心 7.5（半径 5 + 舌半径
    # 2 + gap 0.5）：采样弦口径 gap 略大。
    d = 7.5 / math.sqrt(2.0)
    gap = min_gap(els, (15.0 + d, 5.0 + d))
    assert 0.5 <= gap <= 0.52, gap
    # 矩形角 (20, 10) 外舌心 (20.5, 10.5)：
    # 圆角切除使 gap 为正（rect 同位为负），
    # 角内舌负 gap。
    assert min_gap(els, (20.5, 10.5)) > 0.5
    assert min_gap(els, (19.0, 9.0)) < 0
    # ratio 0 退化矩形：对角舌尖精确 0.5，
    # 角外同位负 gap 与圆角对照。
    els0 = elements(ratio=0.0)
    c = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(els0, (20.0 + c, 10.0 + c))
               - 0.5) < 1e-9
    assert min_gap(els0, (20.5, 10.5)) < 0
    # ratio 0.5 半圆端半径 10 角心 (10, 0)：
    # 边舌尖 0.5、对角采样口径。
    els5 = elements(ratio=0.5)
    assert abs(min_gap(els5, (22.5, 0.0)) - 0.5) < 1e-9
    d = 12.5 / math.sqrt(2.0)
    gap = min_gap(els5, (10.0 + d, d))
    assert 0.5 <= gap <= 0.52, gap
    # 未声明默认 0.25 与显式同几何；旋转
    # 90° 长轴转竖边舌尖随转。
    assert abs(min_gap(elements(ratio=None),
                       (22.5, 0.0)) - 0.5) < 1e-9
    elsr = elements(angle=90.0)
    assert abs(min_gap(elsr, (0.0, 22.5)) - 0.5) < 1e-9
    assert abs(min_gap(elsr, (12.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：roundrect + rratio 零
    # unknown、一元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'roundrect (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        "(roundrect_rratio 0.25))))")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].roundrect_ratio == 0.25
    assert board.pad_roundrect_ratio_unknown_count == 0
    assert "pad_roundrect_ratio_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 1


def test_vy_trapezoid_pad_rect_delta_tongue_gap():
    # Round VY：check3 trapezoid 焊盘 rect_delta
    # 舌形 gap。合成复核几何 sound pin 锁定：
    # dx 外扩底边/内收顶边舌尖精确 0.5、斜边
    # 外矩形角无幻影铜、双轴 delta/负 delta
    # 外扩侧舌尖 0.5、delta=宽退化三角顶舌
    # 尖 0.5、旋转随转、文件解析零 unknown
    # 一元素。畸形/超范围计数见 test_kicad
    # test_vy_trapezoid_rect_delta_unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(delta=(20.0, 0.0), size=(40.0, 20.0),
                 angle=0.0):
        pad = kicad.Pad(
            "1", "trapezoid", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            rect_delta=(delta[0] / mil, delta[1] / mil),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    # 40x20、dx=20：底半宽 30、顶半宽 10、
    # 半高 10，四边形精确无采样。
    els = elements()
    assert len(els) == 1 and len(els[0].points) == 4
    assert abs(min_gap(els, (0.0, -12.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (32.5, -10.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 12.5)) - 0.5) < 1e-9
    # 顶角舌心沿外角平分线（22.5 度方向）。
    import math
    bx, by = math.sin(math.radians(22.5)), \
        math.cos(math.radians(22.5))
    assert abs(min_gap(
        els, (10.0 + 2.5 * bx, 10.0 + 2.5 * by))
        - 0.5) < 1e-9
    # 矩形角 (20, 10) 外舌：斜边 x+y=20 切除，
    # gap 大正无幻影铜（rect 同位为负）；斜边
    # 内舌负 gap。
    assert min_gap(els, (20.5, 10.5)) > 0.5
    assert min_gap(els, (15.0, 0.0)) < 0
    # 双轴 delta (20, 10)：四角 (-30,-15)
    # (30,-5) (10,5) (-10,15)，外扩角舌尖
    # 精确 0.5。
    els2 = elements(delta=(20.0, 10.0))
    assert abs(min_gap(els2, (-32.5, -15.0)) - 0.5) < 1e-9
    # 顶边中点外法向舌尖精确 0.5。
    assert abs(min_gap(
        els2, (2.5 / math.sqrt(5.0),
               10.0 + 5.0 / math.sqrt(5.0)))
        - 0.5) < 1e-9
    # 负 delta 外扩侧翻转：顶半宽 30、底半宽
    # 10，舌尖随侧。
    elsn = elements(delta=(-20.0, 0.0))
    assert abs(min_gap(elsn, (32.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(
        elsn, (10.0 + 2.5 * bx, -10.0 - 2.5 * by))
        - 0.5) < 1e-9
    # delta=宽退化三角顶 (0, 10)：顶舌尖 0.5。
    elst = elements(delta=(40.0, 0.0))
    assert abs(min_gap(elst, (0.0, 12.5)) - 0.5) < 1e-9
    # 旋转 90 度：外扩底边转竖，包络长轴随转
    # （一轴达 30、另一轴不超 10）。
    elsr = elements(angle=90.0)
    xs = [x for x, _y in elsr[0].points]
    ys = [y for _x, y in elsr[0].points]
    assert abs(max(max(xs), max(ys)) - 30.0) < 1e-6
    assert abs(min(min(xs), min(ys)) + 30.0) < 1e-6
    # 文件解析：trapezoid + rect_delta 零
    # unknown、一元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'trapezoid (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        "(rect_delta 0.5 0))))")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].rect_delta == (0.5, 0.0)
    assert board.pad_rect_delta_unknown_count == 0
    assert "pad_rect_delta_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 1


def test_vz_annulus_custom_anchor_rect_gr_poly_fill_solid_gap():
    # Round VZ：check3 anchor rect 与 gr_poly
    # fill solid 舌形 gap。合成复核几何 sound
    # pin 锁定（VH 凹 L 形之外补凸矩形舌）：
    # 锚点边/多边形边/角对角舌尖 gap 精确
    # 0.5、宽描边外扩、零宽 solid 仍成面、
    # 旋转随转、文件解析零 unknown 两元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(pts, width=0.0, angle=0.0,
                 size=(20.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    # 锚点 20x10（半宽 10/5），实心矩形舌
    # x 14..30、y -4..4 与锚点间隙带 10..14。
    rect = ((14.0, -4.0), (30.0, -4.0),
            (30.0, 4.0), (14.0, 4.0))
    els = elements(rect)
    assert len(els) == 2
    # 间隙带舌尖与锚点边、舌边双相切 gap
    # 0（舌心 x=12、半径 2）；舌外侧/上方 0.5；
    # 舌内负 gap（实心不挖腔）。
    assert abs(min_gap(els, (12.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (32.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (22.0, 6.5)) - 0.5) < 1e-9
    assert min_gap(els, (22.0, 0.0)) < 0
    # 角对角舌尖：舌角 (30,4) 外 45 度方向
    # 距角 2.5、半径 2，gap 精确 0.5。
    import math
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 + diag, 4.0 + diag)) - 0.5) < 1e-9
    # 宽描边 4 外扩 2：舌外侧 gap 仍 0.5
    # （舌心外移），间隙带被描边吞没负 gap。
    els = elements(rect, width=4.0)
    assert abs(min_gap(els, (34.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (12.0, 0.0)) < 0
    # 旋转 90°：舌转上方 y 14..30，间隙带与
    # 舌外侧 gap 口径随转。
    els = elements(rect, angle=90.0)
    assert abs(min_gap(els, (0.0, 32.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 22.0)) < 0
    # 文件解析：anchor rect + gr_poly fill
    # solid 零 unknown，锚点+多边形两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_poly (pts (xy 1.4 -0.4) '
        '(xy 3 -0.4) (xy 3 0.4) (xy 1.4 0.4)) '
        '(stroke (width 0)) (fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wa_annulus_custom_anchor_rect_gr_circle_fill_solid_gap():
    # Round WA：check3 anchor rect 与 gr_circle
    # fill solid 舌形 gap。合成复核几何 sound
    # pin 锁定：锚点 20x10 与实心盘 r10 间隙
    # 带双相切 gap 0、盘外侧/上方/对角舌尖
    # 精确 0.5、盘内负 gap、宽描边外扩、零
    # 宽 solid 仍成盘、旋转随转、文件解析零
    # unknown 两元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(r=10.0, width=0.0, fill=True,
                 angle=0.0, center=(24.0, 0.0),
                 size=(20.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                center[0] / mil, center[1] / mil),
            radius_mm=r / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 间隙带 x10..14 舌心 12 半径 2 与锚点
    # 边、盘缘双相切 gap 0；盘右/上方舌尖
    # 精确 0.5；盘内负 gap（实心不挖腔）。
    assert abs(min_gap(els, (12.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (36.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (24.0, 12.5)) - 0.5) < 1e-9
    assert min_gap(els, (24.0, 0.0)) < 0
    # 对角舌尖：盘心外 45 度距盘心 r+2.5、
    # 半径 2，gap 精确 0.5（圆精确非采样）。
    import math
    diag = 12.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (24.0 + diag, diag)) - 0.5) < 1e-9
    # 宽描边 4 外扩 r12：盘右舌尖仍 0.5，
    # 间隙带被描边吞没负 gap；零宽 solid 仍
    # 成盘两元素，fill none 零宽只剩锚点。
    els = elements(width=4.0)
    assert abs(min_gap(els, (38.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (12.0, 0.0)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90°：盘心转上方 (0,24)，顶舌对盘
    # 缘精确 0.5、盘内负 gap 随转。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 36.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 24.0)) < 0
    # 文件解析：anchor rect + gr_circle fill
    # solid 零 unknown，锚点+盘两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_circle (center 2.2 0) '
        '(end 3.2 0) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wb_annulus_custom_anchor_rect_gr_rect_fill_solid_gap():
    # Round WB：check3 anchor rect 与 gr_rect
    # fill solid 舌形 gap（VF 只 pin 同心
    # solid、fill none 描边）。合成复核几何
    # sound pin 锁定：偏移实心矩形间隙带双相
    # 切 gap 0、右/上/角对角舌尖精确 0.5、
    # 矩内负 gap、宽描边外扩、零宽 solid 仍
    # 成矩、反序角点同矩、旋转随转、文件解
    # 析零 unknown 两元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=0.0, fill=True, angle=0.0,
                 rect=(14.0, -10.0, 34.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(rect[0] / mil, rect[1] / mil),
             kicad.Point(rect[2] / mil, rect[3] / mil)),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 间隙带 x10..14 舌心 12 半径 2 与锚点
    # 边、矩形左缘双相切 gap 0；矩右/上方舌
    # 尖精确 0.5；矩内负 gap（实心不挖腔）。
    assert abs(min_gap(els, (12.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (36.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (24.0, 12.5)) - 0.5) < 1e-9
    assert min_gap(els, (24.0, 0.0)) < 0
    # 角对角舌尖：角 (34,10) 外 45 度距角
    # 2.5、半径 2，gap 精确 0.5。
    import math
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (34.0 + diag, 10.0 + diag)) - 0.5) < 1e-9
    # 宽描边 4 外扩矩形：右/上舌尖仍 0.5，
    # 间隙带被描边吞没负 gap；零宽 solid 仍
    # 成矩两元素，fill none 零宽只剩锚点。
    els = elements(width=4.0)
    assert abs(min_gap(els, (38.5, 0.0)) - 0.5) < 1e-6
    assert abs(min_gap(els, (24.0, 14.5)) - 0.5) < 1e-6
    assert min_gap(els, (12.0, 0.0)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 反序角点同矩；旋转 90° 矩转上方，顶舌
    # 对矩缘精确 0.5、矩内负 gap、间隙带双
    # 相切随转。
    els = elements(rect=(34.0, 10.0, 14.0, -10.0))
    assert abs(min_gap(els, (36.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (12.0, 0.0)) - 0.0) < 1e-9
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 36.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 24.0)) < 0
    assert abs(min_gap(els, (0.0, 12.0)) - 0.0) < 1e-9
    # 文件解析：anchor rect + gr_rect fill
    # solid 零 unknown，锚点+矩两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_rect (start 1.4 -1) '
        '(end 3.4 1) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wc_annulus_custom_anchor_circle_gr_rect_fill_solid_gap():
    # Round WC：check3 anchor circle 与 gr_rect
    # fill solid 舌形 gap（VE 只 pin fill none
    # 描边）。合成复核几何 sound pin 锁定：锚
    # 点圆短边半径 5、偏移实心矩形间隙带双相
    # 切 gap 0、右/上/角对角舌尖精确 0.5、
    # 矩内负 gap、宽描边外扩、零宽 solid 仍
    # 成矩、反序角点同矩、旋转随转、文件解
    # 析零 unknown 两元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=0.0, fill=True, angle=0.0,
                 rect=(9.0, -10.0, 29.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(rect[0] / mil, rect[1] / mil),
             kicad.Point(rect[2] / mil, rect[3] / mil)),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 间隙带 x5..9 舌心 7 半径 2 与锚点圆、
    # 矩形左缘双相切 gap 0；矩右/上方舌尖精
    # 确 0.5；矩内负 gap（实心不挖腔）；锚点
    # 圆 45 度舌尖精确 0.5。
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (31.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (19.0, 12.5)) - 0.5) < 1e-9
    assert min_gap(els, (19.0, 0.0)) < 0
    import math
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (diag, diag)) - 0.5) < 1e-9
    # 角对角舌尖：角 (29,10) 外 45 度距角
    # 2.5、半径 2，gap 精确 0.5。
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (29.0 + diag, 10.0 + diag)) - 0.5) < 1e-9
    # 宽描边 4 外扩矩形：右/上舌尖仍 0.5，
    # 间隙带被描边吞没负 gap；零宽 solid 仍
    # 成矩两元素，fill none 零宽只剩锚点。
    els = elements(width=4.0)
    assert abs(min_gap(els, (33.5, 0.0)) - 0.5) < 1e-6
    assert abs(min_gap(els, (19.0, 14.5)) - 0.5) < 1e-6
    assert min_gap(els, (7.0, 0.0)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 反序角点同矩；旋转 90° 矩转上方，顶舌
    # 对矩缘精确 0.5、矩内负 gap、间隙带双
    # 相切随转（锚点圆旋转不变）。
    els = elements(rect=(29.0, 10.0, 9.0, -10.0))
    assert abs(min_gap(els, (31.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 31.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 19.0)) < 0
    assert abs(min_gap(els, (0.0, 7.0)) - 0.0) < 1e-9
    # 文件解析：anchor circle + gr_rect fill
    # solid 零 unknown，锚点+矩两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_rect (start 0.9 -1) '
        '(end 2.9 1) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wd_annulus_custom_anchor_oval_gr_rect_fill_solid_gap():
    # Round WD：check3 anchor oval 与 gr_rect
    # fill solid 舌形 gap（VW pin 横长胶囊居
    # 中矩形；本轮扩竖长胶囊+偏移实心矩间
    # 隙带）。合成复核几何 sound pin 锁定：
    # 竖长 oval 10x30 胶囊长轴竖直，偏移矩
    # (9,-10)-(29,10) 间隙带 x5..9 双相切
    # gap 0、矩右/上/角对角舌尖精确 0.5、
    # 胶囊顶尖舌尖 0.5、矩内负 gap、宽描边
    # 外扩吞没间隙带、零宽 solid 成矩、反序
    # 角点同矩、旋转 90° 胶囊转横矩转上方、
    # 文件解析零 unknown 两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=0.0, fill=True, angle=0.0,
                 rect=(9.0, -10.0, 29.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(rect[0] / mil, rect[1] / mil),
             kicad.Point(rect[2] / mil, rect[3] / mil)),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 30.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 间隙带舌心 (7,0) 半径 2 与胶囊侧缘
    # x=5、矩左缘 x=9 双相切；矩右/上舌尖
    # 精确 0.5；胶囊顶尖 (0,15) 上舌尖 0.5；
    # 矩内负 gap。
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (31.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (19.0, 12.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert min_gap(els, (19.0, 0.0)) < 0
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (29.0 + diag, 10.0 + diag)) - 0.5) < 1e-9
    # 宽描边 4 外扩：右/上舌尖仍 0.5，间隙
    # 带被描边吞没负 gap；零宽 solid 成矩两
    # 元素，fill none 零宽只剩胶囊。
    els = elements(width=4.0)
    assert abs(min_gap(els, (33.5, 0.0)) - 0.5) < 1e-6
    assert abs(min_gap(els, (19.0, 14.5)) - 0.5) < 1e-6
    assert min_gap(els, (7.0, 0.0)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 反序角点同矩；旋转 90° 胶囊转横、矩转
    # 上方，顶舌对矩缘 0.5、间隙带双相切随
    # 转、矩内负 gap。
    els = elements(rect=(29.0, 10.0, 9.0, -10.0))
    assert abs(min_gap(els, (31.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 31.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.0)) - 0.0) < 1e-9
    assert min_gap(els, (0.0, 19.0)) < 0
    # 文件解析：竖长 anchor oval + gr_rect
    # fill solid 零 unknown，锚点+矩两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 1 3) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect (start 0.9 -1) '
        '(end 2.9 1) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_layer_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_we_annulus_custom_anchor_circle_gr_circle_fill_solid_gap():
    # Round WE：check3 anchor circle 与
    # gr_circle fill solid 舌形 gap（VD 只
    # pin fill none 描边、WA 锚点 rect）。合
    # 成复核几何 sound pin 锁定：锚点圆短边
    # 半径 5、实心盘心 (19,0) r10 间隙带
    # x5..9 双相切 gap 0、盘右/上/对角舌尖
    # 精确 0.5、锚点圆顶/对角舌尖 0.5、盘
    # 内负 gap、宽描边外扩、零宽 solid 仍
    # 成盘、旋转随转、文件解析零 unknown
    # 两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=0.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(19.0 / mil, 0.0),
            radius_mm=10.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 间隙带舌心 (7,0) 半径 2 与锚点圆 x=5、
    # 盘缘 x=9 双相切；盘右/上舌尖精确
    # 0.5；锚点圆顶舌尖 0.5；盘内负 gap。
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (31.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (19.0, 12.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert min_gap(els, (19.0, 0.0)) < 0
    # 盘对角/锚点圆对角舌尖精确 0.5（圆精
    # 确非采样）。
    diag = 12.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (19.0 + diag, diag)) - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (diag, diag)) - 0.5) < 1e-6
    # 宽描边 4 外扩 r12：盘右/上舌尖仍
    # 0.5，间隙带被描边吞没负 gap；零宽
    # solid 成盘两元素，fill none 零宽只剩
    # 锚点。
    els = elements(width=4.0)
    assert abs(min_gap(els, (33.5, 0.0)) - 0.5) < 1e-6
    assert abs(min_gap(els, (19.0, 14.5)) - 0.5) < 1e-6
    assert min_gap(els, (7.0, 0.0)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90° 盘转上方，顶舌精确 0.5、间隙
    # 带双相切随转、盘内负 gap（锚点圆旋转
    # 不变）。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 31.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.0)) - 0.0) < 1e-9
    assert min_gap(els, (0.0, 19.0)) < 0
    # 文件解析：anchor circle + gr_circle
    # fill solid 零 unknown，锚点+盘两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_circle '
        '(center 1.9 0) (end 2.9 0) '
        '(stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_at_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wf_annulus_custom_anchor_circle_gr_poly_fill_solid_gap():
    # Round WF：check3 anchor circle 与
    # gr_poly fill solid 舌形 gap（VI 只 pin
    # 凹 L 缺口、VZ 锚点 rect）。合成复核几
    # 何 sound pin 锁定：锚点圆短边半径 5、
    # 实心凸矩形舌 x9..25 间隙带 x5..9 双
    # 相切 gap 0、舌右/上/角对角舌尖精确
    # 0.5、锚点圆顶/对角舌尖 0.5、舌内负
    # gap、宽描边外扩、零宽 solid 仍成面、
    # 反序点同面、旋转随转、文件解析零
    # unknown 两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM
    rect = ((9.0, -4.0), (25.0, -4.0),
            (25.0, 4.0), (9.0, 4.0))

    def elements(pts=rect, width=0.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 间隙带舌心 (7,0) 半径 2 与锚点圆 x=5、
    # 舌边 x=9 双相切；舌右/上舌尖精确
    # 0.5；锚点圆顶舌尖 0.5；舌内负 gap。
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (27.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.0, 6.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert min_gap(els, (17.0, 0.0)) < 0
    # 舌角/锚点圆对角舌尖精确 0.5。
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 4.0 + diag)) - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (diag, diag)) - 0.5) < 1e-6
    # 反序点同面；宽描边 4 外扩 2 舌右舌尖
    # 仍 0.5、间隙带被吞没负 gap；零宽
    # solid 成面两元素，fill none 零宽只剩
    # 锚点。
    els = elements(pts=tuple(reversed(rect)))
    assert abs(min_gap(els, (7.0, 0.0)) - 0.0) < 1e-9
    els = elements(width=4.0)
    assert abs(min_gap(els, (29.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (7.0, 0.0)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90° 舌转上方，顶舌精确 0.5、间隙
    # 带双相切随转、舌内负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 27.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.0)) - 0.0) < 1e-9
    assert min_gap(els, (0.0, 17.0)) < 0
    # 文件解析：anchor circle + gr_poly fill
    # solid 零 unknown，锚点+多边形两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_poly (pts (xy 0.9 -0.4) '
        '(xy 2.5 -0.4) (xy 2.5 0.4) '
        '(xy 0.9 0.4)) '
        '(stroke (width 0)) (fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.pad_at_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "pad_at_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wg_annulus_custom_anchor_circle_gr_poly_fill_none_gap():
    # Round WG：check3 anchor circle 与
    # gr_poly fill none 舌形 gap（WF 只 pin
    # fill solid、VR 锚点 oval）。合成复核几
    # 何 sound pin 锁定：锚点圆短边半径 5、
    # 矩形舌 x9..25、y-4..4 描边宽 4 环带
    # 外扩 2（外 x7..27/y-6..6、腔
    # x11..23/y-2..2），腔心舌尖与腔内壁双
    # 相切 gap 0（fill none 不填腔）、舌右/
    # 上/锚点圆顶舌尖精确 0.5、环带内负
    # gap、角部胶囊舌尖、零宽 fill none 只
    # 剩锚点、反序点同环、旋转随转、文件解
    # 析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM
    rect = ((9.0, -4.0), (25.0, -4.0),
            (25.0, 4.0), (9.0, 4.0))

    def elements(pts=rect, width=4.0, fill=False,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_poly",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚点圆 + 四边胶囊（Polygon+Circle 交替
    # 共九元素）；腔心 (17,0) 半径 2 与腔内
    # 壁 y=±2 双相切，fill none 腔内无幻影
    # 铜；舌右/上外壁舌尖精确 0.5；锚点圆
    # 顶舌尖 0.5；环带内负 gap。
    assert len(els) == 9
    assert abs(min_gap(els, (17.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (29.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.0, 8.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert min_gap(els, (17.0, 6.5)) < 0
    assert min_gap(els, (7.0, 0.0)) < 0
    # 舌角胶囊对角：角点 (25,4) 胶囊半宽 2，
    # 舌心距角 2.5、半径 2 时重叠 gap -1.5
    # （胶囊圆角不外扩成方角幻影铜）。
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 4.0 + diag)) + 1.5) < 1e-9
    # 反序点同环；零宽 fill none 只剩锚点，
    # 零宽 solid 成面两元素对照。
    els = elements(pts=tuple(reversed(rect)))
    assert abs(min_gap(els, (17.0, 0.0)) - 0.0) < 1e-9
    assert len(elements(width=0.0)) == 1
    assert len(elements(width=0.0, fill=True)) == 2
    # 旋转 90° 环转上方，腔心双相切随转、
    # 顶舌精确 0.5、环带内负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 17.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (0.0, 29.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-8.5, 17.0)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 7.0)) < 0
    # 文件解析：anchor circle + gr_poly fill
    # none 零 unknown，锚点+环带九元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_poly (pts (xy 0.9 -0.4) '
        '(xy 2.5 -0.4) (xy 2.5 0.4) '
        '(xy 0.9 0.4)) '
        '(stroke (width 0.16)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.pad_size_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "pad_size_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_wh_annulus_custom_anchor_circle_gr_rect_fill_none_gap():
    # Round WH：check3 anchor circle 与
    # gr_rect fill none 舌形 gap（WG 只 pin
    # gr_poly fill none、WC gr_rect fill
    # solid）。合成复核几何 sound pin 锁定：
    # 锚点圆短边半径 5、矩形舌 x9..25、
    # y-4..4 描边宽 4 环带外扩 2（外
    # x7..27/y-6..6、腔 x11..23/y-2..2），
    # 腔心双相切 gap 0（fill none 不填腔）、
    # 舌右/上/锚点圆顶舌尖精确 0.5、环带内
    # 负 gap、角部胶囊舌尖、零宽 fill none
    # 只剩锚点、反序角点同环、旋转随转、文
    # 件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM
    corners = ((9.0, -4.0), (25.0, 4.0))

    def elements(pts=corners, width=4.0,
                 fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚点圆 + 四边胶囊共九元素；腔心
    # (17,0) 半径 2 与腔内壁 y=±2 双相切，
    # fill none 腔内无幻影铜；舌右/上外壁
    # 舌尖精确 0.5；锚点圆顶舌尖 0.5；环带
    # 内负 gap。
    assert len(els) == 9
    assert abs(min_gap(els, (17.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (29.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.0, 8.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert min_gap(els, (17.0, 6.5)) < 0
    assert min_gap(els, (7.0, 0.0)) < 0
    # 舌角胶囊对角：角点 (25,4) 胶囊半宽 2，
    # 舌心距角 2.5、半径 2 时重叠 gap -1.5
    # （胶囊圆角不外扩成方角幻影铜）。
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 4.0 + diag)) + 1.5) < 1e-9
    # 反序角点同环；零宽 fill none 只剩锚
    # 点，零宽 solid 成面两元素对照。
    els = elements(pts=tuple(reversed(corners)))
    assert len(els) == 9
    assert abs(min_gap(els, (17.0, 0.0)) - 0.0) < 1e-9
    assert len(elements(width=0.0)) == 1
    assert len(elements(width=0.0, fill=True)) == 2
    # 旋转 90° 环转上方，腔心双相切随转、
    # 顶舌精确 0.5、环带内负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 17.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (0.0, 29.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-8.5, 17.0)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 7.0)) < 0
    # 文件解析：anchor circle + gr_rect fill
    # none 零 unknown，锚点+环带九元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_rect (start 0.9 -0.4) '
        '(end 2.5 0.4) '
        '(stroke (width 0.16)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.pad_net_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "pad_net_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_wi_annulus_custom_anchor_oval_gr_rect_fill_none_gap():
    # Round WI：check3 anchor oval 与偏移
    # gr_rect fill none 舌形 gap（VQ 只 pin
    # 居中矩形、WH anchor circle 偏移舌）。
    # 合成复核几何 sound pin 锁定：锚点胶囊
    # 20x10（段 x-5..5 半径 5）、矩形舌
    # x9..25、y-4..4 描边宽 4 环带外扩 2
    # （外 x7..27/y-6..6、腔 x11..23/
    # y-2..2），腔心双相切 gap 0（fill none
    # 不填腔）、舌右/上外壁与胶囊顶边/左端
    # 帽舌尖精确 0.5、胶囊对角采样口径、环
    # 带内负 gap、角部胶囊舌尖、零宽 fill
    # none 只剩锚点、反序角点同环、旋转随
    # 转、文件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM
    corners = ((9.0, -4.0), (25.0, 4.0))

    def elements(pts=corners, width=4.0,
                 fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (20.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚点胶囊 + 四边四角共九元素；腔心
    # (17,0) 半径 2 与腔内壁 y=±2 双相切，
    # fill none 腔内无幻影铜；舌右/上外壁
    # 舌尖精确 0.5；胶囊顶边/左端帽舌尖
    # 0.5；环带内负 gap。
    assert len(els) == 9
    assert abs(min_gap(els, (17.0, 0.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (29.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.0, 8.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (17.0, 6.5)) < 0
    assert min_gap(els, (7.0, 0.0)) < 0
    # 胶囊左端帽对角：舌心距端帽心 7.5、
    # 半径 2 时 gap 0.5 采样口径（胶囊多边
    # 形采样不外扩成方角幻影铜）；舌角胶囊
    # 对角重叠 gap -1.5 同 WH。
    diag = 7.5 / math.sqrt(2.0)
    gap = min_gap(els, (-5.0 - diag, diag))
    assert 0.5 <= gap <= 0.52, gap
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 4.0 + diag)) + 1.5) < 1e-9
    # 反序角点同环；零宽 fill none 只剩锚
    # 点，零宽 solid 成面两元素对照。
    els = elements(pts=tuple(reversed(corners)))
    assert len(els) == 9
    assert abs(min_gap(els, (17.0, 0.0)) - 0.0) < 1e-9
    assert len(elements(width=0.0)) == 1
    assert len(elements(width=0.0, fill=True)) == 2
    # 旋转 90° 胶囊长轴转竖、环转上方，腔
    # 心双相切随转、顶舌/侧边/下端帽舌尖
    # 精确 0.5、环带内负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 17.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (0.0, 29.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-8.5, 17.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -12.5)) - 0.5) < 1e-9
    assert min_gap(els, (0.0, 7.0)) < 0
    # 文件解析：anchor oval + gr_rect fill
    # none 零 unknown，锚点+环带九元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 2 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect (start 0.9 -0.4) '
        '(end 2.5 0.4) '
        '(stroke (width 0.16)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.pad_net_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "pad_net_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_wj_annulus_custom_anchor_oval_gr_circle_offset_solid_gap():
    # Round WJ：check3 anchor oval 与 gr_circle
    # fill solid 偏移舌形 gap。合成复核几何
    # sound pin 锁定（VV 只 pin 横长胶囊+同心/
    # 轴向偏心盘）：竖长胶囊 10x30（段 y-10..
    # 10 半径 5）+ 斜偏移实心盘 center(20,10)
    # r10，盘右/盘顶/对角舌尖与胶囊顶/底端
    # 帽/侧边舌尖精确 0.5，盘心/胶囊盘间舌
    # 负 gap；宽描边外扩、零宽 solid 成盘
    # （fill none 零宽只剩胶囊对照）、旋转
    # 90° 胶囊转横盘随转。文件解析 anchor
    # oval + 偏移 gr_circle fill solid 零
    # unknown、锚点+盘两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(10.0, 30.0), r=10.0,
                 width=0.0, fill=True, angle=0.0,
                 center=(20.0, 10.0)):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                center[0] / mil, center[1] / mil),
            radius_mm=r / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    # 盘右/盘顶/对角舌尖对盘缘精确 0.5，胶
    # 囊顶/底端帽/侧边舌尖对胶囊精确 0.5；
    # 盘心与胶囊盘间舌负 gap（无幻影间隙）。
    assert abs(min_gap(els, (32.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 22.5)) - 0.5) < 1e-9
    diag = 12.5 / math.sqrt(2.0)
    gap = min_gap(els, (20.0 + diag, 10.0 + diag))
    assert 0.48 <= gap <= 0.52, gap
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (20.0, 10.0)) < 0
    assert min_gap(els, (15.0, 0.0)) < 0
    # 宽描边 4 外扩 r12：盘右舌尖 gap 仍
    # 0.5；零宽 solid 仍成盘两元素，fill
    # none 零宽只剩胶囊一元素。
    assert abs(min_gap(elements(width=4.0),
                       (34.5, 10.0)) - 0.5) < 1e-9
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90°：胶囊长轴转横、盘随转，顶舌
    # 对胶囊侧边/侧舌对胶囊端帽精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + 偏移 gr_circle
    # fill solid 零 unknown，锚点+盘两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 1 3) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle (center 2 1) '
        '(end 3 1) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wk_annulus_custom_anchor_oval_gr_arc_offset_solid_gap():
    # Round WK：check3 anchor oval 与 gr_arc
    # fill solid 偏移舌形 gap。合成复核几何
    # sound pin 锁定（VO 只 pin 同心扇区）：
    # 竖长胶囊 10x30（段 y-10..10 半径 5）+
    # 斜偏移四分之一扇区 center(20,10) r10，
    # 扇区右/顶/对角舌尖与胶囊顶/底端帽/
    # 侧边舌尖精确 0.5，扇区内/圆心舌负
    # gap，缺失象限舌对平边 gap 精确 3 无
    # 幻影铜；宽描边外扩、零宽 solid 成扇
    # 区（fill none 零宽只剩胶囊对照）、旋
    # 转 90° 胶囊转横扇区随转。文件解析
    # anchor oval + 偏移 gr_arc fill solid
    # 零 unknown、锚点+扇区两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(size=(10.0, 30.0), width=0.0,
                 fill=True, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((30.0, 10.0),
                         (20.0 + diag, 10.0 + diag),
                         (20.0, 20.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (size[0] / mil, size[1] / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    assert abs(min_gap(els, (32.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 22.5)) - 0.5) < 1e-9
    diag = 12.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (20.0 + diag, 10.0 + diag)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 扇区内/圆心舌负 gap；缺失 SE 象限舌
    # 只对扇区平边 y=10 gap 精确 3。
    assert min_gap(els, (25.0, 15.0)) < 0
    assert min_gap(els, (20.0, 10.0)) < 0
    assert abs(min_gap(els, (25.0, 5.0)) - 3.0) < 1e-9
    # 宽描边 4 外扩 r12：右/顶舌尖 gap 仍
    # 0.5；零宽 solid 仍成扇区两元素，
    # fill none 零宽只剩胶囊一元素。
    assert abs(min_gap(elements(width=4.0),
                       (34.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (20.0, 24.5)) - 0.5) < 1e-9
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90°：胶囊长轴转横、扇区圆心转
    # (-10,20)，顶舌对胶囊侧边、侧舌对胶
    # 囊端帽、扇区顶/左舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-10.0, 32.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-22.5, 20.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval + 偏移 gr_arc
    # fill solid 零 unknown，锚点+扇区两元
    # 素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 1 3) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start 3 1) '
        '(mid 2.7071 1.7071) (end 2 2) '
        '(stroke (width 0)) (fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wl_annulus_custom_anchor_oval_gr_poly_offset_solid_gap():
    # Round WL：check3 anchor oval 与 gr_poly
    # fill solid 偏移舌形 gap。合成复核几何
    # sound pin 锁定（VU 只 pin 同心/居中
    # 矩）：竖长胶囊 10x30（段 y-10..10 半
    # 径 5）+ 斜偏移实心矩 x10..20/y5..15，
    # 矩右/顶/角对角与胶囊顶/侧舌尖及两铜
    # 间隙带舌精确 0.5，矩内/胶囊内舌负
    # gap；宽描边外扩、零宽 solid 成面
    # （fill none 零宽只剩胶囊对照）、旋转
    # 90° 胶囊转横矩随转。文件解析 anchor
    # oval + 偏移 gr_poly fill solid 零
    # unknown、锚点+多边形两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=0.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((10.0, 5.0), (20.0, 5.0),
                         (20.0, 15.0), (10.0, 15.0)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 30.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 2
    assert abs(min_gap(els, (22.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 17.5)) - 0.5) < 1e-9
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (20.0 + diag, 15.0 + diag)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0)) - 0.5) < 1e-9
    # 间隙带舌：胶囊右缘 x=5 与矩左缘 x=10
    # 双侧 gap 精确 0.5。
    assert abs(min_gap(els, (7.5, 7.5)) - 0.5) < 1e-9
    assert min_gap(els, (15.0, 10.0)) < 0
    assert min_gap(els, (0.0, 0.0)) < 0
    # 宽描边 4 外扩 2：矩右舌尖 gap 仍
    # 0.5，间隙带舌被描边吞没负 gap；零宽
    # solid 仍成面两元素，fill none 零宽只
    # 剩胶囊一元素。容差口径（WL 追加，
    # Discovery Kimi-K2.7-Code 席测试质量
    # 项）：本组 gap 为解析几何精确值（直
    # 线/胶囊/矩，无弧采样弦切误差），浮点
    # 误差远小于 1e-9 mil 故断言用 1e-9；
    # 含弧采样或斜边采样的舌形测试改用
    # 1e-6（乃至 0.01）容差吸收弦切内缩，
    # 两档不可混用——1e-6 不是放宽判定，
    # 是采样几何的误差上界。
    assert abs(min_gap(elements(width=4.0),
                       (24.5, 10.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (7.5, 7.5)) < 0
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90°：胶囊长轴转横、矩转
    # x-15..-5/y10..20，矩顶/左舌与胶囊端
    # 帽/侧边舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-10.0, 22.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 15.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 文件解析：anchor oval + 偏移 gr_poly
    # fill solid 零 unknown，锚点+多边形两
    # 元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 1 3) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts (xy 0.5 0.25) '
        '(xy 1 0.25) (xy 1 0.75) (xy 0.5 0.75)) '
        '(stroke (width 0)) (fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wm_annulus_custom_anchor_oval_gr_rect_offset_fill_none_gap():
    # Round WM：check3 anchor oval 与 gr_rect
    # fill none 偏移舌形 gap。合成复核几何
    # sound pin 锁定（WI 只 pin 横长胶囊+轴
    # 向偏移矩）：竖长胶囊 10x30（段 y-10..
    # 10 半径 5）+ 斜偏移矩 x10..26/y5..13
    # 描边宽 4 环带外扩 2（外 x8..28/
    # y3..15、腔 x12..24/y7..11），腔心双
    # 相切 gap 0（fill none 不填腔）、矩右/
    # 顶外壁与胶囊顶端帽/侧边舌尖精确
    # 0.5、环带内与两铜间隙带舌负 gap、角
    # 胶囊对角 -1.5、零宽 fill none 只剩锚
    # 点（solid 成面对照）、反序角点同环、
    # 旋转 90° 随转、文件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM
    corners = ((10.0, 5.0), (26.0, 13.0))

    def elements(pts=corners, width=4.0,
                 fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in pts),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 30.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert len(els) == 9
    # 元素 type/坐标/半径断言样本（WM 追加，
    # 书生-A1.5 席残留）：不只探针点 gap——
    # 锚点胶囊 Polygon 包围盒 x[-5,5]/
    # y[-15,15]，环带四边 Polygon + 四角
    # Circle（圆心为矩四角、半径=描边半宽
    # 2），全 PAD/GND/层 0。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Polygon",
        "Circle", "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    anchor = els[0]
    xs = [p[0] for p in anchor.points]
    ys = [p[1] for p in anchor.points]
    assert abs(min(xs) + 5.0) < 1e-9
    assert abs(max(xs) - 5.0) < 1e-9
    assert abs(min(ys) + 15.0) < 1e-9
    assert abs(max(ys) - 15.0) < 1e-9
    circles = [el for el in els
               if isinstance(el, check3_mod.Circle)]
    assert [(c.center, c.radius) for c in circles] == [
        ((10.0, 5.0), 2.0), ((26.0, 5.0), 2.0),
        ((26.0, 13.0), 2.0), ((10.0, 13.0), 2.0)]
    ring = [el for el in els[1:]
            if isinstance(el, check3_mod.Polygon)]
    ring_xs = [p[0] for el in ring for p in el.points]
    ring_ys = [p[1] for el in ring for p in el.points]
    assert abs(min(ring_xs) - 8.0) < 1e-9
    assert abs(max(ring_xs) - 28.0) < 1e-9
    assert abs(min(ring_ys) - 3.0) < 1e-9
    assert abs(max(ring_ys) - 15.0) < 1e-9
    assert abs(min_gap(els, (18.0, 9.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (30.5, 9.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (18.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (18.0, 13.5)) < 0
    assert min_gap(els, (6.5, 9.0)) < 0
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (26.0 + diag, 13.0 + diag)) + 1.5) < 1e-9
    # 反序角点同环；零宽 fill none 只剩锚
    # 点，零宽 solid 成面两元素对照。
    els = elements(pts=tuple(reversed(corners)))
    assert len(els) == 9
    assert abs(min_gap(els, (18.0, 9.0)) - 0.0) < 1e-9
    assert len(elements(width=0.0)) == 1
    assert len(elements(width=0.0, fill=True)) == 2
    # 旋转 90° 胶囊转横、环转左上，腔心双
    # 相切随转、环顶/左外壁与胶囊端帽/侧
    # 边舌尖精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-9.0, 18.0)) - 0.0) < 1e-9
    assert abs(min_gap(els, (-9.0, 30.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 18.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 文件解析：anchor oval + 偏移 gr_rect
    # fill none 零 unknown，锚点+环带九元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 1 3) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect (start 1.0 0.5) '
        '(end 2.6 1.3) '
        '(stroke (width 0.16)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_wn_annulus_custom_anchor_oval_gr_arc_offset_fill_none_gap():
    # Round WN：check3 anchor oval 与 gr_arc
    # fill none 偏移舌形 gap。合成复核几何
    # sound pin 锁定（WK 只 pin fill solid 偏
    # 移扇区）：竖长胶囊 10x30（段 y-10..10
    # 半径 5）+ 斜偏移四分之一弧带 center
    # (20,10) r10 描边宽 4（环带 r8..12，
    # fill none 不填扇区内腔），弧带右/顶/
    # 对角外壁与胶囊顶/侧舌尖精确 0.5，内
    # 壁舌约 0.5、圆心舌 gap 约 6 无幻影
    # 填腔、缺失象限舌对平边 gap 约 3.07；
    # 零宽 fill none 只剩胶囊（solid 成扇区
    # 对照）、旋转 90° 随转、文件解析零
    # unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=4.0, fill=False, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((30.0, 10.0),
                         (20.0 + diag, 10.0 + diag),
                         (20.0, 20.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (10.0 / mil, 30.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚点胶囊 + 两端帽 Circle + 弧带采样
    # Polygon 段；元素 type 有序断言。
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    # 外壁 r12：右/顶/对角舌（中心 r14.5）
    # 精确 0.5；胶囊顶/侧舌精确 0.5。
    assert abs(min_gap(els, (34.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 24.5)) - 0.5) < 1e-9
    diag = 14.5 / math.sqrt(2.0)
    # 对角外壁为采样折线弦面，gap 略大于
    # 理想 0.5（弦高差约 0.0043）。
    assert 0.5 < min_gap(
        els, (20.0 + diag, 10.0 + diag)) < 0.51
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 内壁 r8：内腔舌（中心 r5.5）精确
    # 0.5；圆心舌不填腔 gap 约 6；弧带内舌
    # 负 gap；缺失 SE 象限无幻影铜。
    # 内壁采样弦面略内凸，gap 略小于 0.5。
    assert 0.49 < min_gap(els, (25.5, 10.0)) < 0.5
    assert min_gap(els, (20.0, 10.0)) > 5.9
    assert min_gap(els, (25.0, 15.0)) < 0
    assert abs(min_gap(els, (25.0, 5.0)) - 3.07) < 0.01
    # 零宽 fill none 只剩胶囊，零宽 solid 成
    # 扇区两元素对照。
    assert len(elements(width=0.0)) == 1
    assert len(elements(width=0.0, fill=True)) == 2
    # 旋转 90°：胶囊转横、弧带圆心转
    # (-10,20)，顶/左外壁与胶囊侧/端帽舌
    # 精确 0.5，圆心舌不填腔。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-10.0, 34.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-24.5, 20.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (-10.0, 20.0)) > 5.9
    # 文件解析：anchor oval + 偏移 gr_arc
    # fill none 描边 0.4mm 零 unknown，多元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 1 3) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start 3 1) '
        '(mid 2.7071 1.7071) (end 2 2) '
        '(stroke (width 0.4)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2


def test_wo_annulus_custom_anchor_oval_gr_circle_offset_solid_gap():
    # Round WO：check3 anchor oval 与 gr_circle
    # fill solid 偏移舌形 gap。合成复核几何
    # sound pin 锁定（WJ 只 pin 竖长胶囊+NE
    # 偏移盘）：横长胶囊 30x10（段 x-10..10
    # 半径 5）+ SW 斜偏移实心盘 center
    # (-20,-10) r10，盘左/盘底/对角舌尖与胶
    # 囊右端帽/顶/底侧边舌尖精确 0.5，盘心
    # 与胶囊左端帽舌负 gap（盘铜伸入左端帽
    # 舌域无幻影间隙）；宽描边外扩、零宽
    # solid 成盘（fill none 零宽只剩胶囊对
    # 照）、旋转 90° 胶囊转竖盘随转。元素
    # type/坐标/半径逐项断言。文件解析
    # anchor oval + 偏移 gr_circle fill solid
    # 零 unknown、锚点+盘两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=0.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                -20.0 / mil, -10.0 / mil),
            radius_mm=10.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert els[1].center == (-20.0, -10.0)
    assert els[1].radius == 10.0
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    # 胶囊外廓极值：x 正负 15、y 正负 5。
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 盘左/盘底/对角舌尖对盘缘精确 0.5，胶
    # 囊右端帽/顶/底舌尖对胶囊精确 0.5；盘
    # 心与左端帽舌负 gap。
    assert abs(min_gap(els, (-32.5, -10.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -22.5))
               - 0.5) < 1e-9
    diag = 12.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-20.0 - diag, -10.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    assert min_gap(els, (-20.0, -10.0)) < 0
    assert min_gap(els, (-17.5, 0.0)) < 0
    # 宽描边 4 外扩 r12：盘左舌尖 gap 仍
    # 0.5；零宽 solid 仍成盘两元素，fill
    # none 零宽只剩胶囊一元素。
    assert abs(min_gap(elements(width=4.0),
                       (-34.5, -10.0)) - 0.5) < 1e-9
    assert len(elements(width=0.0)) == 2
    assert len(elements(width=0.0, fill=False)) == 1
    # 旋转 90°：胶囊长轴转竖、盘心转
    # (10,-20)，盘右/盘底与胶囊顶/侧舌精
    # 确 0.5，盘心舌负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (22.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (10.0, -32.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (10.0, -20.0)) < 0
    # 文件解析：anchor oval 横长 + SW 偏移
    # gr_circle fill solid 零 unknown，锚点+
    # 盘两元素。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle (center -2 -1) '
        '(end -1 -1) (stroke (width 0)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wp_annulus_custom_anchor_oval_gr_poly_offset_fill_none_gap():
    # Round WP：check3 anchor oval 与 gr_poly
    # fill none 偏移舌形 gap。合成复核几何
    # sound pin 锁定（WL 只 pin fill solid
    # 偏移面）：横长胶囊 30x10（段 x-10..10
    # 半径 5）+ 斜偏移空心矩环 x10..20/
    # y5..15 描边宽 2（外缘外扩一、内缘内
    # 缩一），环右/顶/对角舌尖与胶囊右端
    # 帽/顶/底舌尖精确 0.5，环心孔舌精确
    # 2.0（fill none 不成面、无幻影铜），
    # 胶囊与环左缘交叠舌负 gap；宽描边 4
    # 外扩、零宽 fill none 只剩胶囊（元素
    # 类型断言，WO 交叉残留）、零宽 solid
    # 成面对照、旋转 90° 胶囊转竖环随转。
    # 元素 type/胶囊外廓极值逐项断言。文件
    # 解析 anchor oval + 偏移 gr_poly fill
    # none 零 unknown、锚点+环八元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=False, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((10.0, 5.0), (20.0, 5.0),
                         (20.0, 15.0), (10.0, 15.0)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 胶囊 Polygon + 环四边 Polygon 与四角
    # Circle 共九元素，全 PAD/GND/层 0。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle", "Polygon", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 环右/顶/对角舌尖对环外缘精确 0.5，
    # 胶囊右端帽/顶/底舌尖精确 0.5；环心
    # 孔舌精确 2.0（内缘 y6..14/x11..19，
    # 孔内无幻影铜）；交叠舌负 gap。
    assert abs(min_gap(els, (23.5, 10.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 18.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (20.0 + diag, 15.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 10.0))
               - 2.0) < 1e-9
    assert min_gap(els, (7.5, 10.0)) < 0
    # 宽描边 4 外扩二、孔缩：环右舌尖 gap
    # 仍 0.5，环心孔舌精确 1.0；零宽 fill
    # none 只剩胶囊一 Polygon（元素类型断
    # 言，WO 交叉残留：不止计数，防零宽环
    # 误成面/误成盘），零宽 solid 成面两
    # Polygon 对照。
    assert abs(min_gap(elements(width=4.0),
                       (24.5, 10.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (15.0, 10.0)) - 1.0) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    assert [type(el).__name__ for el in elements(
        width=0.0, fill=True)] == [
        "Polygon", "Polygon"]
    # 旋转 90°：胶囊长轴转竖、环转
    # x-15..-5/y10..20，环顶/左与胶囊顶/
    # 侧舌精确 0.5，环心孔舌精确 2.0。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-10.0, 23.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-18.5, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-10.0, 15.0))
               - 2.0) < 1e-9
    # 文件解析：anchor oval 横长 + 偏移
    # gr_poly fill none 描边零 unknown，锚
    # 点+环共九元素，pad_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts (xy 1 0.5) '
        '(xy 2 0.5) (xy 2 1.5) (xy 1 1.5)) '
        '(stroke (width 0.2)) (fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.pad_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "pad_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_wq_annulus_custom_anchor_oval_gr_circle_offset_fill_none_gap():
    # Round WQ：check3 anchor oval 与
    # gr_circle fill none 偏移舌形 gap。
    # 合成复核几何 sound pin 锁定（WO 只
    # pin fill solid 偏移面）：横长胶囊
    # 30x10（段 x-10..10 半径 5）+ SW 斜
    # 偏移空心圆环 center (-20,-10) r10
    # 描边宽 2（外缘 r11、内缘 r9），环
    # 左/环底/对角舌尖与胶囊右端帽/顶/
    # 底舌尖精确 0.5，环心孔舌精确 7.0
    # （fill none 不成面、无幻影铜），胶
    # 囊左端帽与环交叠舌负 gap；宽描边
    # 4 外扩孔缩（环心孔舌精确 6.0）、零
    # 宽 fill none 只剩胶囊一 Polygon（元
    # 素类型断言）、零宽 solid 成盘对照、
    # 旋转 90° 胶囊转竖环随转。元素
    # type/环心/外缘半径/胶囊外廓极值逐
    # 项断言。文件解析 anchor oval + 偏移
    # gr_circle fill none 零 unknown、锚
    # 点+环两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                -20.0 / mil, -10.0 / mil),
            radius_mm=10.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert els[1].center == (-20.0, -10.0)
    assert els[1].radius == 11.0
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 环左/环底/对角舌尖对环外缘精确
    # 0.5，胶囊右端帽/顶/底舌尖精确
    # 0.5；环心孔舌精确 7.0（内缘 r9 减
    # 舌半径 2，孔内无幻影铜）；左端帽交
    # 叠舌负 gap。
    assert abs(min_gap(els, (-33.5, -10.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -23.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-20.0 - diag, -10.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -10.0))
               - 7.0) < 1e-9
    assert min_gap(els, (-17.5, 0.0)) < 0
    # 宽描边 4 外扩 r12、孔缩 r8：环左舌
    # 尖 gap 仍 0.5，环心孔舌精确 6.0；
    # 零宽 fill none 只剩胶囊一 Polygon
    # （元素类型断言，防零宽环误成盘），
    # 零宽 solid 成盘两元素对照。
    assert abs(min_gap(elements(width=4.0),
                       (-34.5, -10.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-20.0, -10.0)) - 6.0) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    assert [type(el).__name__ for el in elements(
        width=0.0, fill=True)] == [
        "Polygon", "Circle"]
    # 旋转 90°：胶囊长轴转竖、环心转
    # (10,-20)，环右/环底与胶囊顶/侧舌
    # 精确 0.5，环心孔舌精确 7.0。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (23.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (10.0, -33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (10.0, -20.0))
               - 7.0) < 1e-9
    # 文件解析：anchor oval 横长 + SW 偏移
    # gr_circle fill none 描边零 unknown，
    # 锚点+环两元素，footprint_unknown
    # 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle (center -2 -1) '
        '(end -1 -1) (stroke (width 0.2)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wr_annulus_custom_anchor_oval_gr_line_offset_gap():
    # Round WR：check3 anchor oval 与
    # gr_line 偏移舌形 gap。合成复核几何
    # sound pin 锁定（VT 只 pin 居中宽描
    # 边面）：横长胶囊 30x10（段 x-10..10
    # 半径 5）+ SW 偏移水平描边线段
    # (-25,-12.5)-(-5,-12.5) 宽 2（矩
    # x-25..-5/y-13.5..-11.5、两端帽
    # r1），线顶/线底/左端帽/右端帽/对
    # 角舌尖与胶囊右端帽/顶/左端帽舌尖
    # 精确 0.5，线心交叠舌负 gap；宽描
    # 边 4 外扩、零宽只剩胶囊、旋转 90°
    # 线转竖随转。元素 type/端帽心半径/
    # 矩外廓/胶囊外廓极值逐项断言，文件
    # 解析零 unknown 四元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, -12.5 / mil),
             kicad.Point(-5.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (-25.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, -12.5)
    assert els[3].radius == 1.0
    # 线顶/线底/左端帽/右端帽舌尖对描边
    # 精确 0.5，对角舌尖对左端帽精确
    # 0.5，胶囊右端帽/顶/左端帽舌尖精确
    # 0.5；线心交叠舌负 gap。
    assert abs(min_gap(els, (-15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）：线顶/线底/左端帽舌尖
    # gap 仍精确 0.5；零宽只剩胶囊一
    # Polygon（元素类型断言）。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：胶囊长轴转竖、线转竖
    # x=12.5/y-25..-5，线右/线左/底端帽
    # 与胶囊顶/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval 横长 + SW 偏
    # 移 gr_line 描边零 unknown、锚点+矩
    # +两端帽四元素，footprint_unknown
    # 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_line (start -2.5 -1.25) '
        '(end -0.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_ws_annulus_custom_anchor_rect_gr_circle_offset_fill_none_gap():
    # Round WS：check3 anchor rect 与
    # gr_circle fill none 偏移舌形 gap。
    # 合成复核几何 sound pin 锁定（WA 只
    # pin fill solid 居中面、WQ 为 anchor
    # oval 偏移面）：矩锚 30x10（x-15..15
    # /y-5..5）+ SW 斜偏移空心圆环
    # center (-20,-10) r10 描边宽 2（外
    # 缘 r11、内缘 r9），环左/环底/对角
    # 舌尖与矩右/顶/底舌尖精确 0.5，环
    # 心孔舌精确 sqrt(50)-2（矩 SW 角
    # (-15,-5) 距环心 sqrt(50) 主导、非
    # oval 面 7.0，孔内无幻影铜），矩角
    # 内舌负 gap；宽描边 4 外扩孔缩环左
    # 舌尖仍 0.5、环心孔舌不变（矩角主
    # 导），零宽 fill none 只剩矩一
    # Polygon、零宽 solid 成盘对照，旋
    # 转 90° 矩转竖环随转。元素 type/环
    # 心/外缘半径/矩外廓极值逐项断言。
    # 文件解析 anchor rect + 偏移
    # gr_circle fill none 零 unknown、锚
    # 点+环两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                -20.0 / mil, -10.0 / mil),
            radius_mm=10.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert els[1].center == (-20.0, -10.0)
    assert els[1].radius == 11.0
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-33.5, -10.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -23.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-20.0 - diag, -10.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 环心孔舌：矩 SW 角距环心 sqrt(50)，
    # gap 精确 sqrt(50)-2（oval 面为
    # 7.0，矩角舌更探入孔内）；矩角内舌
    # 负 gap。
    assert abs(min_gap(els, (-20.0, -10.0))
               - (math.sqrt(50.0) - 2.0)) < 1e-9
    assert min_gap(els, (-15.0, -5.0)) < 0
    # 宽描边 4 外扩 r12、孔缩 r8：环左舌
    # 尖 gap 仍 0.5，环心孔舌仍矩角主导
    # sqrt(50)-2；零宽 fill none 只剩矩
    # 一 Polygon，零宽 solid 成盘对照。
    assert abs(min_gap(elements(width=4.0),
                       (-34.5, -10.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-20.0, -10.0))
               - (math.sqrt(50.0) - 2.0)) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    assert [type(el).__name__ for el in elements(
        width=0.0, fill=True)] == [
        "Polygon", "Circle"]
    # 旋转 90°：矩长轴转竖、环心转
    # (10,-20)，环右/环底与矩顶/侧舌精
    # 确 0.5，环心孔舌 sqrt(50)-2。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (23.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (10.0, -33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (10.0, -20.0))
               - (math.sqrt(50.0) - 2.0)) < 1e-9
    # 文件解析：anchor rect 横长 + SW 偏
    # 移 gr_circle fill none 描边零
    # unknown，锚点+环两元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_circle (center -2 -1) '
        '(end -1 -1) (stroke (width 0.2)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wt_annulus_custom_anchor_rect_gr_rect_offset_fill_none_gap():
    # Round WT：check3 anchor rect 与
    # gr_rect fill none 偏移舌形 gap。合成
    # 复核几何 sound pin 锁定（VF 只 pin
    # 居中面、WS 为 gr_circle 偏移面）：
    # 矩锚 30x10（x-15..15/y-5..5）+ SW
    # 斜偏移空心矩框 (-40,-30)..(-20,-10)
    # 描边宽 2（外廓 -41..-19/-31..-9、
    # 内腔 -39..-21/-29..-11），框左/框
    # 底/锚右/锚顶/锚底舌尖精确 0.5，锚
    # SW 角对角舌锚角主导精确 0.5，框心
    # 腔舌精确 7.0（腔
    # 内无幻影铜），锚角内舌负 gap；宽描
    # 边 4 外扩腔缩框左舌尖仍 0.5、框心
    # 腔舌 6.0，零宽 fill none 只剩矩一
    # Polygon、零宽 solid 成矩对照，旋转
    # 90° 矩转竖框随转。元素 type/外廓极
    # 值逐项断言。文件解析 anchor rect +
    # 偏移 gr_rect fill none 零 unknown、
    # 锚点+框分解九元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=False, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(-40.0 / mil, -30.0 / mil),
             kicad.Point(-20.0 / mil, -10.0 / mil)),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 框分解为四边 Polygon + 四角 Circle
    # （圆角帽），锚矩一 Polygon 在首。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle", "Polygon", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    xs = [pt[0] for el in els[1:]
          for pt in getattr(el, "points", ())]
    ys = [pt[1] for el in els[1:]
          for pt in getattr(el, "points", ())]
    assert abs(min(xs) + 41.0) < 1e-9
    assert abs(max(xs) + 19.0) < 1e-9
    assert abs(min(ys) + 31.0) < 1e-9
    assert abs(max(ys) + 9.0) < 1e-9
    corners = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert corners == [
        (-40.0, -30.0), (-40.0, -10.0),
        (-20.0, -30.0), (-20.0, -10.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (-43.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 对角舌：框 NE 外角 (-19,-9) 与锚 SW
    # 角 (-15,-5) 相距 sqrt(32)，舌心取锚
    # 角 SW 对角 2.5 处时锚角主导 gap 精
    # 确 0.5（框角更远不抢舌）；框心腔舌
    # 精确 7.0，锚角内舌负 gap。
    diag = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-15.0 - diag, -5.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -20.0))
               - 7.0) < 1e-9
    assert min_gap(els, (-15.0, -5.0)) < 0
    # 宽描边 4 外扩 1、腔缩 1：框左舌尖
    # gap 仍 0.5，框心腔舌 6.0；零宽
    # fill none 只剩矩一 Polygon，零宽
    # solid 成矩对照。
    assert abs(min_gap(elements(width=4.0),
                       (-44.5, -20.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, -20.0)) - 6.0) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    assert [type(el).__name__ for el in elements(
        width=0.0, fill=True)] == [
        "Polygon", "Polygon"]
    # 旋转 90°：矩长轴转竖、框转 NE 侧
    # （外廓 x9..31/y-41..-19），框右/框
    # 底与锚顶/侧舌精确 0.5，框心腔舌
    # 7.0。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -43.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -30.0))
               - 7.0) < 1e-9
    # 文件解析：anchor rect 横长 + SW 偏
    # 移 gr_rect fill none 描边零
    # unknown，锚点+框分解九元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_rect (start -4 -3) '
        '(end -2 -1) (stroke (width 0.2)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_wu_annulus_custom_anchor_rect_gr_arc_offset_fill_none_gap():
    # Round WU：check3 anchor rect 与 gr_arc
    # fill none 偏移舌形 gap。合成复核几何
    # sound pin 锁定（VL 只 pin 居中扇区、
    # WN 为 oval 偏移面）：矩锚 30x10
    # （x-15..15/y-5..5）+ SW 斜偏移四分
    # 之一弧带 center (-30,-20) r10 描边
    # 宽 2（环带 r9..11，fill none 不填扇
    # 区内腔），弧带东/南端帽与矩锚右/顶/
    # 底舌尖精确 0.5，对角外壁采样弦面
    # gap 约 0.502，圆心腔舌约 6.988 无幻
    # 影填腔，弧带内舌负 gap；宽描边 4 东
    # 舌仍 0.5、圆心腔舌约 5.988，零宽
    # fill none 只剩矩一 Polygon、零宽
    # solid 成扇区对照，旋转 90° 矩转竖弧
    # 带随转。元素 type/端帽逐项断言，文
    # 件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=False, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag, -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚矩一 Polygon + 两端帽 Circle + 弧带
    # 采样 Polygon 段；元素 type 有序断言。
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0), (-20.0, -20.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 弧带东/南端帽舌与锚右/顶/底舌精确
    # 0.5；对角外壁采样弦面 gap 略大于理
    # 想 0.5（弦高差约 0.0017）。
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert 0.5 < min_gap(
        els, (-30.0 + diag, -20.0 - diag)) < 0.51
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 圆心腔舌不填腔约 6.988，弧带内舌负
    # gap；宽描边 4 东舌仍 0.5、腔舌约
    # 5.988；零宽 fill none 只剩矩，零宽
    # solid 成扇区对照。
    assert 6.98 < min_gap(els, (-30.0, -20.0)) < 7.0
    assert min_gap(els, (-23.0, -27.0)) < 0
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0)) - 0.5) < 1e-9
    assert 5.98 < min_gap(
        elements(width=4.0), (-30.0, -20.0)) < 6.0
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    assert len(elements(width=0.0, fill=True)) == 2
    # 旋转 90°：矩长轴转竖、弧带圆心转
    # (20,-30)，北/东端帽与锚顶/侧舌精确
    # 0.5，圆心腔舌不填腔。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert 6.98 < min_gap(els, (20.0, -30.0)) < 7.0
    # 文件解析：anchor rect 横长 + SW 偏移
    # gr_arc fill none 描边零 unknown，锚点
    # +端帽+弧带多元素，footprint_unknown
    # 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc (start -2 -2) '
        '(mid -2.2929 -2.7071) (end -3 -3) '
        '(stroke (width 0.2)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2


def test_wv_annulus_custom_anchor_rect_gr_poly_offset_fill_none_gap():
    # Round WV：check3 anchor rect 与
    # gr_poly fill none 偏移舌形 gap。几何
    # sound pin 锁定（WP 为 oval 偏移面）：
    # 矩锚 30x10（x-15..15/y-5..5）+ SW
    # 偏移方环 gr_poly 四点
    # (-26.5,-16.5)..(-16.5,-6.5) 描边宽
    # 2 fill none（环带外廓 -27.5..-15.5/
    # -17.5..-5.5，内腔 -25.5..-17.5/
    # -15.5..-7.5 不填），环南/西舌尖精
    # 确 0.5、腔心舌 2.0 无幻影填腔、锚
    # 南舌 0.5，宽描边 4 腔舌 1.0/南舌
    # 外移 0.5，零宽 fill none 只剩矩一
    # Polygon、solid 腔舌负 gap 对照，旋
    # 转 90° 矩转竖环随转。元素 type 逐项
    # 断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=False, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, -16.5),
                         (-16.5, -16.5),
                         (-16.5, -6.5),
                         (-26.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚矩一 Polygon + 环四边 Polygon 与四
    # 角帽 Circle 交替，元素 type 有序断言。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle", "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 环南/西舌尖精确 0.5、腔心舌 2.0 不
    # 填腔、锚南舌 0.5。
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, -11.5))
               - 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 宽描边 4：腔舌收至 1.0、南舌外移
    # 一（中心 -21 仍 0.5）；零宽 fill
    # none 只剩矩，solid 腔舌负 gap 对照。
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -11.5))
        - 1.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-16.5, -21.0))
        - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    assert min_gap(
        elements(fill=True), (-21.5, -11.5)) < 0
    # 旋转 90°：矩长轴转竖、环随转至
    # x 6.5..16.5/y -26.5..-16.5 一带，南
    # 舌与腔舌同值。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, -21.5))
               - 2.0) < 1e-9
    # 文件解析：anchor rect + SW 偏移
    # gr_poly fill none 描边零 unknown，锚
    # 点+环边+角帽多元素，footprint_
    # unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_poly (pts '
        '(xy -2.65 -1.65) (xy -1.65 -1.65) '
        '(xy -1.65 -0.65) (xy -2.65 -0.65)) '
        '(stroke (width 0.2)) '
        '(fill none))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 9


def test_ww_annulus_custom_anchor_rect_gr_line_offset_gap():
    # Round WW：check3 anchor rect 与
    # gr_line 偏移舌形 gap。几何 sound
    # pin 锁定（WV 为 gr_poly 偏移面）：
    # 矩锚 30x10（x-15..15/y-5..5）+ SW
    # 偏移线段 (-26.5,-16.5)..(-16.5,
    # -16.5) 描边宽 2（胶囊带底 -17.5、
    # 西帽心 -26.5），南舌/西帽舌精确
    # 0.5、线心负 gap、锚南舌 0.5，宽
    # 描边 4 南舌外移一，零宽只剩矩，
    # 旋转 90° 线转竖东舌同值。元素
    # type 逐项断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, -16.5),
                         (-16.5, -16.5)))
        prim = kicad.CustomPrimitive(
            "gr_line", pts, width / mil, fill=False)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚矩 + 线矩 + 两端帽，type 有序断言。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 南舌/西帽舌精确 0.5、线心负 gap、
    # 锚南舌 0.5。
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -16.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -16.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 宽描边 4 南舌外移一；零宽只剩矩。
    assert abs(min_gap(
        elements(width=4.0), (-16.5, -21.0))
        - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：线转竖 x=16.5 东舌同值。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + SW 偏移
    # gr_line 描边零 unknown，四元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_line '
        '(start -2.65 -1.65) (end -1.65 -1.65) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_wx_annulus_custom_anchor_rect_gr_rect_offset_fill_solid_gap():
    # Round WX：check3 anchor rect 与
    # gr_rect fill solid 偏移舌形 gap。
    # 几何 sound pin 锁定（WT 为 fill
    # none 偏移面）：矩锚 30x10
    # （x-15..15/y-5..5）+ SW 斜偏移实
    # 心矩 (-40,-30)..(-20,-10) 描边宽
    # 2（外廓 -41..-19/-31..-9，实心无
    # 腔），框左/框底/锚右/锚顶/锚底舌
    # 尖精确 0.5，框心舌负 gap（与 WT
    # 腔舌 7.0 对照证实心），宽描边 4
    # 外扩一框左舌尖外移，零宽 solid 仍
    # 成矩（外廓 -40..-20、框左舌 1.5），
    # 旋转 90° 矩转竖框随转。元素 type/
    # 外廓极值逐项断言，文件解析零
    # unknown、二元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            (kicad.Point(-40.0 / mil, -30.0 / mil),
             kicad.Point(-20.0 / mil, -10.0 / mil)),
            width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚矩 + 实心矩各一 Polygon（无框分
    # 解、无角帽，与 WT 九元素对照）。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    xs = [pt[0] for pt in els[1].points]
    ys = [pt[1] for pt in els[1].points]
    assert abs(min(xs) + 41.0) < 1e-9
    assert abs(max(xs) + 19.0) < 1e-9
    assert abs(min(ys) + 31.0) < 1e-9
    assert abs(max(ys) + 9.0) < 1e-9
    assert abs(min_gap(els, (-43.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 框心实心负 gap（WT fill none 腔舌
    # 7.0 对照）；锚角内舌负 gap。
    assert min_gap(els, (-30.0, -20.0)) < 0
    assert min_gap(els, (-15.0, -5.0)) < 0
    # 宽描边 4 外扩 1：框左舌尖外移至
    # -44.5 处 gap 仍 0.5；零宽 solid
    # 仍成矩，框左舌 1.5、框心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (-44.5, -20.0)) - 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    xs = [pt[0] for pt in els0[1].points]
    assert abs(min(xs) + 40.0) < 1e-9
    assert abs(max(xs) + 20.0) < 1e-9
    assert abs(min_gap(els0, (-43.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, -20.0)) < 0
    # 旋转 90°：矩长轴转竖、框转 NE 侧
    # （外廓 x9..31/y-41..-19），框右/框
    # 底与锚顶/侧舌精确 0.5，框心负
    # gap。
    els = elements(angle=90.0)
    xs = [pt[0] for pt in els[1].points]
    ys = [pt[1] for pt in els[1].points]
    assert abs(min(xs) - 9.0) < 1e-9
    assert abs(max(xs) - 31.0) < 1e-9
    assert abs(min(ys) + 41.0) < 1e-9
    assert abs(max(ys) + 19.0) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -43.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (20.0, -30.0)) < 0
    # 文件解析：anchor rect 横长 + SW 偏
    # 移 gr_rect fill solid 描边零
    # unknown，锚点+实心矩二元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_rect (start -4 -3) '
        '(end -2 -1) (stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wy_annulus_custom_anchor_rect_gr_circle_offset_fill_solid_gap():
    # Round WY：check3 anchor rect 与
    # gr_circle fill solid 偏移舌形 gap。
    # 几何 sound pin 锁定（WS 为 fill
    # none 偏移面、WA 为 fill solid 居中
    # 面）：矩锚 30x10（x-15..15/y-5..5）
    # + SW 斜偏移实心圆盘 center
    # (-20,-10) r10 描边宽 2（外缘 r11，
    # 实心无孔），盘左/盘底/对角与矩右/
    # 顶/底舌尖精确 0.5，盘心舌负 gap
    # （与 WS 环心孔舌 sqrt(50)-2 对照
    # 证实心），矩角内舌负 gap；宽描边
    # 4 外扩 r12 盘左舌尖外移、盘心负
    # gap，零宽 solid 仍成盘 r10（盘左
    # 舌 1.5、盘心负 gap，与 WS 零宽
    # fill none 只剩矩对照），旋转 90°
    # 矩转竖盘随转。元素 type/盘心/外缘
    # 半径/矩外廓极值逐项断言。文件解析
    # anchor rect + 偏移 gr_circle fill
    # solid 零 unknown、锚点+盘两元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(
                -20.0 / mil, -10.0 / mil),
            radius_mm=10.0 / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert els[1].center == (-20.0, -10.0)
    assert els[1].radius == 11.0
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-33.5, -10.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -23.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-20.0 - diag, -10.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 盘心实心负 gap（WS 环心孔舌
    # sqrt(50)-2 对照）；矩角内舌负 gap。
    assert min_gap(els, (-20.0, -10.0)) < 0
    assert min_gap(els, (-15.0, -5.0)) < 0
    # 宽描边 4 外扩 r12：盘左舌尖外移至
    # -34.5 处 gap 仍 0.5、盘心负 gap；
    # 零宽 solid 仍成盘 r10，盘左舌
    # 1.5、盘心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (-34.5, -10.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-20.0, -10.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert els0[1].radius == 10.0
    assert abs(min_gap(els0, (-33.5, -10.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-20.0, -10.0)) < 0
    # 旋转 90°：矩长轴转竖、盘心转
    # (10,-20)，盘右/盘底与矩顶/侧舌精
    # 确 0.5，盘心负 gap。
    els = elements(angle=90.0)
    assert abs(els[1].center[0] - 10.0) < 1e-9
    assert abs(els[1].center[1] + 20.0) < 1e-9
    assert abs(min_gap(els, (23.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (10.0, -33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (10.0, -20.0)) < 0
    # 文件解析：anchor rect 横长 + SW 偏
    # 移 gr_circle fill solid 描边零
    # unknown，锚点+盘两元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_circle (center -2 -1) '
        '(end -1 -1) (stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_wz_annulus_custom_anchor_rect_gr_arc_offset_fill_solid_gap():
    # Round WZ：check3 anchor rect 与 gr_arc
    # fill solid 偏移舌形 gap。几何 sound
    # pin 锁定（WU 为 fill none 偏移面、VL
    # 为 fill solid 居中扇区面）：矩锚
    # 30x10（x-15..15/y-5..5）+ SW 斜偏移
    # 四分之一弧 center (-30,-20) r10 描
    # 边宽 2，实心扇区填腔，弧东/南端帽
    # 与矩右/顶/底舌尖精确 0.5，对角外壁
    # 舌精确 0.5，圆心舌负 gap（WU 腔舌
    # 约 6.988 对照证实心）；宽描边 4 东舌
    # 外移、圆心负 gap，零宽 solid 仍成扇
    # 区（东舌 1.5、圆心负 gap，与 WU 零
    # 宽 fill none 只剩矩对照），旋转 90°
    # 矩转竖弧随转。元素 type/端帽/矩外廓
    # 逐项断言，文件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag, -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0), (-20.0, -20.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5)) - 0.5) < 1e-9
    # 圆心实心负 gap（WU 腔舌约 6.988 对
    # 照）；扇区内舌负 gap。
    assert min_gap(els, (-30.0, -20.0)) < 0
    assert min_gap(els, (-23.0, -27.0)) < 0
    # 宽描边 4 东舌外移至 -15.5 处 gap 仍
    # 0.5、圆心负 gap；零宽 solid 仍成扇
    # 区，东舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-30.0, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, -20.0)) < 0
    # 旋转 90°：矩长轴转竖、弧圆心转
    # (20,-30)，北/东端帽与锚顶/侧舌精确
    # 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert min_gap(els, (20.0, -30.0)) < 0
    # 文件解析：anchor rect 横长 + SW 偏移
    # gr_arc fill solid 描边零 unknown，锚
    # 点+端帽+扇区多元素，footprint_
    # unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc (start -2 -2) '
        '(mid -2.2929 -2.7071) (end -3 -3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2


def test_xa_annulus_custom_anchor_rect_gr_poly_offset_fill_solid_gap():
    # Round XA：check3 anchor rect 与
    # gr_poly fill solid 偏移舌形 gap。几何
    # sound pin 锁定（WV 为 fill none 偏移
    # 面、VZ 为 fill solid 居中面）：矩锚
    # 30x10（x-15..15/y-5..5）+ SW 偏移方
    # 块 gr_poly 四点 (-26.5,-16.5)..
    # (-16.5,-6.5) 描边宽 2 fill solid
    # （实心外廓 -27.5..-15.5/-17.5..-5.5），
    # 块南/西舌尖精确 0.5、块心负 gap
    # （WV 腔心舌 2.0 对照证实心）、锚南
    # 舌 0.5；宽描边 4 南/西舌外移负
    # gap、零宽 solid 仍成方块（南舌
    # 1.5、块心负 gap，与 WV 零宽 fill
    # none 只剩矩对照），旋转 90° 矩转竖
    # 块随转。元素 type 有序断言，文件解
    # 析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, -16.5),
                         (-16.5, -16.5),
                         (-16.5, -6.5),
                         (-26.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚矩 + 实心块 Polygon + 环四边
    # Polygon 与四角帽 Circle 交替。
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    # 块南/西舌尖精确 0.5、块心实心负
    # gap、锚南舌 0.5；fill none 腔心舌
    # 2.0 对照。
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    # 宽描边 4 南舌外移至 -21 处 gap 仍
    # 0.5、原南舌负 gap；零宽 solid 仍成
    # 方块（锚矩+块二 Polygon），南舌
    # 1.5、块心负 gap。
    assert abs(min_gap(
        elements(width=4.0), (-16.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-16.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, -11.5)) < 0
    # 旋转 90°：矩长轴转竖、块随转至
    # x 6.5..16.5/y -26.5..-16.5 一带，东
    # 舌 0.5、块心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, -21.5)) < 0
    # 文件解析：anchor rect + SW 偏移
    # gr_poly fill solid 描边零 unknown，
    # 锚点+块+环边+角帽十元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_poly (pts '
        '(xy -2.65 -1.65) (xy -1.65 -1.65) '
        '(xy -1.65 -0.65) (xy -2.65 -0.65)) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 10


def test_xb_annulus_custom_anchor_circle_gr_poly_offset_fill_solid_gap():
    # Round XB：check3 anchor circle 与
    # gr_poly fill solid 偏移舌形 gap。几何
    # sound pin 锁定（WF 为 fill solid 东
    # 舌面、WG 为 fill none 面、XA 为锚
    # rect 偏移面）：锚圆短边半径 5 + SW
    # 偏移方块 gr_poly 四点
    # (-26.5,-16.5)..(-16.5,-6.5) 描边宽
    # 2 fill solid（实心外廓
    # -27.5..-15.5/-17.5..-5.5），块南/西
    # 舌尖精确 0.5、块心负 gap（fill none
    # 腔心舌 2.0 对照证实心）、锚圆顶舌
    # 0.5；宽描边 4 南舌外移、零宽 solid
    # 仍成块，旋转 90° 块随转。元素 type
    # 有序断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, -16.5),
                         (-16.5, -16.5),
                         (-16.5, -6.5),
                         (-26.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 锚圆 Circle + 实心块 Polygon + 环
    # 四边 Polygon 与四角帽 Circle 交替。
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    # 块南/西舌尖精确 0.5、块心实心负
    # gap、锚圆顶舌 0.5；fill none 腔心
    # 舌 2.0 对照。
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    # 宽描边 4 南舌外移至 -21 处 gap 仍
    # 0.5、原南舌负 gap；零宽 solid 仍成
    # 块（锚圆+块二元素），南舌 1.5、块
    # 心负 gap。
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, -11.5)) < 0
    # 旋转 90°：块随转至 x 6.5..16.5/
    # y -26.5..-16.5 一带，东舌 0.5、块
    # 心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, -21.5)) < 0
    # 文件解析：anchor circle + SW 偏移
    # gr_poly fill solid 描边零 unknown，
    # 锚圆+块+环边+角帽十元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_poly (pts '
        '(xy -2.65 -1.65) (xy -1.65 -1.65) '
        '(xy -1.65 -0.65) (xy -2.65 -0.65)) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 10


def test_xc_annulus_custom_anchor_oval_gr_poly_offset_fill_solid_gap():
    # Round XC：check3 anchor oval 与
    # gr_poly fill solid 偏移舌形 gap。几
    # 何 sound pin 锁定（WL 为竖胶囊斜偏
    # 移面、XB 为锚 circle SW 偏移面）：
    # 横胶囊 30x10（段 x-10..10 半径 5）
    # + SW 偏移方块 gr_poly 四点
    # (-26.5,-16.5)..(-16.5,-6.5) 描边宽
    # 2 fill solid（实心外廓
    # -27.5..-15.5/-17.5..-5.5），块南/西
    # 舌尖精确 0.5、块心负 gap（fill none
    # 腔心舌 2.0 对照证实心）、胶囊顶/西
    # 端帽舌 0.5；宽描边 4 南舌外移、零
    # 宽 solid 仍成块，旋转 90° 随转。元
    # 素 type 有序断言，文件解析零
    # unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, -16.5),
                         (-16.5, -16.5),
                         (-16.5, -6.5),
                         (-26.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, -11.5)) < 0
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts '
        '(xy -2.65 -1.65) (xy -1.65 -1.65) '
        '(xy -1.65 -0.65) (xy -2.65 -0.65)) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 10


def test_xd_annulus_custom_anchor_circle_gr_arc_offset_fill_solid_gap():
    # Round XD：check3 anchor circle 与
    # gr_arc fill solid 偏移舌形 gap。几
    # 何 sound pin 锁定（WZ 为锚 rect 偏
    # 移面、XB 为锚 circle gr_poly 面）：
    # 锚圆短边半径 5 + SW 斜偏移四分之
    # 一弧 center (-30,-20) r10 描边宽
    # 2，实心扇区填腔，弧东/南端帽与锚
    # 圆顶/侧舌尖精确 0.5，对角外壁舌精
    # 确 0.5，圆心负 gap（fill none 腔
    # 舌约 6.988 对照证实心）；宽描边 4
    # 东舌外移，零宽 solid 仍成扇区，旋
    # 转 90° 弧随转。元素 type/端帽/锚
    # 圆逐项断言，文件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag,
                          -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__
            for el in els[:3]] == [
        "Circle", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0),
                    (-20.0, -20.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    # 圆心实心负 gap（fill none 腔舌约
    # 6.988 对照）；扇区内舌负 gap。
    assert min_gap(els, (-30.0, -20.0)) < 0
    assert min_gap(els, (-23.0, -27.0)) < 0
    assert abs(min_gap(
        elements(fill=False), (-30.0, -20.0))
        - 6.987954562051717) < 1e-9
    # 宽描边 4 东舌外移至 -15.5 处 gap
    # 仍 0.5；零宽 solid 仍成扇区（锚圆
    # +扇区二元素），东舌 1.5、圆心负
    # gap。
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0))
               - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-30.0, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] \
        == ["Circle", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, -20.0)) < 0
    # 旋转 90°：弧圆心转 (20,-30)，北/
    # 东端帽与锚圆顶舌精确 0.5，圆心负
    # gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert min_gap(els, (20.0, -30.0)) < 0
    # 文件解析：anchor circle + SW 偏移
    # gr_arc fill solid 描边零 unknown，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_arc (start -2 -2) '
        '(mid -2.2929 -2.7071) (end -3 -3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan


def test_xe_annulus_custom_anchor_oval_gr_arc_offset_fill_solid_gap():
    # Round XE：check3 anchor oval 与
    # gr_arc fill solid 偏移舌形 gap。几
    # 何 sound pin 锁定（XD 为锚 circle
    # 偏移面、XC 为锚 oval gr_poly 面）：
    # 横胶囊 30x10 + SW 斜偏移四分之一
    # 弧 center (-30,-20) r10 描边宽 2，
    # 实心扇区填腔，弧东/南端帽与胶囊
    # 顶/西端帽舌尖精确 0.5，对角外壁舌
    # 精确 0.5，圆心负 gap（fill none
    # 腔舌约 6.988 对照证实心）；宽描边
    # 4 东舌外移，零宽 solid 仍成扇区
    # （东舌 1.5、圆心负 gap），旋转
    # 90° 弧随转。元素 type/端帽/胶囊
    # 包围盒逐项断言，文件解析零
    # unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag,
                          -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__
            for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0),
                    (-20.0, -20.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    # 圆心实心负 gap（fill none 腔舌约
    # 6.988 对照）；扇区内舌负 gap。
    assert min_gap(els, (-30.0, -20.0)) < 0
    assert min_gap(els, (-23.0, -27.0)) < 0
    assert abs(min_gap(
        elements(fill=False), (-30.0, -20.0))
        - 6.987954562051717) < 1e-9
    # 宽描边 4 东舌外移至 -15.5 处 gap
    # 仍 0.5；零宽 solid 仍成扇区（胶囊
    # +扇区二元素），东舌 1.5、圆心负
    # gap。
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0))
               - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-30.0, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] \
        == ["Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, -20.0)) < 0
    # 旋转 90°：弧圆心转 (20,-30)，北/
    # 东端帽与胶囊顶舌精确 0.5，圆心负
    # gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert min_gap(els, (20.0, -30.0)) < 0
    # 文件解析：anchor oval + SW 偏移
    # gr_arc fill solid 描边零 unknown，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start -2 -2) '
        '(mid -2.2929 -2.7071) (end -3 -3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan


def test_xg_annulus_custom_anchor_oval_gr_circle_offset_fill_solid_gap():
    # Round XG：check3 anchor oval 与
    # gr_circle fill solid 偏移舌形 gap。
    # 几何 sound pin 锁定（XF 为同锚
    # gr_rect fill solid 面、WQ 为同锚
    # gr_circle fill none 面）：横胶囊
    # 30x10 + SW 偏移圆盘 center
    # (-21.5,-11.5) r5 描边宽 2 fill
    # solid（实心外缘 r6，包围盒同 XF
    # 矩块 -27.5..-15.5/-17.5..-5.5），盘
    # 南/西舌尖精确 0.5、盘心负 gap
    # （fill none 环心舌 2.0 对照证实
    # 心）、胶囊顶/西端帽舌 0.5；宽描边
    # 4 南舌外移、零宽 solid 仍成盘，旋
    # 转 90° 随转。元素 type/盘心/半径/
    # 包围盒逐项断言，文件解析零
    # unknown，二元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(-21.5 / mil,
                               -11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 内存路径元素数精确断言（YL，
    # Discovery DeepSeek 席 minor）：
    # 胶囊锚多边形 1 + 圆盘 1。
    assert len(els) == 2
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(els[1].center[0] + 21.5) < 1e-9
    assert abs(els[1].center[1] + 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, -11.5)) < 0
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle '
        '(center -2.15 -1.15) '
        '(end -1.65 -1.15) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xf_annulus_custom_anchor_oval_gr_rect_offset_fill_solid_gap():
    # Round XF：check3 anchor oval 与
    # gr_rect fill solid 偏移舌形 gap。几
    # 何 sound pin 锁定（XC 为锚 oval
    # gr_poly 面、VQ 为同锚 gr_rect fill
    # none 面）：横胶囊 30x10 + SW 偏移
    # 矩 (-26.5,-16.5)..(-16.5,-6.5) 描边
    # 宽 2 fill solid（实心外廓
    # -27.5..-15.5/-17.5..-5.5），块南/西
    # 舌尖精确 0.5、块心负 gap（fill
    # none 腔心舌 2.0 对照证实心）、胶囊
    # 顶/西端帽舌 0.5；宽描边 4 南舌外
    # 移、零宽 solid 仍成块，旋转 90°
    # 随转。元素 type/包围盒逐项断言，
    # 文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((-26.5, -16.5),
                               (-16.5, -6.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) + 27.5) < 1e-9
    assert abs(max(xs) + 15.5) < 1e-9
    assert abs(min(ys) + 17.5) < 1e-9
    assert abs(max(ys) + 5.5) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, -11.5)) < 0
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect '
        '(start -2.65 -1.65) '
        '(end -1.65 -0.65) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xh_annulus_custom_anchor_circle_gr_rect_offset_fill_solid_gap():
    # Round XH：check3 anchor circle 与
    # gr_rect fill solid 偏移舌形 gap。
    # 几何 sound pin 锁定（XF 为锚 oval
    # 同矩块面、VE 为同锚 gr_rect fill
    # none 面）：锚圆 r5（pad 30x10 短边
    # 半宽）+ SW 偏移矩
    # (-26.5,-16.5)..(-16.5,-6.5) 描边
    # 宽 2 fill solid。硬编码坐标推导
    # （XG 交叉残留）：矩块中心
    # (-21.5,-11.5)、半宽 5+描边半宽 1
    # => 实心外廓 -27.5..-15.5/
    # -17.5..-5.5；舌探针圆 r2，圆心距
    # 外廓面 2.5 => gap 精确 0.5（南舌
    # (-21.5,-20) 距南面 -17.5 为 2.5、
    # 西舌 (-30,-11.5) 距西面 -27.5 为
    # 2.5）；锚圆顶舌 (0,7.5) 距圆心
    # 7.5、锚半径 5、探针半径 2 =>
    # 0.5，西舌 (-7.5,0) 同理（区别于
    # oval 西端帽舌 (-17.5,0)）；块心负
    # gap（fill none 腔心舌 2.0 对照证
    # 实心）；宽描边 4 外廓外移 1、南舌
    # 圆心下移 1 仍 0.5；零宽 solid 仍
    # 成块、南舌 gap 1.5；旋转 90° 矩
    # 块随转、锚圆旋转不变顶舌仍 0.5。
    # 元素 type/锚圆心半径/包围盒逐项
    # 断言，文件解析零 unknown，二元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((-26.5, -16.5),
                               (-16.5, -6.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].hole_radius == 0.0
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) + 27.5) < 1e-9
    assert abs(max(xs) + 15.5) < 1e-9
    assert abs(min(ys) + 17.5) < 1e-9
    assert abs(max(ys) + 5.5) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, -11.5)) < 0
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_rect '
        '(start -2.65 -1.65) '
        '(end -1.65 -0.65) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xi_annulus_custom_anchor_circle_gr_poly_ne_offset_fill_solid_gap():
    # Round XI：check3 anchor circle 与
    # gr_poly fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（XB 为同
    # 锚 SW 偏移面，本轮 NE 镜像面防方向
    # 符号漂移）：锚圆短边半径 5 + NE 偏
    # 移方块 gr_poly 四点
    # (16.5,6.5)..(26.5,16.5) 描边宽 2
    # fill solid。硬编码坐标推导：块中心
    # (21.5,11.5)、半宽 5+描边半宽 1
    # => 实心外廓 15.5..27.5/5.5..17.5，
    # 舌探针半径 2：北舌心 (21.5,20)
    # 距外廓北边 17.5 为 2.5、减探针半
    # 径 2 得 gap 0.5；东舌心 (30,11.5)
    # 距东边 27.5 同理 0.5；锚圆底舌心
    # (0,-7.5) 距锚圆 r5 为 2.5-2=0.5；
    # 块心实心负 gap（fill none 腔心舌
    # 2.0 对照）；宽描边 4 北舌外移、零
    # 宽 solid 仍成块，旋转 90° 块随转至
    # NW。元素 type 有序断言，文件解析
    # 零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((16.5, 6.5),
                         (26.5, 6.5),
                         (26.5, 16.5),
                         (16.5, 16.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：块随转至 NW，西舌 0.5、
    # 块心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    # 文件解析：anchor circle + NE 偏移
    # gr_poly fill solid 描边零 unknown，
    # 十元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_poly (pts '
        '(xy 1.65 0.65) (xy 2.65 0.65) '
        '(xy 2.65 1.65) (xy 1.65 1.65)) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 10


def test_xj_annulus_custom_anchor_oval_gr_poly_ne_offset_fill_solid_gap():
    # Round XJ：check3 anchor oval 与
    # gr_poly fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（XC 为同
    # 锚 SW 偏移面、XI 为锚 circle NE
    # 面，本轮 NE 镜像面防方向符号漂
    # 移）：横胶囊 30x10（段 x-10..10
    # 半径 5）+ NE 偏移方块 gr_poly 四
    # 点 (16.5,6.5)..(26.5,16.5) 描边宽
    # 2 fill solid。硬编码坐标推导：块
    # 中心 (21.5,11.5)、半宽 5+描边半
    # 宽 1 => 实心外廓 15.5..27.5/
    # 5.5..17.5，舌探针半径 2：北舌心
    # (21.5,20) 距北边 17.5 为 2.5-2=
    # 0.5；东舌心 (30,11.5) 距东边
    # 27.5 同理 0.5；胶囊底舌心
    # (0,-7.5)、西端帽舌心 (-17.5,0)
    # 同理 0.5；块心实心负 gap（fill
    # none 腔心舌 2.0 对照）；宽描边 4
    # 北舌外移、零宽 solid 仍成块，旋
    # 转 90° 块随转至 NW。元素 type
    # 有序断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((16.5, 6.5),
                         (26.5, 6.5),
                         (26.5, 16.5),
                         (16.5, 16.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：块随转至 NW，西舌 0.5、
    # 块心负 gap，胶囊竖置顶舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NE 偏移
    # gr_poly fill solid 描边零 unknown，
    # 十元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts '
        '(xy 1.65 0.65) (xy 2.65 0.65) '
        '(xy 2.65 1.65) (xy 1.65 1.65)) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 10


def test_xk_annulus_custom_anchor_oval_gr_rect_ne_offset_fill_solid_gap():
    # Round XK：check3 anchor oval 与
    # gr_rect fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（XF 为同
    # 锚 SW 偏移面、XJ 为同锚 gr_poly
    # NE 面，本轮 NE 镜像防方向符号漂
    # 移）：横胶囊 30x10（段 x-10..10
    # 半径 5）+ NE 偏移矩
    # (16.5,6.5)..(26.5,16.5) 描边宽 2
    # fill solid。硬编码坐标推导：块中
    # 心 (21.5,11.5)、半宽 5+描边半宽
    # 1 => 实心外廓 15.5..27.5/
    # 5.5..17.5，舌探针半径 2：北舌心
    # (21.5,20) 距北边 17.5 为 2.5-2=
    # 0.5；东舌心 (30,11.5) 距东边
    # 27.5 同理 0.5；胶囊底舌心
    # (0,-7.5)、西端帽舌心 (-17.5,0)
    # 同理 0.5；块心实心负 gap（fill
    # none 腔心舌 2.0 对照）；宽描边 4
    # 北舌外移、零宽 solid 仍成块，旋
    # 转 90° 块随转至 NW。元素 type/
    # 包围盒逐项断言，文件解析零
    # unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((16.5, 6.5),
                               (26.5, 16.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 15.5) < 1e-9
    assert abs(max(xs) - 27.5) < 1e-9
    assert abs(min(ys) - 5.5) < 1e-9
    assert abs(max(ys) - 17.5) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：块随转至 NW，西舌 0.5、
    # 块心负 gap，胶囊竖置顶舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NE 偏移
    # gr_rect fill solid 描边零 unknown，
    # 二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect '
        '(start 1.65 0.65) '
        '(end 2.65 1.65) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xl_annulus_custom_anchor_circle_gr_rect_ne_offset_fill_solid_gap():
    # Round XL：check3 anchor circle 与
    # gr_rect fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（XH 为同
    # 锚同图元 SW 面、XI 为同锚 gr_poly
    # NE 面、XK 为 oval 锚同图元 NE
    # 面，本轮 NE 镜像防方向符号漂移）：
    # 锚圆短边半径 5 + NE 偏移矩
    # (16.5,6.5)..(26.5,16.5) 描边宽 2
    # fill solid。硬编码坐标推导：块中
    # 心 (21.5,11.5)、半宽 5+描边半宽
    # 1 => 实心外廓 15.5..27.5/
    # 5.5..17.5，舌探针半径 2：北舌心
    # (21.5,20) 距北边 17.5 为 2.5-2=
    # 0.5；东舌心 (30,11.5) 距东边
    # 27.5 同理 0.5；锚圆底舌心
    # (0,-7.5)、西舌心 (-7.5,0) 距锚圆
    # r5 同理 0.5；块心实心负 gap
    # （fill none 腔心舌 2.0 对照）；宽
    # 描边 4 北舌外移、零宽 solid 仍成
    # 块，旋转 90° 块随转至 NW、锚圆
    # 不变。元素 type/圆心半径/包围盒
    # 逐项断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((16.5, 6.5),
                               (26.5, 16.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 15.5) < 1e-9
    assert abs(max(xs) - 27.5) < 1e-9
    assert abs(min(ys) - 5.5) < 1e-9
    assert abs(max(ys) - 17.5) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：块随转至 NW，西舌 0.5、
    # 块心负 gap，锚圆不变底舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NE 偏移
    # gr_rect fill solid 描边零 unknown，
    # 二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_rect '
        '(start 1.65 0.65) '
        '(end 2.65 1.65) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xm_annulus_custom_anchor_oval_gr_circle_ne_offset_fill_solid_gap():
    # Round XM：check3 anchor oval 与
    # gr_circle fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（XG 为同
    # 锚同图元 SW 面、XK 为同锚 gr_rect
    # NE 面，本轮 NE 镜像防方向符号漂
    # 移）：横胶囊 30x10 + NE 偏移圆盘
    # center (21.5,11.5) r5 描边宽 2
    # fill solid。硬编码坐标推导：实心
    # 外缘 r5+描边半宽 1=6，舌探针半径
    # 2：北舌心 (21.5,20) 距盘顶 17.5
    # 为 2.5-2=0.5；东舌心 (30,11.5)
    # 距盘东缘 27.5 同理 0.5；胶囊底舌
    # 心 (0,-7.5) 距胶囊底 -5 同理
    # 0.5；西端帽舌心 (-17.5,0) 距端帽
    # -15 同理 0.5；盘心实心负 gap
    # （fill none 环心舌 2.0 对照）；宽
    # 描边 4 北舌外移、零宽 solid 仍成
    # 盘 r5，旋转 90° 盘随转至 NW、胶
    # 囊转竖。元素 type/盘心/半径/包围
    # 盒逐项断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(els[1].center[0] - 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：盘随转至 NW，西舌 0.5、
    # 盘心负 gap，胶囊转竖顶舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NE 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle '
        '(center 2.15 1.15) '
        '(end 2.65 1.15) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xn_annulus_custom_anchor_circle_gr_circle_ne_offset_fill_solid_gap():
    # Round XN：check3 anchor circle 与
    # gr_circle fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（VD 为同
    # 锚同图元 fill none 面、XM 为 oval
    # 锚同图元 NE 面、XL 为同锚 gr_rect
    # NE 面，本轮 NE 镜像防方向符号漂
    # 移）：锚圆短边半径 5 + NE 偏移圆
    # 盘 center (21.5,11.5) r5 描边宽 2
    # fill solid。硬编码坐标推导：实心
    # 外缘 r5+描边半宽 1=6，舌探针半径
    # 2：北舌心 (21.5,20) 距盘顶 17.5
    # 为 2.5-2=0.5；东舌心 (30,11.5)
    # 距盘东缘 27.5 同理 0.5；锚圆底舌
    # 心 (0,-7.5)、西舌心 (-7.5,0) 距锚
    # 圆 r5 同理 0.5；盘心实心负 gap
    # （fill none 环心舌 2.0 对照）；宽
    # 描边 4 北舌外移、零宽 solid 仍成
    # 盘 r5，旋转 90° 盘随转至 NW、锚
    # 圆不变。元素 type/圆心半径/包围
    # 盒逐项断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].hole_radius == 0.0
    assert abs(els[1].center[0] - 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：盘随转至 NW，西舌 0.5、
    # 盘心负 gap，锚圆不变底舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NE 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_circle '
        '(center 2.15 1.15) '
        '(end 2.65 1.15) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xo_annulus_custom_anchor_rect_gr_circle_ne_offset_fill_solid_gap():
    # Round XO：check3 anchor rect 与
    # gr_circle fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（WY 为同
    # 锚同图元 SW 面、XN 为 circle 锚同
    # 图元 NE 面、XK 为 oval 锚 gr_rect
    # NE 面，本轮 NE 镜像防方向符号漂
    # 移）：矩锚 30x10（x-15..15/y-5..5）
    # + NE 偏移圆盘 center (21.5,11.5)
    # r5 描边宽 2 fill solid。硬编码坐标
    # 推导：实心外缘 r5+描边半宽 1=6，
    # 舌探针半径 2：盘北舌心 (21.5,20)
    # 距盘顶 17.5 为 2.5-2=0.5；盘东舌
    # 心 (30,11.5) 距盘东缘 27.5 同理
    # 0.5；矩底舌心 (0,-7.5)、矩西舌心
    # (-17.5,0) 距矩边同理 0.5；盘心实
    # 心负 gap（fill none 环心舌 2.0 对
    # 照）；宽描边 4 盘北舌外移、零宽
    # solid 仍成盘 r5，旋转 90° 矩转竖
    # 盘随转至 NW。元素 type/盘心半径/
    # 矩外廓极值逐项断言，文件解析零
    # unknown 二元素。舌探针为异网
    # （VCC）半径 2 圆对 GND 铜的最小
    # gap（XO 交叉残留注释）：负值即
    # 探针圆与铜重叠（实心证据），正
    # 值 0.5 为舌尖到铜边净距。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(els[1].center[0] - 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：矩长轴转竖、盘随转至
    # NW，西舌 0.5、盘心负 gap，矩底
    # 舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + NE 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_circle '
        '(center 2.15 1.15) '
        '(end 2.65 1.15) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2

def test_xp_annulus_custom_anchor_rect_gr_arc_ne_offset_fill_solid_gap():
    # Round XP：check3 anchor rect 与
    # gr_arc fill solid NE 偏移舌形 gap。
    # 几何 sound pin 锁定（WZ 为同锚同图
    # 元 SW 面、XO 为同锚 gr_circle NE
    # 面，本轮 NE 镜像防方向符号漂移）：
    # 矩锚 30x10（x-15..15/y-5..5）+ NE
    # 偏移四分之一弧 center (30,20) r10
    # 描边宽 2，实心扇区填腔（扇区在圆
    # 心 NW 象限）。硬编码坐标推导：端帽
    # 半径 1、舌探针半径 2，西端帽舌心
    # (16.5,20) 距帽心 (20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (30,33.5) 同理 0.5；对角外壁舌心
    # 圆心 + (-13.5,+13.5)/sqrt2 距外缘
    # r11 为 13.5-11-2=0.5；锚西/南舌
    # 心 (-17.5,0)/(0,-7.5) 距矩边 0.5；
    # 圆心与扇区内舌负 gap（实心证据）。
    # 舌探针为异网（VCC）圆对 GND 铜
    # 最小 gap（XO 交叉残留注释口径）。
    # 宽描边 4 西舌外移、零宽 solid 仍成
    # 扇区，旋转 90° 矩转竖弧随转至 NW。
    # 元素 type/端帽/矩外廓逐项断言，文
    # 件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, 20.0),
                         (30.0 - diag, 20.0 + diag),
                         (30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, 20.0), (30.0, 30.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 圆心实心负 gap；扇区内舌负 gap。
    assert min_gap(els, (30.0, 20.0)) < 0
    assert min_gap(els, (23.0, 27.0)) < 0
    # 宽描边 4 西舌外移至 15.5 处 gap 仍
    # 0.5、圆心负 gap；零宽 solid 仍成扇
    # 区，西舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (15.5, 20.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (30.0, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (30.0, 20.0)) < 0
    # 旋转 90°：矩长轴转竖、弧圆心转
    # (-20,30)，南/西端帽与锚顶/侧舌精
    # 确 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-20.0, 30.0)) < 0
    # 文件解析：anchor rect 横长 + NE 偏
    # 移 gr_arc fill solid 描边零
    # unknown，锚点+端帽+扇区多元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc (start 2 2) '
        '(mid 2.2929 2.7071) (end 3 3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2



def test_xq_annulus_custom_anchor_circle_gr_arc_ne_offset_fill_solid_gap():
    # Round XQ：check3 anchor circle 与
    # gr_arc fill solid NE 偏移舌形 gap。
    # 几何 sound pin 锁定（XD 为同锚同图
    # 元 SW 面、XP 为 rect 锚同图元 NE
    # 面，本轮 NE 镜像防方向符号漂移）：
    # 锚圆短边半径 5 + NE 偏移四分之一
    # 弧 center (30,20) r10 描边宽 2，
    # 实心扇区填腔（扇区在圆心 NW 象
    # 限）。硬编码坐标推导：端帽半径
    # 1、舌探针半径 2，西端帽舌心
    # (16.5,20) 距帽心 (20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (30,33.5) 同理 0.5；对角外壁舌心
    # 圆心 + (-13.5,+13.5)/sqrt2 距外缘
    # r11 为 13.5-11-2=0.5；锚圆底/西
    # 舌心 (0,-7.5)/(-7.5,0) 距锚圆边
    # 0.5；圆心与扇区内舌负 gap（实心
    # 证据，fill none 腔舌约 6.988 对
    # 照）。舌探针为异网（VCC）半径 2
    # 圆对 GND 铜最小 gap。宽描边 4 西
    # 舌外移、零宽 solid 仍成扇区，旋转
    # 90° 弧随转至 NW。元素 type/端帽/
    # 锚圆逐项断言，文件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, 20.0),
                         (30.0 - diag,
                          20.0 + diag),
                         (30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__
            for el in els[:3]] == [
        "Circle", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, 20.0),
                    (30.0, 30.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    # 圆心实心负 gap（fill none 腔舌约
    # 6.988 对照）；扇区内舌负 gap。
    assert min_gap(els, (30.0, 20.0)) < 0
    assert min_gap(els, (23.0, 27.0)) < 0
    assert abs(min_gap(
        elements(fill=False), (30.0, 20.0))
        - 6.987954562051717) < 1e-9
    # 宽描边 4 西舌外移至 15.5 处 gap
    # 仍 0.5；零宽 solid 仍成扇区（锚圆
    # +扇区二元素），西舌 1.5、圆心负
    # gap。
    assert abs(min_gap(elements(width=4.0),
                       (15.5, 20.0))
               - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (30.0, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] \
        == ["Circle", "Polygon"]
    assert abs(min_gap(els0, (16.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (30.0, 20.0)) < 0
    # 旋转 90°：弧圆心转 (-20,30)，南/
    # 西端帽与锚圆顶舌精确 0.5，圆心负
    # gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-20.0, 30.0)) < 0
    # 文件解析：anchor circle + NE 偏移
    # gr_arc fill solid 描边零 unknown，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_arc (start 2 2) '
        '(mid 2.2929 2.7071) (end 3 3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2


def test_xr_annulus_custom_anchor_oval_gr_arc_ne_offset_fill_solid_gap():
    # Round XR：check3 anchor oval 与
    # gr_arc fill solid NE 偏移舌形 gap。
    # 几何 sound pin 锁定（XE 为同锚同图
    # 元 SW 面、XQ 为 circle 锚同图元 NE
    # 面，本轮 NE 镜像防方向符号漂移）：
    # 横胶囊 30x10 + NE 偏移四分之一弧
    # center (30,20) r10 描边宽 2，实心
    # 扇区填腔（扇区在圆心 NW 象限）。
    # 硬编码坐标推导：端帽半径 1、舌探
    # 针半径 2，西端帽舌心 (16.5,20) 距
    # 帽心 (20,20) 为 3.5-1-2=0.5；北端
    # 帽舌心 (30,33.5) 同理 0.5；对角外
    # 壁舌心圆心 + (-13.5,+13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；胶囊
    # 底/西舌心 (0,-7.5)/(-17.5,0) 距胶
    # 囊边 0.5；圆心与扇区内舌负 gap
    # （实心证据，fill none 腔舌约
    # 6.988 对照）。舌探针为异网（VCC）
    # 半径 2 圆对 GND 铜最小 gap。宽描
    # 边 4 西舌外移、零宽 solid 仍成扇
    # 区，旋转 90° 弧随转至 NW。元素
    # type/端帽/胶囊包围盒逐项断言，文
    # 件解析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, 20.0),
                         (30.0 - diag,
                          20.0 + diag),
                         (30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__
            for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, 20.0),
                    (30.0, 30.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    # 圆心实心负 gap（fill none 腔舌约
    # 6.988 对照）；扇区内舌负 gap。
    assert min_gap(els, (30.0, 20.0)) < 0
    assert min_gap(els, (23.0, 27.0)) < 0
    assert abs(min_gap(
        elements(fill=False), (30.0, 20.0))
        - 6.987954562051717) < 1e-9
    # 宽描边 4 西舌外移至 15.5 处 gap
    # 仍 0.5；零宽 solid 仍成扇区（胶囊
    # +扇区二元素），西舌 1.5、圆心负
    # gap。
    assert abs(min_gap(elements(width=4.0),
                       (15.5, 20.0))
               - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (30.0, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] \
        == ["Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (30.0, 20.0)) < 0
    # 旋转 90°：弧圆心转 (-20,30)，南/
    # 西端帽与胶囊顶舌精确 0.5，圆心负
    # gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-20.0, 30.0)) < 0
    # 文件解析：anchor oval + NE 偏移
    # gr_arc fill solid 描边零 unknown，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start 2 2) '
        '(mid 2.2929 2.7071) (end 3 3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan


def test_xs_annulus_custom_anchor_rect_gr_poly_ne_offset_fill_solid_gap():
    # Round XS：check3 anchor rect 与
    # gr_poly fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（XA 为同
    # 锚同图元 SW 偏移面、XI 为 circle
    # 锚同图元 NE 面，本轮 NE 镜像防方
    # 向符号漂移）：矩锚 30x10 + NE 偏
    # 移方块 gr_poly 四点
    # (16.5,6.5)..(26.5,16.5) 描边宽 2
    # fill solid。gap 公式/容差注释
    # （XR 交叉残留）：舌探针为异网
    # （VCC）半径 2 圆，min_gap =
    # min_el _distance(el, 舌圆)，即铜
    # 外廓到舌心距离减舌半径 2；舌心
    # 置于距外廓 2.5 处得 gap 0.5，负
    # gap 为舌圆与实心铜重叠（实心证
    # 据）。坐标均为 .5 精确二进制分数、
    # 距离为轴向差，浮点误差远小于容
    # 差 1e-9，断言按精确值核不放宽。
    # 硬编码推导：块中心 (21.5,11.5)、
    # 半宽 5+描边半宽 1 => 实心外廓
    # 15.5..27.5/5.5..17.5；北舌心
    # (21.5,20) 距北边 17.5 为 2.5-2
    # =0.5，东舌心 (30,11.5) 距东边
    # 27.5 同理；矩锚底/西舌心
    # (0,-7.5)/(-17.5,0) 距锚边
    # (y=-5/x=-15) 为 2.5-2=0.5；块心
    # 负 gap（fill none 腔心舌 2.0 对
    # 照）；宽描边 4 北舌外移、零宽
    # solid 仍成块，旋转 90° 块随转至
    # NW、矩锚转 10x30。元素 type 有
    # 序断言，文件解析零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((16.5, 6.5),
                         (26.5, 6.5),
                         (26.5, 16.5),
                         (16.5, 16.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] \
        == ["Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：块随转至 NW，西舌 0.5、
    # 块心负 gap；矩锚转 10x30，南舌
    # (0,-17.5) 距锚边 y=-15 为 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + NE 偏移
    # gr_poly fill solid 描边零 unknown，
    # 十元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_poly (pts '
        '(xy 1.65 0.65) (xy 2.65 0.65) '
        '(xy 2.65 1.65) (xy 1.65 1.65)) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 10

def test_xt_annulus_custom_anchor_rect_gr_rect_ne_offset_fill_solid_gap():
    # Round XT：check3 anchor rect 与
    # gr_rect fill solid NE 偏移舌形
    # gap。几何 sound pin 锁定（WX 为
    # 同锚同图元 SW 偏移面、XL 为
    # circle 锚同图元 NE 面、XS 为同
    # 锚 gr_poly NE 面，本轮 NE 镜像防
    # 方向符号漂移）：矩锚 30x10 + NE
    # 偏移矩 (16.5,6.5)..(26.5,16.5)
    # 描边宽 2 fill solid。gap 公式/容
    # 差注释（XR 交叉残留）：舌探针为
    # 异网（VCC）半径 2 圆，min_gap =
    # min_el _distance(el, 舌圆)，即铜
    # 外廓到舌心距离减舌半径 2；舌心
    # 置于距外廓 2.5 处得 gap 0.5，负
    # gap 为舌圆与实心铜重叠（实心证
    # 据）。坐标均为 .5 精确二进制分数、
    # 距离为轴向差，浮点误差远小于容
    # 差 1e-9，断言按精确值核不放宽。
    # 硬编码推导：块中心 (21.5,11.5)、
    # 半宽 5+描边半宽 1 => 实心外廓
    # 15.5..27.5/5.5..17.5；北舌心
    # (21.5,20) 距北边 17.5 为 2.5-2
    # =0.5，东舌心 (30,11.5) 距东边
    # 27.5 同理；矩锚底/西舌心
    # (0,-7.5)/(-17.5,0) 距锚边
    # (y=-5/x=-15) 为 2.5-2=0.5；块心
    # 负 gap（fill none 腔心舌 2.0 对
    # 照）；宽描边 4 北舌外移、零宽
    # solid 仍成块，旋转 90° 块随转至
    # NW、矩锚转 10x30。元素 type 有
    # 序/锚包围盒逐项断言，文件解析
    # 零 unknown。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((16.5, 6.5),
                               (26.5, 16.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 15.5) < 1e-9
    assert abs(max(xs) - 27.5) < 1e-9
    assert abs(min(ys) - 5.5) < 1e-9
    assert abs(max(ys) - 17.5) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, 11.5)) < 0
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] \
        == ["Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, 11.5)) < 0
    # 旋转 90°：块随转至 NW，西舌 0.5、
    # 块心负 gap；矩锚转 10x30，南舌
    # (0,-17.5) 距锚边 y=-15 为 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + NE 偏移
    # gr_rect fill solid 描边零 unknown，
    # 二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_rect '
        '(start 1.65 0.65) '
        '(end 2.65 1.65) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_xu_annulus_custom_anchor_oval_gr_line_ne_offset_gap():
    # Round XU：check3 anchor oval 与
    # gr_line NE 偏移舌形 gap。几何
    # sound pin 锁定（WR 为同锚同图元
    # SW 偏移面，本轮 NE 镜像防方向符
    # 号漂移）：横长胶囊 30x10（段
    # x-10..10 半径 5）+ NE 偏移水平
    # 描边线段 (5,12.5)-(25,12.5) 宽
    # 2（矩 x5..25/y11.5..13.5、两端
    # 帽 r1）。gap 公式/容差同 XT：舌
    # 探针异网半径 2 圆，min_gap 为铜
    # 外廓到舌心距离减 2，舌心距外廓
    # 2.5 得 0.5，坐标 .5 精确分数、
    # 容差 1e-9。线顶/线底/左端帽/右
    # 端帽/对角舌尖与胶囊右端帽/顶/左
    # 端帽舌尖精确 0.5，线心交叠舌负
    # gap；宽描边 4 外扩、零宽只剩胶
    # 囊、旋转 90° 线转竖至 NW。元素
    # type/端帽心半径/矩外廓/胶囊外廓
    # 极值逐项断言，文件解析零 unknown
    # 四元素。check3_mod 为文件头显式
    # 模块导入（XT 交叉残留明示）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(5.0 / mil, 12.5 / mil),
             kicad.Point(25.0 / mil, 12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) - 5.0) < 1e-9
    assert abs(max(rxs) - 25.0) < 1e-9
    assert abs(min(rys) - 11.5) < 1e-9
    assert abs(max(rys) - 13.5) < 1e-9
    assert els[2].center == (5.0, 12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (25.0, 12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (15.0, 16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (1.5, 12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (28.5, 12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 12.5 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (15.0, 12.5)) < 0
    # 宽描边 4 外扩（矩 y10.5..14.5、
    # 端帽 r2）；零宽只剩胶囊。
    els = elements(width=4.0)
    assert abs(min_gap(els, (15.0, 17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (29.5, 12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：胶囊长轴转竖、线转竖
    # x=-12.5/y5..25，线左/线右/顶端
    # 帽与胶囊顶/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-16.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-9.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, 28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval 横长 + NE
    # 偏移 gr_line 描边零 unknown、四
    # 元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_line (start 0.5 1.25) '
        '(end 2.5 1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_xv_annulus_custom_anchor_rect_gr_line_ne_offset_gap():
    # Round XV：check3 anchor rect 与
    # gr_line NE 偏移舌形 gap。几何
    # sound pin 锁定（XU 为 oval 锚同
    # 图元 NE 面，本轮 rect 锚防锚形
    # 漂移）：矩锚 30x10（x-15..15/
    # y-5..5）+ NE 偏移水平描边线段
    # (5,12.5)-(25,12.5) 宽 2（矩
    # x5..25/y11.5..13.5、两端帽
    # r1）。gap 公式/容差同 XT：舌探
    # 针异网半径 2 圆，min_gap 为铜外
    # 廓到舌心距离减 2，舌心距外廓
    # 2.5 得 0.5，坐标 .5 精确分数、
    # 容差 1e-9。线顶/线底/左端帽/右
    # 端帽/对角舌尖与矩顶/底/左/右/
    # 角对角舌尖精确 0.5，线心交叠舌
    # 负 gap；宽描边 4 外扩、零宽只
    # 剩矩锚、旋转 90° 线转竖至 NW。
    # 元素 type/端帽心半径/矩外廓逐项
    # 断言，文件解析零 unknown 四元
    # 素。check3_mod 为文件头显式模块
    # 导入（XT 交叉残留明示）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(5.0 / mil, 12.5 / mil),
             kicad.Point(25.0 / mil, 12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) - 5.0) < 1e-9
    assert abs(max(rxs) - 25.0) < 1e-9
    assert abs(min(rys) - 11.5) < 1e-9
    assert abs(max(rys) - 13.5) < 1e-9
    assert els[2].center == (5.0, 12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (25.0, 12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (15.0, 16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (1.5, 12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (28.5, 12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 12.5 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    corner = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (15.0 + corner, 5.0 + corner))
        - 0.5) < 1e-9
    assert min_gap(els, (15.0, 12.5)) < 0
    # 宽描边 4 外扩（矩 y10.5..14.5、
    # 端帽 r2）；零宽只剩矩锚。
    els = elements(width=4.0)
    assert abs(min_gap(els, (15.0, 17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (29.5, 12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：矩锚长轴转竖、线转竖
    # x=-12.5/y5..25，线左/线右/顶端
    # 帽与矩顶/底/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-16.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-9.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, 28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor rect + NE 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_line (start 0.5 1.25) '
        '(end 2.5 1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_xw_annulus_custom_anchor_circle_gr_line_ne_offset_gap():
    # Round XW：check3 anchor circle 与
    # gr_line NE 偏移舌形 gap。几何
    # sound pin 锁定（XV 为 rect 锚、
    # XU 为 oval 锚同图元 NE 面，本轮
    # circle 锚防锚形漂移）：锚圆短边
    # 半径 5 + NE 偏移水平描边线段
    # (5,12.5)-(25,12.5) 宽 2（矩
    # x5..25/y11.5..13.5、两端帽
    # r1）。gap 公式/容差同 XT：舌探
    # 针异网半径 2 圆，min_gap 为铜外
    # 廓到舌心距离减 2，舌心距外廓
    # 2.5 得 0.5，坐标 .5 精确分数、
    # 容差 1e-9。线顶/线底/左端帽/右
    # 端帽/对角舌尖与锚圆顶/底/左/右/
    # 对角舌尖精确 0.5，线心交叠舌负
    # gap；宽描边 4 外扩、零宽只剩锚
    # 圆、旋转 90° 线转竖至 NW、锚圆
    # 不变。元素 type/圆心半径/端帽心
    # 半径/矩外廓逐项断言，文件解析零
    # unknown 四元素。check3_mod 为文
    # 件头显式模块导入（XT 交叉残留明
    # 示）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(5.0 / mil, 12.5 / mil),
             kicad.Point(25.0 / mil, 12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) - 5.0) < 1e-9
    assert abs(max(rxs) - 25.0) < 1e-9
    assert abs(min(rys) - 11.5) < 1e-9
    assert abs(max(rys) - 13.5) < 1e-9
    assert els[2].center == (5.0, 12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (25.0, 12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (15.0, 16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (1.5, 12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (28.5, 12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, 12.5 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    corner = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (corner, corner)) - 0.5) < 1e-9
    assert min_gap(els, (15.0, 12.5)) < 0
    # 宽描边 4 外扩（矩 y10.5..14.5、
    # 端帽 r2）；零宽只剩锚圆。
    els = elements(width=4.0)
    assert abs(min_gap(els, (15.0, 17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, 8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (29.5, 12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Circle"]
    # 旋转 90°：线转竖 x=-12.5/y5..25，
    # 线左/线右/顶端帽与锚圆顶/底/侧
    # 舌精确 0.5，锚圆不变。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-16.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-9.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, 28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor circle + NE 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_line (start 0.5 1.25) '
        '(end 2.5 1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_xx_annulus_custom_anchor_circle_gr_line_se_offset_gap():
    # Round XX：check3 anchor circle 与
    # gr_line SE 偏移舌形 gap。几何
    # sound pin 锁定（XW 为同锚同图元
    # NE 面，本轮 SE 镜像防方向漂移）：
    # 锚圆短边半径 5 + SE 偏移水平描
    # 边线段 (5,-12.5)-(25,-12.5) 宽 2
    # （矩 x5..25/y-13.5..-11.5、两端
    # 帽 r1）。gap 公式/容差同 XT：舌
    # 探针异网半径 2 圆，min_gap 为铜
    # 外廓到舌心距离减 2，舌心距外廓
    # 2.5 得 0.5，坐标 .5 精确分数、容
    # 差 1e-9。线顶/线底/左端帽/右端
    # 帽/对角舌尖与锚圆顶/底/左/右/对
    # 角舌尖精确 0.5，线心交叠舌负
    # gap；宽描边 4 外扩、零宽只剩锚
    # 圆、旋转 90° 线转竖至 NE、锚圆
    # 不变。元素 type/圆心半径/端帽心
    # 半径/矩外廓逐项断言，文件解析零
    # unknown 四元素。check3_mod 为文
    # 件头显式模块导入（XT 交叉残留明
    # 示）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(5.0 / mil, -12.5 / mil),
             kicad.Point(25.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) - 5.0) < 1e-9
    assert abs(max(rxs) - 25.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (5.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (25.0, -12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (1.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (28.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    corner = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (corner, -corner)) - 0.5) < 1e-9
    assert min_gap(els, (15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）；零宽只剩锚圆。
    els = elements(width=4.0)
    assert abs(min_gap(els, (15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Circle"]
    # 旋转 90°：线转竖 x=12.5/y5..25，
    # 线左/线右/顶端帽与锚圆顶/底/侧
    # 舌精确 0.5，锚圆不变。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (9.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (16.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, 28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor circle + SE 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_line (start 0.5 -1.25) '
        '(end 2.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_xy_annulus_custom_anchor_circle_gr_line_sw_offset_gap():
    # Round XY：check3 anchor circle 与
    # gr_line SW 偏移舌形 gap。几何
    # sound pin 锁定（XX 为同锚同图元
    # SE 面，本轮 SW 镜像防方向漂
    # 移）：锚圆短边半径 5 + SW 偏移
    # 水平描边线段 (-25,-12.5)-
    # (-5,-12.5) 宽 2（矩 x-25..-5/
    # y-13.5..-11.5、两端帽 r1）。gap
    # 公式/容差同 XT：舌探针异网半径
    # 2 圆，min_gap 为铜外廓到舌心距
    # 离减 2，舌心距外廓 2.5 得 0.5，
    # 坐标 .5 精确分数、容差 1e-9。线
    # 顶/线底/左端帽/右端帽/对角舌尖
    # 与锚圆顶/底/左/右/对角舌尖精确
    # 0.5，线心交叠舌负 gap；宽描边
    # 4 外扩、零宽只剩锚圆、旋转 90°
    # 线转竖至 SE、锚圆不变。元素
    # type/圆心半径/端帽心半径/矩外廓
    # 逐项断言，文件解析零 unknown 四
    # 元素。check3_mod 为文件头显式模
    # 块导入（XT 交叉残留明示）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, -12.5 / mil),
             kicad.Point(-5.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (-25.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, -12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (-15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    corner = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-corner, -corner)) - 0.5) < 1e-9
    assert min_gap(els, (-15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）；零宽只剩锚圆。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Circle"]
    # 旋转 90°：线转竖 x=12.5/y-25..-5，
    # 线左/线右/底端帽与锚圆顶/底/侧
    # 舌精确 0.5，锚圆不变。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor circle + SW 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_line (start -2.5 -1.25) '
        '(end -0.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_xz_annulus_custom_anchor_circle_gr_line_nw_offset_gap():
    # Round XZ：check3 anchor circle 与
    # gr_line NW 偏移舌形 gap。几何
    # sound pin 锁定（XY 为同锚同图元
    # SW 面，本轮 NW 镜像防方向漂
    # 移）：锚圆短边半径 5 + NW 偏移
    # 水平描边线段 (-25,12.5)-
    # (-5,12.5) 宽 2（矩 x-25..-5/
    # y11.5..13.5、两端帽 r1）。gap
    # 公式/容差同 XT：舌探针异网半径
    # 2 圆，min_gap 为铜外廓到舌心距
    # 离减 2，舌心距外廓 2.5 得 0.5，
    # 坐标 .5 精确分数、容差 1e-9。线
    # 顶/线底/左端帽/右端帽/对角舌尖
    # 与锚圆顶/底/左/右/对角舌尖精确
    # 0.5，线心交叠舌负 gap；宽描边
    # 4 外扩、零宽只剩锚圆、旋转 90°
    # 线转竖至 SW、锚圆不变。元素
    # type/圆心半径/端帽心半径/矩外廓
    # 逐项断言，文件解析零 unknown 四
    # 元素。check3_mod/cli/kicad 为文
    # 件头显式模块导入（XT/XZ 交叉残
    # 留明示，局部导入收敛）。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, 12.5 / mil),
             kicad.Point(-5.0 / mil, 12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    assert abs(els[0].center[0]) < 1e-9
    assert abs(els[0].center[1]) < 1e-9
    assert abs(els[0].radius - 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) - 11.5) < 1e-9
    assert abs(max(rys) - 13.5) < 1e-9
    assert els[2].center == (-25.0, 12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, 12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (-15.0, 16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, 9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, 12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, 12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, 12.5 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    corner = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-corner, corner)) - 0.5) < 1e-9
    # 线心舌精确 -2（舌心落线矩铜
    # 内恒返 -舌半径，ZB 探针核
    # 实收紧弱断言）。
    assert abs(min_gap(els, (-15.0, 12.5))
               + 2.0) < 1e-9
    # 宽描边 4 外扩（矩 y10.5..14.5、
    # 端帽 r2）；零宽只剩锚圆。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, 17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, 8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, 12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Circle"]
    # 旋转 90°：线转竖 x=-12.5/y-25..-5，
    # 线左/线右/底端帽与锚圆顶/底/侧
    # 舌精确 0.5，锚圆不变。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NW 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_line (start -2.5 1.25) '
        '(end -0.5 1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4

def test_ya_annulus_custom_anchor_oval_gr_line_nw_offset_gap():
    # Round YA：check3 anchor oval 与
    # gr_line NW 偏移舌形 gap。几何
    # sound pin 锁定（XU 为同锚同图元
    # NE 面、XZ 为 circle 锚 NW 面，
    # 本轮 oval 锚 NW 镜像防方向符号
    # 漂移）：横长胶囊 30x10（段
    # x-10..10 半径 5）+ NW 偏移水平
    # 描边线段 (-25,12.5)-(-5,12.5)
    # 宽 2（矩 x-25..-5/y11.5..13.5、
    # 两端帽 r1）。gap 公式/容差同
    # XT：舌探针异网半径 2 圆，
    # min_gap 为铜外廓到舌心距离减
    # 2，舌心距外廓 2.5 得 0.5，坐标
    # .5 精确分数、容差 1e-9。线顶/
    # 线底/左端帽/右端帽/对角舌尖与
    # 胶囊右端帽/顶/左端帽/底舌尖精
    # 确 0.5，线心交叠舌负 gap；宽
    # 描边 4 外扩、零宽只剩胶囊、旋
    # 转 90° 线转竖至 SW。元素 type/
    # 端帽心半径/矩外廓/胶囊外廓极值
    # 逐项断言，文件解析零 unknown 四
    # 元素。check3_mod/cli/kicad 为文
    # 件头显式模块导入（XT/XZ 交叉残
    # 留明示，局部导入收敛）。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, 12.5 / mil),
             kicad.Point(-5.0 / mil, 12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) - 11.5) < 1e-9
    assert abs(max(rys) - 13.5) < 1e-9
    assert els[2].center == (-25.0, 12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, 12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (-15.0, 16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, 9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, 12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, 12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, 12.5 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 线心舌精确 -2（舌心落线矩铜
    # 内恒返 -舌半径，ZB 探针核
    # 实收紧弱断言）。
    assert abs(min_gap(els, (-15.0, 12.5))
               + 2.0) < 1e-9
    # 宽描边 4 外扩（矩 y10.5..14.5、
    # 端帽 r2）；零宽只剩胶囊。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, 17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, 8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, 12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：胶囊长轴转竖、线转竖
    # x=-12.5/y-25..-5，线左/线右/底
    # 端帽与胶囊顶/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval 横长 + NW
    # 偏移 gr_line 描边零 unknown、四
    # 元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_line (start -2.5 1.25) '
        '(end -0.5 1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_yb_annulus_custom_anchor_oval_gr_line_sw_offset_gap():
    # Round YB：check3 anchor oval 与
    # gr_line SW 偏移舌形 gap。几何
    # sound pin 锁定（YA 为同锚同图元
    # NW 面、XU 为 NE 面，本轮 oval
    # 锚 SW 镜像防方向符号漂移）：横
    # 长胶囊 30x10（段 x-10..10 半径
    # 5）+ SW 偏移水平描边线段
    # (-25,-12.5)-(-5,-12.5) 宽 2（矩
    # x-25..-5/y-13.5..-11.5、两端帽
    # r1）。gap 公式/容差同 XT：舌探
    # 针异网半径 2 圆，min_gap 为铜
    # 外廓到舌心距离减 2，舌心距外
    # 廓 2.5 得 0.5，坐标 .5 精确分
    # 数、容差 1e-9。线顶/线底/左端
    # 帽/右端帽/对角舌尖与胶囊右端
    # 帽/顶/左端帽/底舌尖精确 0.5，
    # 线心交叠舌负 gap；宽描边 4 外
    # 扩、零宽只剩胶囊、旋转 90° 线
    # 转竖至 SE。元素 type/端帽心半
    # 径/矩外廓/胶囊外廓极值逐项断
    # 言，文件解析零 unknown 四元素。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, -12.5 / mil),
             kicad.Point(-5.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (-25.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, -12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (-15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）；零宽只剩胶囊。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：胶囊长轴转竖、线转竖
    # x=12.5/y-25..-5，线左/线右/底
    # 端帽与胶囊顶/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval 横长 + SW
    # 偏移 gr_line 描边零 unknown、四
    # 元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_line (start -2.5 -1.25) '
        '(end -0.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_yc_annulus_custom_anchor_oval_gr_line_se_offset_gap():
    # Round YC：check3 anchor oval 与
    # gr_line SE 偏移舌形 gap。几何
    # sound pin 锁定（YB 为同锚同图元
    # SW 面、XU 为 NE 面、YA 为 NW
    # 面，本轮 oval 锚 SE 镜像防方向
    # 符号漂移）：横长胶囊 30x10（段
    # x-10..10 半径 5）+ SE 偏移水平
    # 描边线段 (5,-12.5)-(25,-12.5)
    # 宽 2（矩 x5..25/y-13.5..-11.5、
    # 两端帽 r1）。gap 公式/容差同
    # XT：舌探针异网半径 2 圆，
    # min_gap 为铜外廓到舌心距离减
    # 2，舌心距外廓 2.5 得 0.5，坐标
    # .5 精确分数、容差 1e-9。线顶/
    # 线底/左端帽/右端帽/对角舌尖与
    # 胶囊右端帽/顶/左端帽/底舌尖精
    # 确 0.5，线心交叠舌负 gap；宽描
    # 边 4 外扩、零宽只剩胶囊、旋转
    # 90° 线转竖至 NE。元素 type/端
    # 帽心半径/矩外廓/胶囊外廓极值逐
    # 项断言，文件解析零 unknown 四
    # 元素。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(5.0 / mil, -12.5 / mil),
             kicad.Point(25.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) - 5.0) < 1e-9
    assert abs(max(rxs) - 25.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (5.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (25.0, -12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (1.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (28.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert min_gap(els, (15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）；零宽只剩胶囊。
    els = elements(width=4.0)
    assert abs(min_gap(els, (15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：胶囊长轴转竖、线转竖
    # x=12.5/y5..25，线左/线右/顶端
    # 帽与胶囊顶/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (9.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (16.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, 28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor oval 横长 + SE
    # 偏移 gr_line 描边零 unknown、四
    # 元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_line (start 0.5 -1.25) '
        '(end 2.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_yd_annulus_custom_anchor_rect_gr_line_se_offset_gap():
    # Round YD：check3 anchor rect 与
    # gr_line SE 偏移舌形 gap。几何
    # sound pin 锁定（XV 为同锚同图元
    # NE 面、YC 为 oval 锚 SE 面，本
    # 轮 rect 锚 SE 镜像防方向符号漂
    # 移）：矩锚 30x10（x-15..15/
    # y-5..5）+ SE 偏移水平描边线段
    # (5,-12.5)-(25,-12.5) 宽 2（矩
    # x5..25/y-13.5..-11.5、两端帽
    # r1）。gap 公式/容差同 XT：舌探
    # 针异网半径 2 圆，min_gap 为铜外
    # 廓到舌心距离减 2，舌心距外廓
    # 2.5 得 0.5，坐标 .5 精确分数、
    # 容差 1e-9。线顶/线底/左端帽/右
    # 端帽/对角舌尖与矩顶/底/左/右/
    # 角对角舌尖精确 0.5，线心交叠舌
    # 负 gap；宽描边 4 外扩、零宽只
    # 剩矩锚、旋转 90° 线转竖至 NE。
    # 元素 type/端帽心半径/矩外廓逐项
    # 断言，文件解析零 unknown 四元
    # 素。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(5.0 / mil, -12.5 / mil),
             kicad.Point(25.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) - 5.0) < 1e-9
    assert abs(max(rxs) - 25.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (5.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (25.0, -12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (1.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (28.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (25.0 + diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    corner = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (15.0 + corner, -5.0 - corner))
        - 0.5) < 1e-9
    assert min_gap(els, (15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）；零宽只剩矩锚。
    els = elements(width=4.0)
    assert abs(min_gap(els, (15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：矩锚长轴转竖、线转竖
    # x=12.5/y5..25，线左/线右/顶端
    # 帽与矩顶/底/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (9.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (16.0, 15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, 28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor rect + SE 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_line (start 0.5 -1.25) '
        '(end 2.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_ye_annulus_custom_anchor_rect_gr_line_sw_offset_gap():
    # Round YE：check3 anchor rect 与
    # gr_line SW 偏移舌形 gap。几何
    # sound pin 锁定（YD 为同锚同图元
    # SE 面、YB 为 oval 锚 SW 面，本
    # 轮 rect 锚 SW 镜像防方向符号漂
    # 移）：矩锚 30x10（x-15..15/
    # y-5..5）+ SW 偏移水平描边线段
    # (-25,-12.5)-(-5,-12.5) 宽 2（矩
    # x-25..-5/y-13.5..-11.5、两端帽
    # r1）。gap 公式/容差同 XT：舌探
    # 针异网半径 2 圆，min_gap 为铜外
    # 廓到舌心距离减 2，舌心距外廓
    # 2.5 得 0.5，坐标 .5 精确分数、
    # 容差 1e-9。线顶/线底/左端帽/右
    # 端帽/对角舌尖与矩顶/底/左/右/
    # 角对角舌尖精确 0.5，线心交叠舌
    # 负 gap；宽描边 4 外扩、零宽只
    # 剩矩锚、旋转 90° 线转竖至 SE。
    # 元素 type/端帽心半径/矩外廓逐项
    # 断言，文件解析零 unknown 四元
    # 素。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, -12.5 / mil),
             kicad.Point(-5.0 / mil, -12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) + 13.5) < 1e-9
    assert abs(max(rys) + 11.5) < 1e-9
    assert els[2].center == (-25.0, -12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, -12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (-15.0, -9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, -12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, -12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, -12.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    corner = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-15.0 - corner, -5.0 - corner))
        - 0.5) < 1e-9
    assert min_gap(els, (-15.0, -12.5)) < 0
    # 宽描边 4 外扩（矩 y-14.5..-10.5、
    # 端帽 r2）；零宽只剩矩锚。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, -8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, -17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, -12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：矩锚长轴转竖、线转竖
    # x=12.5/y-25..-5，线左/线右/底端
    # 帽与矩顶/底/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor rect + SW 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_line (start -2.5 -1.25) '
        '(end -0.5 -1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_yf_annulus_custom_anchor_rect_gr_line_nw_offset_gap():
    # Round YF：check3 anchor rect 与
    # gr_line NW 偏移舌形 gap。几何
    # sound pin 锁定（YE 为同锚同图元
    # SW 面、YD 为 SE 面，本轮 rect
    # 锚 NW 镜像防方向符号漂移，rect
    # ×gr_line 四向闭合）：矩锚 30x10
    # （x-15..15/y-5..5）+ NW 偏移水
    # 平描边线段 (-25,12.5)-(-5,12.5)
    # 宽 2（矩 x-25..-5/y11.5..13.5、
    # 两端帽 r1）。gap 公式/容差同
    # XT：舌探针异网半径 2 圆，
    # min_gap 为铜外廓到舌心距离减
    # 2，舌心距外廓 2.5 得 0.5，坐标
    # .5 精确分数、容差 1e-9。线顶/
    # 线底/左端帽/右端帽/对角舌尖与
    # 矩顶/底/左/右/角对角舌尖精确
    # 0.5，线心交叠舌负 gap；宽描边
    # 4 外扩、零宽只剩矩锚、旋转 90°
    # 线转竖至 SW。元素 type/端帽心
    # 半径/矩外廓逐项断言，文件解析
    # 零 unknown 四元素。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_line",
            (kicad.Point(-25.0 / mil, 12.5 / mil),
             kicad.Point(-5.0 / mil, 12.5 / mil)),
            width / mil)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Circle", "Circle"]
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    rxs = [pt[0] for pt in els[1].points]
    rys = [pt[1] for pt in els[1].points]
    assert abs(min(rxs) + 25.0) < 1e-9
    assert abs(max(rxs) + 5.0) < 1e-9
    assert abs(min(rys) - 11.5) < 1e-9
    assert abs(max(rys) - 13.5) < 1e-9
    assert els[2].center == (-25.0, 12.5)
    assert els[2].radius == 1.0
    assert els[3].center == (-5.0, 12.5)
    assert els[3].radius == 1.0
    assert abs(min_gap(els, (-15.0, 16.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, 9.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-28.5, 12.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-1.5, 12.5))
               - 0.5) < 1e-9
    diag = 3.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-25.0 - diag, 12.5 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0)) - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    corner = 2.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-15.0 - corner, 5.0 + corner))
        - 0.5) < 1e-9
    assert min_gap(els, (-15.0, 12.5)) < 0
    # 宽描边 4 外扩（矩 y10.5..14.5、
    # 端帽 r2）；零宽只剩矩锚。
    els = elements(width=4.0)
    assert abs(min_gap(els, (-15.0, 17.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-15.0, 8.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-29.5, 12.5))
               - 0.5) < 1e-9
    assert [type(el).__name__
            for el in elements(width=0.0)] == [
        "Polygon"]
    # 旋转 90°：矩锚长轴转竖、线转竖
    # x=-12.5/y-25..-5，线左/线右/底
    # 端帽与矩顶/底/侧舌精确 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-16.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-9.0, -15.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-12.5, -28.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5)) - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0)) - 0.5) < 1e-9
    # 文件解析：anchor rect + NW 偏移
    # gr_line 描边零 unknown、四元素，
    # unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_line (start -2.5 1.25) '
        '(end -0.5 1.25) '
        '(stroke (width 0.2)))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 4


def test_yg_annulus_custom_anchor_rect_gr_arc_nw_offset_fill_solid_gap():
    # Round YG：check3 anchor rect 与
    # gr_arc fill solid NW 偏移舌形 gap。
    # 几何 sound pin 锁定（XP 为同锚同图
    # 元 NE 面、WZ 为 SW 面，本轮 NW 镜
    # 像防方向符号漂移）：矩锚 30x10
    # （x-15..15/y-5..5）+ NW 偏移四分
    # 之一弧 center (-30,20) r10 描边宽
    # 2，实心扇区填腔（扇区在圆心 NE
    # 象限）。硬编码坐标推导：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,20) 距帽心 (-20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (-30,33.5) 同理 0.5；对角外壁舌
    # 心圆心 + (+13.5,+13.5)/sqrt2 距外
    # 缘 r11 为 13.5-11-2=0.5；锚东/南
    # 舌心 (17.5,0)/(0,-7.5) 距矩边
    # 0.5；圆心与扇区内舌负 gap（实心
    # 证据）。舌探针为异网（VCC）圆对
    # GND 铜最小 gap。宽描边 4 东舌外
    # 移、零宽 solid 仍成扇区，旋转
    # 90° 矩转竖弧随转至 SW。元素
    # type/端帽/矩外廓逐项断言，文件解
    # 析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, 20.0),
                         (-30.0 + diag, 20.0 + diag),
                         (-30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    # 精确计数+类型序（YS，Discovery
    # Qwen YF-YG 批残留）：此前只核
    # els[:3] 与 els[3:] 全 Polygon，
    # 扇区元素整段丢失时 els[3:] 为
    # 空、all 空真空断言照绿。现内存
    # 路径精确二十元素（锚 Polygon+
    # 双端帽 Circle+扇区十七
    # Polygon）。
    assert len(els) == 20
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle", "Circle"] + [
        "Polygon"] * 17
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, 30.0), (-20.0, 20.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 圆心实心负 gap；扇区内舌负 gap。
    assert min_gap(els, (-30.0, 20.0)) < 0
    assert min_gap(els, (-23.0, 27.0)) < 0
    # 宽描边 4 东舌外移至 -15.5 处 gap
    # 仍 0.5、圆心负 gap；零宽 solid 仍
    # 成扇区，东舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, 20.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-30.0, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, 20.0)) < 0
    # 旋转 90°：矩长轴转竖、弧圆心转
    # (-20,-30)，北/西端帽与锚顶/侧舌
    # 精确 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-20.0, -30.0)) < 0
    # 文件解析：anchor rect 横长 + NW 偏
    # 移 gr_arc fill solid 描边零
    # unknown，锚点+端帽+扇区多元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc (start -2 2) '
        '(mid -2.2929 2.7071) (end -3 3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    # 文件解析精确计数+类型序（YS，
    # 同上残留）：此前 >2 弱断言，扇
    # 区丢失照绿。现精确三十元素
    # （锚 Polygon+双端帽 Circle+扇
    # 区二十七 Polygon，文件尺寸与
    # 内存口径不同故扇区采样数异）。
    fels = board.to_check3_elements()
    assert len(fels) == 30
    assert [type(el).__name__ for el in fels] == [
        "Polygon", "Circle", "Circle"] + [
        "Polygon"] * 27


def test_yh_annulus_custom_anchor_rect_gr_arc_se_offset_fill_solid_gap():
    # Round YH：check3 anchor rect 与
    # gr_arc fill solid SE 偏移舌形 gap。
    # 几何 sound pin 锁定（XP 为同锚同图
    # 元 NE 面、YG 为 NW 面、WZ 为 SW
    # 面，本轮 SE 镜像四向闭合防方向符
    # 号漂移）：矩锚 30x10
    # （x-15..15/y-5..5）+ SE 偏移四分
    # 之一弧 center (30,-20) r10 描边宽
    # 2，实心扇区填腔（扇区在圆心 SW
    # 象限）。硬编码坐标推导：端帽半径
    # 1、舌探针半径 2，西端帽舌心
    # (16.5,-20) 距帽心 (20,-20) 为
    # 3.5-1-2=0.5；南端帽舌心
    # (30,-33.5) 同理 0.5；对角外壁舌
    # 心圆心 + (-13.5,-13.5)/sqrt2 距外
    # 缘 r11 为 13.5-11-2=0.5；锚西/北
    # 舌心 (-17.5,0)/(0,7.5) 距矩边
    # 0.5；圆心与扇区内舌负 gap（实心
    # 证据）。舌探针为异网（VCC）圆对
    # GND 铜最小 gap。宽描边 4 西舌外
    # 移、零宽 solid 仍成扇区，旋转
    # 90° 矩转竖弧随转至 NE。元素
    # type/端帽/矩外廓逐项断言，文件解
    # 析零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, -20.0),
                         (30.0 - diag, -20.0 - diag),
                         (30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, -20.0), (30.0, -30.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    # 圆心实心负 gap；扇区内舌负 gap。
    assert abs(min_gap(els, (30.0, -20.0)) + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, -27.0)) + 2.0) < 1e-9
    # 宽描边 4 西舌外移至 15.5 处 gap
    # 仍 0.5、圆心负 gap；零宽 solid 仍
    # 成扇区，西舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (15.5, -20.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                   (30.0, -20.0)) + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, -20.0)) + 2.0) < 1e-9
    # 旋转 90°：矩长轴转竖、弧圆心转
    # (20,30)，西/东端帽与锚底/侧舌
    # 精确 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 30.0)) + 2.0) < 1e-9
    # 文件解析：anchor rect 横长 + SE 偏
    # 移 gr_arc fill solid 描边零
    # unknown，锚点+端帽+扇区多元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc (start 2 -2) '
        '(mid 2.2929 -2.7071) (end 3 -3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) > 2




def test_yi_annulus_custom_anchor_oval_gr_arc_se_offset_fill_solid_gap():
    # Round YI：check3 anchor oval 与
    # gr_arc fill solid SE 偏移舌形 gap。
    # 几何 sound pin 锁定（XR 为同锚同
    # 图元 NE 面、XE/WK 为偏移面、YH
    # 为 rect 锚 SE 面，本轮 oval 锚 SE
    # 镜像防方向符号漂移）：横长胶囊
    # 30x10（段 x-10..10 半径 5）+ SE
    # 偏移四分之一弧 center (30,-20)
    # r10 描边宽 2，实心扇区填腔（扇
    # 区在圆心 SW 象限）。硬编码坐标推
    # 导：端帽半径 1、舌探针半径 2，西
    # 端帽舌心 (16.5,-20) 距帽心
    # (20,-20) 为 3.5-1-2=0.5；南端帽
    # 舌心 (30,-33.5) 同理 0.5；对角外
    # 壁舌心圆心 + (-13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；胶
    # 囊东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距胶
    # 囊外廓 0.5；圆心与扇区内舌负
    # gap（实心证据）。舌探针为异网
    # （VCC）圆对 GND 铜最小 gap。宽
    # 描边 4 西舌外移、零宽 solid 仍成
    # 扇区，旋转 90° 胶囊转竖弧随转至
    # NE。元素 type/端帽/胶囊外廓逐项
    # 断言，文件解析零 unknown。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, -20.0),
                         (30.0 - diag, -20.0 - diag),
                         (30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, -20.0), (30.0, -30.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针（YO，Qwen YJ-YK
    # 批残留）：舌心 (15,5) 胶囊 gap
    # sqrt(50)-7=0.071068（胶囊多边
    # 形采样实测约 0.090），矩锚则
    # -2，正负判别锚形。
    assert 0.07 < min_gap(els, (15.0, 5.0)) < 0.10
    # 圆心实心负 gap；扇区内舌负 gap。
    assert abs(min_gap(els, (30.0, -20.0)) + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, -27.0)) + 2.0) < 1e-9
    # 宽描边 4 西舌外移至 15.5 处 gap
    # 仍 0.5、圆心负 gap；零宽 solid 仍
    # 成扇区，西舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (15.5, -20.0)) - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                   (30.0, -20.0)) + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, -20.0)) + 2.0) < 1e-9
    # 旋转 90°：胶囊长轴转竖、弧圆心转
    # (20,30)，西/东端帽与胶囊底/侧舌
    # 精确 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 30.0)) + 2.0) < 1e-9
    # 文件解析：anchor oval 横长 + SE 偏
    # 移 gr_arc fill solid 描边零
    # unknown，锚点+端帽+扇区多元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start 2 -2) '
        '(mid 2.2929 -2.7071) (end 3 -3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 30

def test_yj_annulus_custom_anchor_oval_gr_arc_sw_offset_fill_solid_gap():
    # Round YJ：check3 anchor oval 与
    # gr_arc fill solid SW 偏移舌形 gap。
    # 几何 sound pin 锁定（YI 为同锚同
    # 图元 SE 面、XR 为 NE 面，本轮 SW
    # 镜像防方向符号漂移）：横长胶囊
    # 30x10（段 x-10..10 半径 5）+ SW
    # 偏移四分之一弧 center (-30,-20)
    # r10 描边宽 2，实心扇区填腔（扇
    # 区在圆心 SE 象限）。硬编码坐标推
    # 导：端帽半径 1、舌探针半径 2，东
    # 端帽舌心 (-16.5,-20) 距帽心
    # (-20,-20) 为 3.5-1-2=0.5；南端帽
    # 舌心 (-30,-33.5) 同理 0.5；对角外
    # 壁舌心圆心 + (13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；胶
    # 囊东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距胶
    # 囊外廓 0.5；圆心与扇区内舌负
    # gap（实心证据）。舌探针为异网
    # （VCC）圆对 GND 铜最小 gap。宽
    # 描边 4 东舌外移、零宽 solid 仍成
    # 扇区，旋转 90° 胶囊转竖弧随转至
    # SE。元素 type/端帽/胶囊外廓逐项
    # 断言，文件解析零 unknown。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag, -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0), (-20.0, -20.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针（YO，Qwen YJ-YK
    # 批残留）：舌心 (15,5) 胶囊 gap
    # sqrt(50)-7=0.071068（胶囊多边
    # 形采样实测约 0.090），矩锚则
    # -2，正负判别锚形。
    assert 0.07 < min_gap(els, (15.0, 5.0)) < 0.10
    # 圆心实心负 gap；扇区内舌负 gap。
    assert min_gap(els, (-30.0, -20.0)) < 0
    assert min_gap(els, (-23.0, -27.0)) < 0
    # 宽描边 4 东舌外移至 -15.5 处 gap
    # 仍 0.5、圆心负 gap；零宽 solid 仍
    # 成扇区，东舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-30.0, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, -20.0)) < 0
    # 旋转 90°：胶囊长轴转竖、弧圆心转
    # (20,-30)，北/东端帽与胶囊底/侧舌
    # 精确 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (20.0, -30.0)) < 0
    # 文件解析：anchor oval 横长 + SW 偏
    # 移 gr_arc fill solid 描边零
    # unknown，锚点+端帽+扇区多元素，
    # footprint_unknown 不虚构键。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start -2 -2) '
        '(mid -2.2929 -2.7071) (end -3 -3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    # 精确 30 元素构成（YK，YJ 交叉残
    # 留）：胶囊锚多边形 1 + 弧端帽圆
    # 2 + 扇区采样多边形 27（弧采样段
    # 数定版），合计 30；采样口径变更
    # 时此数随之更新并注明。
    assert len(board.to_check3_elements()) == 30


def test_yk_annulus_custom_anchor_oval_gr_arc_nw_offset_fill_solid_gap():
    # Round YK：check3 anchor oval 与
    # gr_arc fill solid NW 偏移舌形 gap。
    # 几何 sound pin 锁定（YI SE、YJ SW、
    # XR NE，本轮 NW 闭合 oval×gr_arc
    # 四向、防方向符号漂移）：横长胶囊
    # 30x10（段 x-10..10 半径 5）+ NW
    # 偏移四分之一弧 center (-30,20)
    # r10 描边宽 2，实心扇区填腔（扇
    # 区在圆心 NE 象限）。硬编码坐标推
    # 导：端帽半径 1、舌探针半径 2，东
    # 端帽舌心 (-16.5,20) 距帽心
    # (-20,20) 为 3.5-1-2=0.5；北端帽
    # 舌心 (-30,33.5) 同理 0.5；对角外
    # 壁舌心圆心 + (13.5,13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；胶
    # 囊东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距胶
    # 囊外廓 0.5；圆心与扇区内舌负
    # gap（实心证据）。舌探针为异网
    # （VCC）圆对 GND 铜最小 gap。宽
    # 描边 4 东舌外移、零宽 solid 仍成
    # 扇区，旋转 90° 胶囊转竖弧随转至
    # SW。元素 type/端帽/胶囊外廓逐项
    # 断言，文件解析零 unknown。
    import math

    mil = kicad.MIL_PER_MM

    def elements(width=2.0, angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, 20.0),
                         (-30.0 + diag, 20.0 + diag),
                         (-30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil, fill=True)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els[:3]] == [
        "Polygon", "Circle", "Circle"]
    assert all(
        type(el).__name__ == "Polygon"
        for el in els[3:])
    assert all(el.kind == "PAD" and el.net == "GND"
               and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, 30.0), (-20.0, 20.0)]
    assert all(el.radius == 1.0 for el in els
               if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针（YO，Qwen YJ-YK
    # 批残留）：舌心 (15,5) 胶囊 gap
    # sqrt(50)-7=0.071068（胶囊多边
    # 形采样实测约 0.090），矩锚则
    # -2，正负判别锚形。
    assert 0.07 < min_gap(els, (15.0, 5.0)) < 0.10
    # 圆心实心负 gap；扇区内舌负 gap。
    assert min_gap(els, (-30.0, 20.0)) < 0
    assert min_gap(els, (-23.0, 27.0)) < 0
    # 宽描边 4 东舌外移至 -15.5 处 gap
    # 仍 0.5、圆心负 gap；零宽 solid 仍
    # 成扇区，东舌 1.5、圆心负 gap。
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, 20.0)) - 0.5) < 1e-9
    assert min_gap(elements(width=4.0),
                   (-30.0, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-30.0, 20.0)) < 0
    # 旋转 90°：胶囊长轴转竖、弧圆心转
    # (-20,-30)，北/西端帽与胶囊底/侧
    # 舌精确 0.5，圆心负 gap。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-20.0, -30.0)) < 0
    # 文件解析：anchor oval 横长 + NW 偏
    # 移 gr_arc fill solid 描边零
    # unknown，锚点+端帽+扇区多元素，
    # footprint_unknown 不虚构键。精确
    # 30 元素构成同 YJ：胶囊锚多边形
    # 1 + 弧端帽圆 2 + 扇区采样多边形
    # 27。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 3 1) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc (start -2 2) '
        '(mid -2.2929 2.7071) (end -3 3) '
        '(stroke (width 0.2)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 30


def test_yl_annulus_custom_anchor_oval_gr_circle_nw_offset_fill_solid_gap():
    # Round YL：check3 anchor oval 与
    # gr_circle fill solid NW 偏移舌形
    # gap。几何 sound pin 锁定（XM 为同
    # 锚同图元 NE 面、XG 为 SW 面、YK
    # 为同锚 gr_arc NW 面，本轮 NW 镜像
    # 防方向符号漂移）：横胶囊 30x10 +
    # NW 偏移圆盘 center (-21.5,11.5)
    # r5 描边宽 2 fill solid。硬编码坐
    # 标推导：实心外缘 r5+描边半宽
    # 1=6，舌探针半径 2：北舌心
    # (-21.5,20) 距盘顶 17.5 为
    # 2.5-2=0.5；西舌心 (-30,11.5) 距
    # 盘西缘 -27.5 同理 0.5；NW 对角舌
    # 心圆心 + (-8.5,8.5)/sqrt2 距外缘
    # 为 8.5-6-2=0.5；胶囊底舌心
    # (0,-7.5)、东端帽舌心 (17.5,0)
    # 距胶囊外廓同理 0.5；盘心实心负
    # gap（fill none 环心舌 2.0 对
    # 照）；宽描边 4 北舌外移、零宽
    # solid 仍成盘 r5，旋转 90° 盘随转
    # 至 SW、胶囊转竖。元素 type/盘心/
    # 半径/包围盒逐项断言，文件解析零
    # unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(-21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(els[1].center[0] + 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    # 内存路径元素数精确断言（YL，
    # Discovery DeepSeek 席 minor）：
    # 胶囊锚多边形 1 + 圆盘 1，零宽/
    # 旋转路径同数。
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    diag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-21.5 - diag, 11.5 + diag))
        - 0.5) < 1e-9
    assert min_gap(els, (-21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, 11.5)) < 0
    # 旋转 90°：盘随转至 SW，南舌 0.5、
    # 盘心负 gap，胶囊转竖顶舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NW 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle '
        '(center -0.5461 0.2921) '
        '(end -0.6731 0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2
    # 文件探针数值断言（YN，YM 交叉残
    # 留）：胶囊包围盒与盘心/半径同内
    # 存口径 mm 值。
    fels = board.to_check3_elements()
    fxs = [p[0] for p in fels[0].points]
    fys = [p[1] for p in fels[0].points]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9
    assert abs(fels[1].center[0] + 21.5) < 1e-9
    assert abs(fels[1].center[1] - 11.5) < 1e-9
    assert abs(fels[1].radius - 6.0) < 1e-9


def test_ym_annulus_custom_anchor_oval_gr_circle_se_offset_fill_solid_gap():
    # Round YM：check3 anchor oval 与
    # gr_circle fill solid SE 偏移舌形
    # gap。几何 sound pin 锁定（XM 为同
    # 锚同图元 NE 面、XG 为 SW 面、YL
    # 为 NW 面，本轮 SE 镜像四向闭合、
    # 防方向符号漂移）：横胶囊 30x10 +
    # SE 偏移圆盘 center (21.5,-11.5)
    # r5 描边宽 2 fill solid。硬编码坐
    # 标推导：实心外缘 r5+描边半宽
    # 1=6，舌探针半径 2：南舌心
    # (21.5,-20) 距盘底 -17.5 为
    # 2.5-2=0.5；东舌心 (30,-11.5) 距
    # 盘东缘 27.5 同理 0.5；SE 对角舌
    # 心圆心 + (8.5,-8.5)/sqrt2 距外缘
    # 为 8.5-6-2=0.5；胶囊顶舌心
    # (0,7.5)、西端帽舌心 (-17.5,0)
    # 距胶囊外廓同理 0.5；盘心实心负
    # gap（fill none 环心舌 2.0 对
    # 照）；宽描边 4 南舌外移、零宽
    # solid 仍成盘 r5，旋转 90° 盘随转
    # 至 NE、胶囊转竖。元素 type/盘心/
    # 半径/包围盒逐项断言，文件解析零
    # unknown、二元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(21.5 / mil,
                               -11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(els[1].center[0] - 21.5) < 1e-9
    assert abs(els[1].center[1] + 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    # 内存路径元素数精确断言：胶囊锚
    # 多边形 1 + 圆盘 1，零宽/旋转路
    # 径同数。
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9
    diag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (21.5 + diag, -11.5 - diag))
        - 0.5) < 1e-9
    assert min_gap(els, (21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, -11.5)) < 0
    # 旋转 90°：盘随转至 NE，北舌
    # 0.5、盘心负 gap，胶囊转竖底舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (11.5, 30.0))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + SE 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle '
        '(center 0.5461 -0.2921) '
        '(end 0.6731 -0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_yn_annulus_custom_anchor_oval_gr_rect_se_offset_fill_solid_gap():
    # Round YN：check3 anchor oval 与
    # gr_rect fill solid SE 偏移舌形
    # gap。几何 sound pin 锁定（XK 为同
    # 锚同图元 NE 面、XF 为 SW 面，本
    # 轮 SE 镜像防方向符号漂移）：横胶
    # 囊 30x10（段 x-10..10 半径 5）+
    # SE 偏移矩 (16.5,-16.5)..(26.5,
    # -6.5) 描边宽 2 fill solid。硬编
    # 码坐标推导：块中心 (21.5,-11.5)、
    # 半宽 5+描边半宽 1 => 实心外廓
    # 15.5..27.5/-17.5..-5.5，舌探针
    # 半径 2：南舌心 (21.5,-20) 距南
    # 边 -17.5 为 2.5-2=0.5；东舌心
    # (30,-11.5) 距东边 27.5 同理
    # 0.5；胶囊顶舌心 (0,7.5)、西端
    # 帽舌心 (-17.5,0) 同理 0.5；块心
    # 实心负 gap（fill none 腔心舌
    # 2.0 对照）；宽描边 4 南舌外移、
    # 零宽 solid 仍成块，旋转 90° 块随
    # 转至 NE、胶囊转竖。元素 type/包
    # 围盒逐项断言，文件解析零
    # unknown、二元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((16.5, -16.5),
                               (26.5, -6.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 15.5) < 1e-9
    assert abs(max(xs) - 27.5) < 1e-9
    assert abs(min(ys) + 17.5) < 1e-9
    assert abs(max(ys) + 5.5) < 1e-9
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, -11.5)) < 0
    # 旋转 90°：块随转至 NE，北舌
    # 0.5、块心负 gap，胶囊竖置底舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (11.5, 30.0))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + SE 偏移
    # gr_rect fill solid 描边零
    # unknown，二元素，unknown 键不虚
    # 构。尺寸与内存口径同 mm 值
    # （30x10 mil 胶囊、矩 16.5..26.5/
    # -16.5..-6.5 mil、描边 2 mil）。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect '
        '(start 0.4191 -0.4191) '
        '(end 0.6731 -0.1651) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2


def test_yo_annulus_custom_anchor_oval_gr_rect_nw_offset_fill_solid_gap():
    # Round YO：check3 anchor oval 与
    # gr_rect fill solid NW 偏移舌形
    # gap。几何 sound pin 锁定（XK NE、
    # XF SW、YN SE，本轮 NW 闭合
    # oval×gr_rect 四向、防方向符号漂
    # 移）：横胶囊 30x10（段 x-10..10
    # 半径 5）+ NW 偏移矩 (-26.5,6.5)
    # ..(-16.5,16.5) 描边宽 2 fill
    # solid。硬编码坐标推导：块中心
    # (-21.5,11.5)、半宽 5+描边半宽
    # 1 => 实心外廓 -27.5..-15.5/
    # 5.5..17.5，舌探针半径 2：北舌
    # 心 (-21.5,20) 距北边 17.5 为
    # 2.5-2=0.5；西舌心 (-30,11.5)
    # 距西边 -27.5 同理 0.5；胶囊底
    # 舌心 (0,-7.5)、东端帽舌心
    # (17.5,0) 同理 0.5；块心实心负
    # gap（fill none 腔心舌 2.0 对
    # 照）；宽描边 4 北舌外移、零宽
    # solid 仍成块，旋转 90° 块随转至
    # SW、胶囊转竖。判别探针（Qwen
    # YJ-YK 批残留）：舌心 (15,5) 距
    # 胶囊段端 (10,0) 为 sqrt(50)、
    # gap sqrt(50)-5-2=0.071068（胶
    # 囊多边形采样实测约 0.090，采样
    # 密度假设：端帽弧采样足够密使多
    # 边形 gap 落 0.07-0.10 区间，采
    # 样变粗须重测区间，YP 固化）；若
    # 锚误作 30x10 矩则舌心在矩内、
    # gap -2，正负可判别 oval 锚形。
    # 元素 type/包围盒逐项断言，文件
    # 解析零 unknown、二元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((-26.5, 6.5),
                               (-16.5, 16.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) + 27.5) < 1e-9
    assert abs(max(xs) + 15.5) < 1e-9
    assert abs(min(ys) - 5.5) < 1e-9
    assert abs(max(ys) - 17.5) < 1e-9
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    # oval 判别探针：胶囊 gap 正小量、
    # 矩锚则为 -2（见头注释推导）。
    assert 0.07 < min_gap(els, (15.0, 5.0)) < 0.10
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, 11.5)) < 0
    # 旋转 90°：块随转至 SW，南舌
    # 0.5、块心负 gap，胶囊竖置顶舌
    # 0.5（方向词核对 YP：NW 块心
    # (-21.5,11.5) 旋转后 (-11.5,
    # -21.5) 在 SW 象限、南舌心在其
    # 正南，词与坐标一致）。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NW 偏移
    # gr_rect fill solid 描边零
    # unknown，二元素，unknown 键不虚
    # 构。尺寸与内存口径同 mm 值
    # （30x10 mil 胶囊、矩 -26.5..
    # -16.5/6.5..16.5 mil、描边
    # 2 mil）。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect '
        '(start -0.6731 0.1651) '
        '(end -0.4191 0.4191) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2
    fels = board.to_check3_elements()
    # 按包围盒宽定位（胶囊 30、矩块
    # 12），不依赖元素顺序（YN 残留）。
    fels = sorted(
        fels,
        key=lambda el: max(
            p[0] for p in el.points)
        - min(p[0] for p in el.points),
        reverse=True)
    fxs = [p[0] for p in fels[0].points]
    fys = [p[1] for p in fels[0].points]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9
    fxs = [p[0] for p in fels[1].points]
    fys = [p[1] for p in fels[1].points]
    assert abs(min(fxs) + 27.5) < 1e-9
    assert abs(max(fxs) + 15.5) < 1e-9
    assert abs(min(fys) - 5.5) < 1e-9
    assert abs(max(fys) - 17.5) < 1e-9


def test_yp_annulus_custom_anchor_oval_gr_poly_nw_offset_fill_solid_gap():
    # Round YP：check3 anchor oval 与
    # gr_poly fill solid NW 偏移舌形
    # gap。几何 sound pin 锁定（XJ NE、
    # XC SW，本轮 NW 防方向符号漂移；
    # YO 为同锚 gr_rect NW 面）：横胶
    # 囊 30x10（段 x-10..10 半径 5）+
    # NW 偏移方块 gr_poly 四点
    # (-26.5,6.5)..(-16.5,16.5) 描边
    # 宽 2 fill solid。硬编码坐标推
    # 导：块中心 (-21.5,11.5)、半宽
    # 5+描边半宽 1 => 实心外廓
    # -27.5..-15.5/5.5..17.5，舌探针
    # 半径 2：北舌心 (-21.5,20) 距北
    # 边 17.5 为 2.5-2=0.5；西舌心
    # (-30,11.5) 距西边 -27.5 同理
    # 0.5；胶囊底舌心 (0,-7.5)、东端
    # 帽舌心 (17.5,0) 同理 0.5；块心
    # 实心负 gap（fill none 腔心舌
    # 2.0 对照）；宽描边 4 北舌外移、
    # 零宽 solid 仍成块，旋转 90° 块
    # 随转至 SW。判别探针（YO/Qwen
    # 残留口径）：舌心 (15,5) 胶囊
    # gap 正小量、矩锚则 -2。元素
    # type 有序断言，文件解析零
    # unknown、十元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, 6.5),
                         (-16.5, 6.5),
                         (-16.5, 16.5),
                         (-26.5, 16.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert len(els) == 10
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (-21.5, 11.5)) < 0
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    # oval 判别探针：胶囊 gap 正小量、
    # 矩锚则为 -2（见头注释推导）。
    assert 0.07 < min_gap(els, (15.0, 5.0)) < 0.10
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (-21.5, 20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (-21.5, 11.5)) < 0
    # 旋转 90°：块随转至 SW，南舌
    # 0.5、块心负 gap，胶囊竖置顶舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert min_gap(els, (-11.5, -21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NW 偏移
    # gr_poly fill solid 描边零
    # unknown，十元素，unknown 键不虚
    # 构。尺寸与内存口径同 mm 值
    # （30x10 mil 胶囊、方块
    # -26.5..-16.5/6.5..16.5 mil、描
    # 边 2 mil）。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts '
        '(xy -0.6731 0.1651) '
        '(xy -0.4191 0.1651) '
        '(xy -0.4191 0.4191) '
        '(xy -0.6731 0.4191)) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    # 文件侧元素类型/bbox 几何断言
    # （YQ，YP 交叉残留）：与内存口
    # 径同 type 序，整体 bbox
    # -27.5..15/-5..17.5（块外廓与
    # 胶囊并集）。
    fels = board.to_check3_elements()
    assert [type(el).__name__ for el in fels] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    fxs, fys = [], []
    for el in fels:
        # 显式类型判断（YR，YQ 交叉残
        # 留）：不靠 hasattr 猜元素形
        # 状，未知类型直接断言失败。
        if isinstance(el, check3_mod.Polygon):
            fxs += [q[0] for q in el.points]
            fys += [q[1] for q in el.points]
        elif isinstance(el, check3_mod.Circle):
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
        else:
            raise AssertionError(type(el))
    assert abs(min(fxs) + 27.5) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 17.5) < 1e-9


def test_yq_annulus_custom_anchor_oval_gr_poly_se_offset_fill_solid_gap():
    # Round YQ：check3 anchor oval 与
    # gr_poly fill solid SE 偏移舌形
    # gap。几何 sound pin 锁定（XJ
    # NE、XC SW、YP NW，本轮 SE 闭
    # 合 oval×gr_poly 四向、防方向符
    # 号漂移）：横胶囊 30x10（段
    # x-10..10 半径 5）+ SE 偏移方块
    # gr_poly 四点 (16.5,-16.5)..
    # (26.5,-6.5) 描边宽 2 fill
    # solid。硬编码坐标推导：块中心
    # (21.5,-11.5)、半宽 5+描边半宽
    # 1 => 实心外廓 15.5..27.5/
    # -17.5..-5.5，舌探针半径 2：南
    # 舌心 (21.5,-20) 距南边 -17.5
    # 为 2.5-2=0.5；东舌心
    # (30,-11.5) 距东边 27.5 同理
    # 0.5；胶囊顶舌心 (0,7.5)、西端
    # 帽舌心 (-17.5,0) 同理 0.5；块
    # 心实心负 gap（fill none 腔心舌
    # 2.0 对照）；宽描边 4 南舌外
    # 移、零宽 solid 仍成块，旋转
    # 90° 块随转至 NE。判别探针
    # （YO/Qwen 残留口径）：舌心
    # (15,5) 胶囊 gap 正小量、矩锚
    # 则 -2。元素 type 有序断言，文
    # 件解析零 unknown、十元素。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((16.5, -16.5),
                         (26.5, -16.5),
                         (26.5, -6.5),
                         (16.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert len(els) == 10
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9
    assert min_gap(els, (21.5, -11.5)) < 0
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    # oval 判别探针：胶囊 gap 正小量、
    # 矩锚则为 -2（见头注释推导）。
    assert 0.07 < min_gap(els, (15.0, 5.0)) < 0.10
    assert abs(min_gap(
        elements(fill=False), (21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -21.0))
        - 0.5) < 1e-9
    assert min_gap(
        elements(width=4.0), (21.5, -20.0)) < 0
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, -20.0))
               - 1.5) < 1e-9
    assert min_gap(els0, (21.5, -11.5)) < 0
    # 旋转 90°：块随转至 NE，北舌
    # 0.5、块心负 gap，胶囊竖置顶舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (11.5, 30.0))
               - 0.5) < 1e-9
    assert min_gap(els, (11.5, 21.5)) < 0
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + SE 偏移
    # gr_poly fill solid 描边零
    # unknown，十元素，unknown 键不虚
    # 构。尺寸与内存口径同 mm 值
    # （30x10 mil 胶囊、方块
    # 16.5..26.5/-16.5..-6.5 mil、描
    # 边 2 mil）。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_poly (pts '
        '(xy 0.4191 -0.4191) '
        '(xy 0.6731 -0.4191) '
        '(xy 0.6731 -0.1651) '
        '(xy 0.4191 -0.1651)) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    # 文件侧元素类型/bbox 几何断言
    # （同 YP 残留口径）：整体 bbox
    # -15..27.5/-17.5..5。
    fels = board.to_check3_elements()
    assert [type(el).__name__ for el in fels] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    fxs, fys = [], []
    for el in fels:
        # 显式类型判断（YR，YQ 交叉残
        # 留）：不靠 hasattr 猜元素形
        # 状，未知类型直接断言失败。
        if isinstance(el, check3_mod.Polygon):
            fxs += [q[0] for q in el.points]
            fys += [q[1] for q in el.points]
        elif isinstance(el, check3_mod.Circle):
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
        else:
            raise AssertionError(type(el))
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 27.5) < 1e-9
    assert abs(min(fys) + 17.5) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_yr_annulus_custom_anchor_rect_gr_poly_se_offset_fill_solid_gap():
    # Round YR：check3 anchor rect 与
    # gr_poly fill solid SE 偏移舌形
    # gap。几何 sound pin 锁定（XS
    # NE、XA SW，本轮 SE 镜像防方向
    # 符号漂移；YQ 为 oval 锚同图元
    # SE 面对照）：矩锚 30x10 + SE
    # 偏移方块 gr_poly 四点
    # (16.5,-16.5)..(26.5,-6.5) 描边
    # 宽 2 fill solid。硬编码坐标推
    # 导：块中心 (21.5,-11.5)、半宽
    # 5+描边半宽 1 => 实心外廓
    # 15.5..27.5/-17.5..-5.5，舌探针
    # 半径 2：南舌心 (21.5,-20) 距
    # 南边 -17.5 为 2.5-2=0.5；东舌
    # 心 (30,-11.5) 距东边 27.5 同
    # 理 0.5；矩锚顶舌心 (0,7.5)、
    # 西舌心 (-17.5,0) 距锚边
    # (y=5/x=-15) 同理 0.5；块心实
    # 心精确 -2（fill none 腔心舌
    # 2.0 对照）；宽描边 4 南舌外
    # 移、原舌心精确 -0.5，零宽
    # solid 仍成块，旋转 90° 块随转
    # 至 NE、矩锚转 10x30。矩判别探
    # 针：锚角舌心 (15,-5) 精确 -2
    # （oval 锚则正小量，YQ 对照）。
    # 元素 type 有序断言，文件解析
    # 零 unknown、十元素并补 type 序
    # 与整体 bbox 几何断言，文件尺
    # 寸与内存口径同 mm 值。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((16.5, -16.5),
                         (26.5, -16.5),
                         (26.5, -6.5),
                         (16.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert len(els) == 10
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (21.5, -11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    # 矩判别探针：锚角舌心精确 -2，
    # oval 锚则为正小量（YQ 对照）。
    # 精确负 gap 几何依据（YR，YQ 交
    # 叉残留）：舌心落多边形实心铜
    # 内时 _polygon_circle_distance
    # 恒返 -舌半径（本探针 -2），与
    # 埋入深度无关、只作实心证据，
    # 块心/锚角/旋转块心同此；舌心
    # 在铜外而舌圆穿入时返穿深负值
    # （宽描边原南舌心距外廓 1.5、
    # 舌半径 2，gap 精确 -0.5）。
    assert abs(min_gap(els, (15.0, -5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (21.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (21.5, -11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 NE，北舌
    # 0.5、块心精确 -2，矩锚转
    # 10x30 顶舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (11.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, 21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + SE 偏移
    # gr_poly fill solid 描边零
    # unknown，十元素，unknown 键不虚
    # 构。尺寸与内存口径同 mm 值
    # （30x10 mil 矩锚、方块
    # 16.5..26.5/-16.5..-6.5 mil、描
    # 边 2 mil）。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_poly (pts '
        '(xy 0.4191 -0.4191) '
        '(xy 0.6731 -0.4191) '
        '(xy 0.6731 -0.1651) '
        '(xy 0.4191 -0.1651)) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    # 文件侧元素类型/bbox 几何断言
    # （同 YP/YQ 口径）：整体 bbox
    # -15..27.5/-17.5..5。
    fels = board.to_check3_elements()
    assert [type(el).__name__ for el in fels] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    fxs, fys = [], []
    for el in fels:
        # 显式类型判断（YR，YQ 交叉残
        # 留）：不靠 hasattr 猜元素形
        # 状，未知类型直接断言失败。
        if isinstance(el, check3_mod.Polygon):
            fxs += [q[0] for q in el.points]
            fys += [q[1] for q in el.points]
        elif isinstance(el, check3_mod.Circle):
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
        else:
            raise AssertionError(type(el))
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 27.5) < 1e-9
    assert abs(min(fys) + 17.5) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_ys_annulus_custom_anchor_rect_gr_poly_nw_offset_fill_solid_gap():
    # Round YS：check3 anchor rect 与
    # gr_poly fill solid NW 偏移舌形
    # gap。几何 sound pin 锁定（XS
    # NE、XA SW、YR SE，本轮 NW 镜
    # 像防方向符号漂移，rect×gr_poly
    # 四向闭合；YP 为 oval 锚同图元
    # NW 面对照）：矩锚 30x10 + NW
    # 偏移方块 gr_poly 四点
    # (-26.5,6.5)..(-16.5,16.5) 描边
    # 宽 2 fill solid。硬编码坐标推
    # 导：块中心 (-21.5,11.5)、半宽
    # 5+描边半宽 1 => 实心外廓
    # -27.5..-15.5/5.5..17.5，舌探针
    # 半径 2：北舌心 (-21.5,20) 距
    # 北边 17.5 为 2.5-2=0.5；西舌
    # 心 (-30,11.5) 距西边 -27.5 同
    # 理 0.5；矩锚底舌心 (0,-7.5)、
    # 东舌心 (17.5,0) 距锚边
    # (y=-5/x=15) 同理 0.5；块心实
    # 心精确 -2（fill none 腔心舌
    # 2.0 对照）；宽描边 4 北舌外
    # 移、原舌心精确 -0.5，零宽
    # solid 仍成块，旋转 90° 块随转
    # 至 SW、矩锚转 10x30。矩判别探
    # 针：锚角舌心 (-15,5) 精确 -2
    # （oval 锚则正小量，YP 对照）。
    # 元素 type 有序断言，文件解析
    # 零 unknown、十元素并补 type 序
    # 与整体 bbox 几何断言，文件尺
    # 寸与内存口径同 mm 值。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, 6.5),
                         (-16.5, 6.5),
                         (-16.5, 16.5),
                         (-26.5, 16.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert len(els) == 10
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    # 精确负 gap 几何依据（同 YR）：
    # 舌心落多边形实心铜内恒返 -舌
    # 半径 -2、与埋入深度无关，块
    # 心/锚角/旋转块心同此；舌心在
    # 铜外穿入返穿深负值（宽描边
    # 原北舌心精确 -0.5）。
    assert abs(min_gap(els, (-21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    # 矩判别探针：锚角舌心精确 -2，
    # oval 锚则为正小量（YP 对照）。
    assert abs(min_gap(els, (-15.0, 5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 SW，南舌
    # 0.5、块心精确 -2，矩锚转
    # 10x30 底舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + NW 偏移
    # gr_poly fill solid 描边零
    # unknown，十元素，unknown 键不虚
    # 构。尺寸与内存口径同 mm 值
    # （30x10 mil 矩锚、方块
    # -26.5..-16.5/6.5..16.5 mil、描
    # 边 2 mil）。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_poly (pts '
        '(xy -0.6731 0.1651) '
        '(xy -0.4191 0.1651) '
        '(xy -0.4191 0.4191) '
        '(xy -0.6731 0.4191)) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    # 文件侧元素类型/bbox 几何断言
    # （同 YP/YQ/YR 口径）：整体 bbox
    # -27.5..15/-5..17.5。
    fels = board.to_check3_elements()
    assert [type(el).__name__ for el in fels] == [
        "Polygon", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    fxs, fys = [], []
    for el in fels:
        # 显式类型判断（同 YR）：不靠
        # hasattr 猜元素形状，未知类型
        # 直接断言失败。
        if isinstance(el, check3_mod.Polygon):
            fxs += [q[0] for q in el.points]
            fys += [q[1] for q in el.points]
        elif isinstance(el, check3_mod.Circle):
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
        else:
            raise AssertionError(type(el))
    assert abs(min(fxs) + 27.5) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 17.5) < 1e-9


def test_yt_annulus_custom_anchor_rect_gr_circle_nw_offset_fill_solid_gap():
    # Round YT：check3 anchor rect 与
    # gr_circle fill solid NW 偏移舌形
    # gap。几何 sound pin 锁定（XO 为同
    # 锚同图元 NE 面、YL 为 oval 锚同
    # 图元 NW 面、YS 为同锚 gr_poly NW
    # 面，本轮 NW 镜像防方向符号漂
    # 移）：矩锚 30x10 + NW 偏移圆盘
    # center (-21.5,11.5) r5 描边宽 2
    # fill solid。硬编码坐标推导：实心
    # 外缘 r5+描边半宽 1=6，舌探针半
    # 径 2：北舌心 (-21.5,20) 距盘顶
    # 17.5 为 2.5-2=0.5；西舌心
    # (-30,11.5) 距盘西缘 -27.5 同理
    # 0.5；NW 对角舌心圆心 +
    # (-8.5,8.5)/sqrt2 距外缘为
    # 8.5-6-2=0.5；矩锚底舌心
    # (0,-7.5)、东舌心 (17.5,0) 距锚
    # 边同理 0.5；盘心实心精确 -2
    # （fill none 环心舌 2.0 对照）；
    # 宽描边 4 北舌外移、原舌心精确
    # -0.5，零宽 solid 仍成盘 r5，旋
    # 转 90° 盘随转至 SW、矩锚转
    # 10x30。矩判别探针：锚角舌心
    # (-15,5) 精确 -2（oval 锚则正小
    # 量，YL 对照）。元素 type/盘心/半
    # 径/包围盒逐项断言，文件解析零
    # unknown、二元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(-21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(els[1].center[0] + 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    diag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-21.5 - diag, 11.5 + diag))
        - 0.5) < 1e-9
    # 精确负 gap 几何依据（同 YR）：
    # 舌心落铜内恒返 -舌半径 -2，盘
    # 心/锚角/旋转盘心同此；舌心在铜
    # 外穿入返穿深负值（宽描边原北舌
    # 心精确 -0.5）。
    assert abs(min_gap(els, (-21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    # 矩判别探针：锚角舌心精确 -2，
    # oval 锚则为正小量（YL 对照）。
    assert abs(min_gap(els, (-15.0, 5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：盘随转至 SW，南舌
    # 0.5、盘心精确 -2，矩锚转 10x30
    # 顶舌 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + NW 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚
    # 构，包围盒/盘心/半径同内存口径
    # mm 值。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_circle '
        '(center -0.5461 0.2921) '
        '(end -0.6731 0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2
    fels = board.to_check3_elements()
    fxs = [p[0] for p in fels[0].points]
    fys = [p[1] for p in fels[0].points]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9
    assert abs(fels[1].center[0] + 21.5) < 1e-9
    assert abs(fels[1].center[1] - 11.5) < 1e-9
    assert abs(fels[1].radius - 6.0) < 1e-9


def test_yu_annulus_custom_anchor_rect_gr_circle_se_offset_fill_solid_gap():
    # Round YU：check3 anchor rect 与
    # gr_circle fill solid SE 偏移舌形
    # gap。几何 sound pin 锁定（YT 为同
    # 锚同图元 NW 面、YL 为 oval 锚同
    # 图元 SE 面、YR 为同锚 gr_poly SE
    # 面，本轮 SE 镜像防方向符号漂
    # 移、四向闭合）：矩锚 30x10 + SE
    # 偏移圆盘 center (21.5,-11.5) r5
    # 描边宽 2 fill solid。硬编码坐标推
    # 导：实心外缘 r5+描边半宽 1=6，
    # 舌探针半径 2：南舌心
    # (21.5,-20) 距盘底 -17.5 为
    # 2.5-2=0.5；东舌心 (30,-11.5)
    # 距盘东缘 27.5 同理 0.5；SE 对角
    # 舌心圆心 +(8.5,-8.5)/sqrt2 距外
    # 缘为 8.5-6-2=0.5；矩锚顶舌心
    # (0,7.5)、西舌心 (-17.5,0) 距锚
    # 边同理 0.5；盘心实心精确 -2
    # （fill none 环心舌 2.0 对照）；
    # 宽描边 4 南舌外移、原舌心精确
    # -0.5，零宽 solid 仍成盘 r5，旋
    # 转 90° 盘随转至 NE、矩锚转
    # 10x30。矩判别探针：锚角舌心
    # (15,-5) 精确 -2（oval 锚则正小
    # 量，YL 对照）。元素 type/盘心/半
    # 径/包围盒逐项断言，文件解析零
    # unknown、二元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(21.5 / mil,
                               -11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    xs = [p[0] for p in els[0].points]
    ys = [p[1] for p in els[0].points]
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(els[1].center[0] - 21.5) < 1e-9
    assert abs(els[1].center[1] + 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9
    diag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (21.5 + diag, -11.5 - diag))
        - 0.5) < 1e-9
    # 精确负 gap 几何依据（同 YR）：舌
    # 心落铜内恒返 -舌半径 -2，盘心/
    # 锚角/旋转盘心同此；舌心在铜外穿
    # 入返穿深负值（宽描边原南舌心精
    # 确 -0.5）。
    assert abs(min_gap(els, (21.5, -11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    # 矩判别探针：锚角舌心精确 -2，
    # oval 锚则为正小量（YL 对照）。
    assert abs(min_gap(els, (15.0, -5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (21.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (21.5, -11.5))
               + 2.0) < 1e-9
    # 旋转 90°：盘随转至 NE，北舌
    # 0.5、盘心精确 -2，矩锚转 10x30
    # 顶舌 0.5。旋转后盘心/半径/锚包
    # 围盒逐项断言（YU 交叉残留）：
    # 盘心转 (11.5,21.5)、半径仍 6，
    # 锚包围盒 x-5..5/y-15..15。
    els = elements(angle=90.0)
    assert abs(els[1].center[0] - 11.5) < 1e-9
    assert abs(els[1].center[1] - 21.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    rxs = [p[0] for p in els[0].points]
    rys = [p[1] for p in els[0].points]
    assert abs(min(rxs) + 5.0) < 1e-9
    assert abs(max(rxs) - 5.0) < 1e-9
    assert abs(min(rys) + 15.0) < 1e-9
    assert abs(max(rys) - 15.0) < 1e-9
    assert abs(min_gap(els, (11.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, 21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor rect + SE 偏移
    # gr_circle fill solid 描边零
    # unknown，二元素，unknown 键不虚
    # 构，包围盒/盘心/半径同内存口径
    # mm 值。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_circle '
        '(center 0.5461 -0.2921) '
        '(end 0.6731 -0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    assert len(board.to_check3_elements()) == 2
    fels = board.to_check3_elements()
    fxs = [p[0] for p in fels[0].points]
    fys = [p[1] for p in fels[0].points]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9
    assert abs(fels[1].center[0] - 21.5) < 1e-9
    assert abs(fels[1].center[1] + 11.5) < 1e-9
    assert abs(fels[1].radius - 6.0) < 1e-9


def test_yv_annulus_custom_anchor_rect_gr_arc_se_offset_fill_solid_gap():
    # Round YV：check3 anchor rect 与
    # gr_arc fill solid SE 偏移舌形
    # gap 精确 pin。几何同 YH 面（矩
    # 锚 30x10 + SE 偏移四分之一弧
    # center (30,-20) r10 描边宽 2，
    # 实心扇区在圆心 SW 象限），本轮
    # 补 YH 弱断言：内存元素精确二十
    # （锚 Polygon + 两端帽 Circle +
    # 扇区十七 Polygon，非 els[3:] 空
    # 真空断言）、矩判别探针锚角舌心
    # (15,-5) 精确 -2（oval 锚则正小
    # 量）、fill none 精确十九元素圆
    # 心舌约 6.99 对照、文件解析同 mm
    # 几何精确二十元素 + 包围盒/端帽
    # 几何断言（非 >2 烟雾断言）。硬
    # 编码坐标推导同 YH：端帽半径
    # 1、舌探针半径 2，西端帽舌心
    # (16.5,-20) 距帽心 (20,-20) 为
    # 3.5-1-2=0.5；南端帽舌心
    # (30,-33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (-13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；
    # 锚西/北舌心 (-17.5,0)/(0,7.5)
    # 距矩边 0.5；圆心与扇区内舌精
    # 确 -2（舌心落铜内恒返 -舌半
    # 径）。宽描边 4 西舌外移、零宽
    # solid 仍成扇区二元素，旋转
    # 90° 矩转竖弧随转至 NE。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, -20.0),
                         (30.0 - diag,
                          -20.0 - diag),
                         (30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, -20.0),
                    (30.0, -30.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    # 圆心/扇区内舌/锚角精确负 gap
    # （舌心落铜内恒返 -舌半径 -2；
    # 锚角为矩判别探针，oval 锚则正
    # 小量）。
    assert abs(min_gap(els, (30.0, -20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, -27.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (15.0, -5.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (30.0, -20.0)) < 7.0
    # 宽描边 4 西舌外移至 15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，西舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (15.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (30.0, -20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, -20.0))
               + 2.0) < 1e-9
    # 旋转 90°：矩长轴转竖、弧圆心转
    # (20,30)，精确二十元素，西/东端
    # 帽与锚底/侧舌精确 0.5，圆心精
    # 确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor rect 横长 + SE
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (0.508,-0.508) mid
    # (0.5823948776,-0.6876051224)
    # end (0.762,-0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -15..31/-31..5 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc '
        '(start 0.508 -0.508) '
        '(mid 0.5823948776 '
        '-0.6876051224) '
        '(end 0.762 -0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(20.0, -20.0),
                     (30.0, -30.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 31.0) < 1e-9
    assert abs(min(fys) + 31.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_yw_annulus_custom_anchor_oval_gr_arc_se_offset_fill_solid_gap():
    # Round YW：check3 anchor oval 与
    # gr_arc fill solid SE 偏移舌形
    # gap 精确 pin。几何同 YI 面（横
    # 长胶囊 30x10 + SE 偏移四分之一
    # 弧 center (30,-20) r10 描边宽
    # 2，实心扇区在圆心 SW 象限），
    # 本轮同 YV 精确口径补 YI 弱断
    # 言：内存元素精确二十（胶囊
    # Polygon + 两端帽 Circle + 扇区
    # 十七 Polygon，非 els[3:] 空真空
    # 断言）、oval 判别探针锚角舌心
    # (15,-5) 正小量（rect 锚则精确
    # -2）、fill none 精确十九元素圆
    # 心舌约 6.99 对照、文件解析同 mm
    # 几何精确二十元素 + 包围盒/端帽
    # 几何断言（非只计数烟雾断言）。
    # 硬编码坐标推导同 YI：端帽半径
    # 1、舌探针半径 2，西端帽舌心
    # (16.5,-20) 距帽心 (20,-20) 为
    # 3.5-1-2=0.5；南端帽舌心
    # (30,-33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (-13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；
    # 胶囊东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距
    # 胶囊外廓 0.5；圆心与扇区内舌精
    # 确 -2。宽描边 4 西舌外移、零宽
    # solid 仍成扇区二元素，旋转
    # 90° 胶囊转竖弧随转至 NE。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, -20.0),
                         (30.0 - diag,
                          -20.0 - diag),
                         (30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, -20.0),
                    (30.0, -30.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针锚角舌心 (15,-5)
    # 胶囊 gap sqrt(50)-7=0.071068
    # （胶囊多边形采样实测约
    # 0.090），rect 锚则精确 -2，正
    # 负判别锚形；圆心/扇区内舌精确
    # 负 gap（舌心落铜内恒返 -舌半
    # 径 -2）。
    assert 0.07 < min_gap(
        els, (15.0, -5.0)) < 0.10
    assert abs(min_gap(els, (30.0, -20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, -27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (30.0, -20.0)) < 7.0
    # 宽描边 4 西舌外移至 15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，西舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (15.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (30.0, -20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, -20.0))
               + 2.0) < 1e-9
    # 旋转 90°：胶囊长轴转竖、弧圆心
    # 转 (20,30)，精确二十元素，西/
    # 东端帽与胶囊底/侧舌精确 0.5，
    # 圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor oval 横长 + SE
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (0.508,-0.508) mid
    # (0.5823948776,-0.6876051224)
    # end (0.762,-0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -15..31/-31..5 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc '
        '(start 0.508 -0.508) '
        '(mid 0.5823948776 '
        '-0.6876051224) '
        '(end 0.762 -0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(20.0, -20.0),
                     (30.0, -30.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 31.0) < 1e-9
    assert abs(min(fys) + 31.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_yx_annulus_custom_anchor_oval_gr_arc_nw_offset_fill_solid_gap():
    # Round YX：check3 anchor oval 与
    # gr_arc fill solid NW 偏移舌形
    # gap 精确 pin。几何同 YK 面（横
    # 长胶囊 30x10 + NW 偏移四分之一
    # 弧 center (-30,20) r10 描边宽
    # 2，实心扇区在圆心 NE 象限），
    # 本轮同 YV/YW 精确口径补 YK 弱
    # 断言：内存元素精确二十（胶囊
    # Polygon + 两端帽 Circle + 扇区
    # 十七 Polygon，非 els[3:] 空真空
    # 断言）、oval 判别探针锚角舌心
    # (-15,5) 正小量（rect 锚则精确
    # -2）、fill none 精确十九元素圆
    # 心舌约 6.99 对照、文件解析同 mm
    # 几何精确二十元素 + 包围盒/端帽
    # 几何断言（非只计数烟雾断言）。
    # 硬编码坐标推导同 YK：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,20) 距帽心 (-20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (-30,33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (13.5,13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；
    # 胶囊东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距
    # 胶囊外廓 0.5；圆心与扇区内舌精
    # 确 -2。宽描边 4 东舌外移、零宽
    # solid 仍成扇区二元素，旋转
    # 90° 胶囊转竖弧随转至 SW。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, 20.0),
                         (-30.0 + diag,
                          20.0 + diag),
                         (-30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, 30.0),
                    (-20.0, 20.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针锚角舌心 (-15,5)
    # 胶囊 gap sqrt(50)-7=0.071068
    # （胶囊多边形采样实测约
    # 0.090），rect 锚则精确 -2，正
    # 负判别锚形；圆心/扇区内舌精确
    # 负 gap（舌心落铜内恒返 -舌半
    # 径 -2）。
    assert 0.07 < min_gap(
        els, (-15.0, 5.0)) < 0.10
    assert abs(min_gap(els, (-30.0, 20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-23.0, 27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (-30.0, 20.0)) < 7.0
    # 宽描边 4 东舌外移至 -15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，东舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, 20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-30.0, 20.0))
               + 2.0) < 1e-9
    # 旋转 90°：胶囊长轴转竖、弧圆心
    # 转 (-20,-30)，精确二十元素，北/
    # 西端帽与胶囊底/侧舌精确 0.5，
    # 圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (-20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor oval 横长 + NW
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (-0.508,0.508) mid
    # (-0.5823948776,0.6876051224)
    # end (-0.762,0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -31..15/-5..31 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc '
        '(start -0.508 0.508) '
        '(mid -0.5823948776 '
        '0.6876051224) '
        '(end -0.762 0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(-30.0, 30.0),
                     (-20.0, 20.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 31.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 31.0) < 1e-9


def test_yy_annulus_custom_anchor_oval_gr_arc_sw_offset_fill_solid_gap():
    # Round YY：check3 anchor oval 与
    # gr_arc fill solid SW 偏移舌形
    # gap 精确 pin。几何同 YJ 面（横
    # 长胶囊 30x10 + SW 偏移四分之一
    # 弧 center (-30,-20) r10 描边宽
    # 2，实心扇区在圆心 SE 象限），
    # 本轮同 YV/YW/YX 精确口径补 YJ 弱
    # 断言：内存元素精确二十（胶囊
    # Polygon + 两端帽 Circle + 扇区
    # 十七 Polygon，非 els[3:] 空真空
    # 断言）、oval 判别探针锚角舌心
    # (-15,-5) 正小量（rect 锚则精确
    # -2）、fill none 精确十九元素圆
    # 心舌约 6.99 对照、文件解析同 mm
    # 几何精确二十元素 + 包围盒/端帽
    # 几何断言（非只计数烟雾断言）。
    # 硬编码坐标推导同 YJ：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,-20) 距帽心 (-20,-20) 为
    # 3.5-1-2=0.5；南端帽舌心
    # (-30,-33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；
    # 胶囊东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距
    # 胶囊外廓 0.5；圆心与扇区内舌精
    # 确 -2。宽描边 4 东舌外移、零宽
    # solid 仍成扇区二元素，旋转
    # 90° 胶囊转竖弧随转至 SE。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag,
                          -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0),
                    (-20.0, -20.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针锚角舌心 (-15,-5)
    # 胶囊 gap sqrt(50)-7=0.071068
    # （胶囊多边形采样实测约
    # 0.090），rect 锚则精确 -2，正
    # 负判别锚形；圆心/扇区内舌精确
    # 负 gap（舌心落铜内恒返 -舌半
    # 径 -2）。
    assert 0.07 < min_gap(
        els, (-15.0, -5.0)) < 0.10
    assert abs(min_gap(els, (-30.0, -20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-23.0, -27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (-30.0, -20.0)) < 7.0
    # 宽描边 4 东舌外移至 -15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，东舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, -20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-30.0, -20.0))
               + 2.0) < 1e-9
    # 旋转 90°：胶囊长轴转竖、弧圆心
    # 转 (20,-30)，精确二十元素，北/
    # 东端帽与胶囊底/侧舌精确 0.5，
    # 圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor oval 横长 + SW
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (-0.508,-0.508) mid
    # (-0.5823948776,-0.6876051224)
    # end (-0.762,-0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -31..15/-31..5 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc '
        '(start -0.508 -0.508) '
        '(mid -0.5823948776 '
        '-0.6876051224) '
        '(end -0.762 -0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(-30.0, -30.0),
                     (-20.0, -20.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 31.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 31.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_yz_annulus_custom_anchor_oval_gr_arc_ne_offset_fill_solid_gap():
    # Round YZ：check3 anchor oval 与
    # gr_arc fill solid NE 偏移舌形
    # gap 精确 pin。几何同 XR 面（横
    # 长胶囊 30x10 + NE 偏移四分之一
    # 弧 center (30,20) r10 描边宽
    # 2，实心扇区在圆心 NW 象限），
    # 本轮同 YV/YW/YX/YY 精确口径补
    # XR 弱断言：内存元素精确二十
    # （胶囊 Polygon + 两端帽 Circle
    # + 扇区十七 Polygon，非 els[3:]
    # 空真空断言）、oval 判别探针锚
    # 角舌心 (15,5) 正小量（rect 锚
    # 则精确 -2）、fill none 精确十
    # 九元素圆心舌约 6.99 对照、文件
    # 解析同 mm 几何精确二十元素 +
    # 包围盒/端帽几何断言（非 XR 的
    # ÷10 异几何烟雾断言）。硬编码坐
    # 标推导同 XR：端帽半径 1、舌探
    # 针半径 2，西端帽舌心 (16.5,20)
    # 距帽心 (20,20) 为 3.5-1-2=0.5；
    # 北端帽舌心 (30,33.5) 同理
    # 0.5；对角外壁舌心圆心 +
    # (-13.5,+13.5)/sqrt2 距外缘 r11
    # 为 13.5-11-2=0.5；胶囊东/西/
    # 北/南舌心 (17.5,0)/(-17.5,0)/
    # (0,7.5)/(0,-7.5) 距胶囊外廓
    # 0.5；圆心与扇区内舌精确 -2。
    # 宽描边 4 西舌外移、零宽 solid
    # 仍成扇区二元素，旋转 90° 胶囊
    # 转竖弧随转至 NW。oval×gr_arc
    # 四向精确 pin 至此闭合。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, 20.0),
                         (30.0 - diag,
                          20.0 + diag),
                         (30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, 20.0),
                    (30.0, 30.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # oval 判别探针锚角舌心 (15,5)
    # 胶囊 gap sqrt(50)-7=0.071068
    # （胶囊多边形采样实测约
    # 0.090），rect 锚则精确 -2，正
    # 负判别锚形；圆心/扇区内舌精确
    # 负 gap（舌心落铜内恒返 -舌半
    # 径 -2）。
    assert 0.07 < min_gap(
        els, (15.0, 5.0)) < 0.10
    assert abs(min_gap(els, (30.0, 20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, 27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (30.0, 20.0)) < 7.0
    # 宽描边 4 西舌外移至 15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，西舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (15.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (30.0, 20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, 20.0))
               + 2.0) < 1e-9
    # 旋转 90°：胶囊长轴转竖、弧圆心
    # 转 (-20,30)，精确二十元素，南/
    # 西端帽与胶囊顶/侧舌精确 0.5，
    # 圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (-20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, 30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor oval 横长 + NE
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (0.508,0.508) mid
    # (0.5823948776,0.6876051224)
    # end (0.762,0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -15..31/-5..31 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_arc '
        '(start 0.508 0.508) '
        '(mid 0.5823948776 '
        '0.6876051224) '
        '(end 0.762 0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(20.0, 20.0),
                     (30.0, 30.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 31.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 31.0) < 1e-9


def test_za_annulus_custom_anchor_rect_gr_arc_ne_offset_fill_solid_gap():
    # Round ZA：check3 anchor rect 与
    # gr_arc fill solid NE 偏移舌形
    # gap 精确 pin。几何同 XP 面（矩
    # 锚 30x10 + NE 偏移四分之一弧
    # center (30,20) r10 描边宽 2，
    # 实心扇区在圆心 NW 象限），本轮
    # 同 YV/YW/YX/YY/YZ 精确口径补
    # XP 弱断言：内存元素精确二十
    # （矩 Polygon + 两端帽 Circle +
    # 扇区十七 Polygon，非 els[3:]
    # 空真空断言）、rect 判别探针锚
    # 角舌心 (15,5) 精确 -2（oval 锚
    # 则正小量，见 YZ）、fill none
    # 精确十九元素圆心舌约 6.99 对
    # 照、文件解析同 mm 几何精确二
    # 十元素 + 包围盒/端帽几何断言
    # （非 XP 的异几何烟雾断言）。硬
    # 编码坐标推导同 XP：端帽半径
    # 1、舌探针半径 2，西端帽舌心
    # (16.5,20) 距帽心 (20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (30,33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (-13.5,+13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；
    # 矩东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距
    # 矩边 0.5；圆心与扇区内舌精确
    # -2。宽描边 4 西舌外移、零宽
    # solid 仍成扇区二元素，旋转
    # 90° 矩转竖弧随转至 NW。
    # rect×gr_arc 四向精确 pin 至此
    # 闭合（YV SE/YH 弱断言面同几
    # 何已精确、YW/YX/YY/YZ oval 四
    # 向、ZA rect NE）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, 20.0),
                         (30.0 - diag,
                          20.0 + diag),
                         (30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, 20.0),
                    (30.0, 30.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # rect 判别探针锚角舌心 (15,5)
    # 落矩角铜内精确 -2（oval 锚则
    # 正小量约 0.09，见 YZ），正负
    # 判别锚形；圆心/扇区内舌精确负
    # gap（舌心落铜内恒返 -舌半径
    # -2）。
    assert abs(min_gap(els, (15.0, 5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (30.0, 20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, 27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (30.0, 20.0)) < 7.0
    # 宽描边 4 西舌外移至 15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，西舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (15.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (30.0, 20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (16.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, 20.0))
               + 2.0) < 1e-9
    # 旋转 90°：矩长轴转竖、弧圆心
    # 转 (-20,30)，精确二十元素，南/
    # 西端帽与矩顶/侧舌精确 0.5，圆
    # 心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (-20.0, 16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, 30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor rect 横长 + NE
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (0.508,0.508) mid
    # (0.5823948776,0.6876051224)
    # end (0.762,0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -15..31/-5..31 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc '
        '(start 0.508 0.508) '
        '(mid 0.5823948776 '
        '0.6876051224) '
        '(end 0.762 0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(20.0, 20.0),
                     (30.0, 30.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 15.0) < 1e-9
    assert abs(max(fxs) - 31.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 31.0) < 1e-9


def test_zb_annulus_custom_anchor_rect_gr_arc_nw_offset_fill_solid_gap():
    # Round ZB：check3 anchor rect 与
    # gr_arc fill solid NW 偏移舌形
    # gap 精确 pin。几何为 ZA NE 面
    # 镜像（矩锚 30x10 + NW 偏移四
    # 分之一弧 center (-30,20) r10
    # 描边宽 2，实心扇区在圆心 NE
    # 象限），同 YV/YW/YX/YY/YZ/ZA
    # 精确口径：内存元素精确二十
    # （矩 Polygon + 两端帽 Circle +
    # 扇区十七 Polygon，非 els[3:]
    # 空真空断言）、rect 判别探针锚
    # 角舌心 (-15,5) 精确 -2（oval
    # 锚则正小量）、fill none 精确十
    # 九元素圆心舌约 6.99 对照、文
    # 件解析同 mm 几何精确二十元素
    # + 包围盒/端帽几何断言。硬编码
    # 坐标推导同 ZA 镜像：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,20) 距帽心 (-20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (-30,33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (+13.5,+13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5；
    # 矩东/西/北/南舌心 (17.5,0)/
    # (-17.5,0)/(0,7.5)/(0,-7.5) 距
    # 矩边 0.5；圆心与扇区内舌精确
    # -2。宽描边 4 东舌外移、零宽
    # solid 仍成扇区二元素，旋转
    # 90° 矩转竖弧随转至 SW。
    # rect×gr_arc 精确 pin 已有三向
    # （YV SE、ZA NE、ZB NW），SW
    # 待 ZC 补 pin 后四向闭合。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, 20.0),
                         (-30.0 + diag,
                          20.0 + diag),
                         (-30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, 30.0),
                    (-20.0, 20.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # rect 判别探针锚角舌心 (-15,5)
    # 落矩角铜内精确 -2（oval 锚则
    # 正小量，ZA 镜像口径），正负判
    # 别锚形；圆心/扇区内舌精确负
    # gap（舌心落铜内恒返 -舌半径
    # -2）。
    assert abs(min_gap(els, (-15.0, 5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-30.0, 20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-23.0, 27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (-30.0, 20.0)) < 7.0
    # 宽描边 4 东舌外移至 -15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，东舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, 20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-30.0, 20.0))
               + 2.0) < 1e-9
    # 旋转 90°：矩长轴转竖、弧圆心
    # 转 (-20,-30)，精确二十元素，
    # 北/西端帽与矩顶/侧舌精确
    # 0.5，圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (-20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor rect 横长 + NW
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (-0.508,0.508) mid
    # (-0.5823948776,0.6876051224)
    # end (-0.762,0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -31..15/-5..31 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc '
        '(start -0.508 0.508) '
        '(mid -0.5823948776 '
        '0.6876051224) '
        '(end -0.762 0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(-30.0, 30.0),
                     (-20.0, 20.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 31.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 31.0) < 1e-9


def test_zc_annulus_custom_anchor_rect_gr_arc_sw_offset_fill_solid_gap():
    # Round ZC：check3 anchor rect 与
    # gr_arc fill solid SW 偏移舌形
    # gap 精确 pin。几何为 ZB NW 面
    # 镜像（矩锚 30x10 + SW 偏移四
    # 分之一弧 center (-30,-20) r10
    # 描边宽 2，实心扇区在圆心 SE
    # 象限），同 YV/YW/YX/YY/YZ/ZA/
    # ZB 精确口径：内存元素精确二十
    # （矩 Polygon + 两端帽 Circle +
    # 扇区十七 Polygon，非 els[3:]
    # 空真空断言）、rect 判别探针锚
    # 角舌心 (-15,-5) 精确 -2（oval
    # 锚则正小量）、fill none 精确十
    # 九元素圆心舌约 6.99 对照、文
    # 件解析同 mm 几何精确二十元素
    # + 包围盒/端帽几何断言。硬编码
    # 坐标推导同 ZB 镜像：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,-20) 距帽心 (-20,-20)
    # 为 3.5-1-2=0.5；南端帽舌心
    # (-30,-33.5) 同理 0.5；对角外
    # 壁舌心圆心 + (+13.5,-13.5)/
    # sqrt2 距外缘 r11 为
    # 13.5-11-2=0.5；矩东/西/北/南
    # 舌心 (17.5,0)/(-17.5,0)/
    # (0,7.5)/(0,-7.5) 距矩边 0.5；
    # 圆心与扇区内舌精确 -2。宽描边
    # 4 东舌外移、零宽 solid 仍成扇
    # 区二元素，旋转 90° 矩转竖弧随
    # 转至 SE。rect×gr_arc 四向精
    # 确 pin 至此闭合（YV SE、ZA
    # NE、ZB NW、ZC SW）。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag,
                          -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="rect",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    caps = sorted(
        el.center for el in els
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0),
                    (-20.0, -20.0)]
    assert all(
        el.radius == 1.0 for el in els
        if type(el).__name__ == "Circle")
    xs = [pt[0] for pt in els[0].points]
    ys = [pt[1] for pt in els[0].points]
    assert abs(max(xs) - 15.0) < 1e-9
    assert abs(min(xs) + 15.0) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # rect 判别探针锚角舌心 (-15,-5)
    # 落矩角铜内精确 -2（oval 锚则
    # 正小量，ZB 镜像口径），正负判
    # 别锚形；圆心/扇区内舌精确负
    # gap（舌心落铜内恒返 -舌半径
    # -2）。
    assert abs(min_gap(els, (-15.0, -5.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-30.0, -20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-23.0, -27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (-30.0, -20.0)) < 7.0
    # 宽描边 4 东舌外移至 -15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素，东舌
    # 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, -20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Polygon", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-30.0, -20.0))
               + 2.0) < 1e-9
    # 旋转 90°：矩长轴转竖、弧圆心
    # 转 (20,-30)，精确二十元素，
    # 东/南端帽与矩顶/侧舌精确
    # 0.5，圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor rect 横长 + SW
    # 偏移 gr_arc fill solid 同 mm 几
    # 何（size 0.762x0.254、弧 start
    # (-0.508,-0.508) mid
    # (-0.5823948776,-0.6876051224)
    # end (-0.762,-0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -31..15/-31..5 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor rect)) '
        '(primitives (gr_arc '
        '(start -0.508 -0.508) '
        '(mid -0.5823948776 '
        '-0.6876051224) '
        '(end -0.762 -0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "rect"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Polygon", "Circle", "Circle"] \
        + ["Polygon"] * 17
    fcaps = sorted(
        el.center for el in fels
        if type(el).__name__ == "Circle")
    assert fcaps == [(-30.0, -30.0),
                     (-20.0, -20.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 31.0) < 1e-9
    assert abs(max(fxs) - 15.0) < 1e-9
    assert abs(min(fys) + 31.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_zd_annulus_custom_anchor_circle_gr_arc_se_offset_fill_solid_gap():
    # Round ZD：check3 anchor circle 与
    # gr_arc fill solid SE 偏移舌形
    # gap 精确 pin。几何为 XQ NE 面镜
    # 像（锚圆短边半径 5 + SE 偏移四
    # 分之一弧 center (30,-20) r10 描
    # 边宽 2，实心扇区在圆心 SW 象
    # 限），同 YV/YW/YX/YY/YZ/ZA/ZB/
    # ZC 精确口径补 XQ 弱断言（元素
    # els[3:] 空真空、圆心只判负号、
    # 文件解析除十 fixture 且只判大
    # 于二）：内存元素精确二十（锚圆
    # Circle + 两端帽 Circle + 扇区十
    # 七 Polygon），西/南端帽舌心、
    # 对角外壁舌心、锚圆顶/西/东/底
    # 舌心精确 0.5，锚圆对角舌心
    # (7.5/sqrt2,-7.5/sqrt2) 精确
    # 0.5 为 circle 判别探针（rect/
    # oval 锚则负 gap），圆心/扇区内
    # 舌精确 -2；fill none 精确十九
    # 元素、圆心舌距弧带内缘约 6.99
    # 区间对照；宽描边 4 西舌外移精
    # 确二十元素、零宽 solid 二元素，
    # 旋转 90° 精确二十元素、弧随转
    # 至 NE。元素 type 序/端帽/锚圆
    # 逐项断言，文件解析同 mm 几何
    # （size 0.762x0.254、弧三点与描
    # 边宽 0.0508）零 unknown、精确
    # 二十元素并补包围盒 -5..31/
    # -31..5 与端帽几何断言。硬编码
    # 坐标推导同 XQ 镜像：端帽半径
    # 1、舌探针半径 2，西端帽舌心
    # (16.5,-20) 距帽心 (20,-20) 为
    # 3.5-1-2=0.5；南端帽舌心
    # (30,-33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (-13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((20.0, -20.0),
                         (30.0 - diag,
                          -20.0 - diag),
                         (30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Circle", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(20.0, -20.0),
                    (30.0, -30.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (30.0 - diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # circle 判别探针锚圆对角舌心距
    # 圆心 7.5 精确 0.5（rect 角铜/
    # oval 胶囊则舌心落铜内负 gap），
    # 正负判别锚形；圆心/扇区内舌精
    # 确负 gap（舌心落铜内恒返 -舌
    # 半径 -2）。
    diag_anchor = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (diag_anchor, -diag_anchor))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (23.0, -27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (30.0, -20.0)) < 7.0
    # 宽描边 4 西舌外移至 15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素（锚圆 + 扇
    # 区），西舌 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (15.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (30.0, -20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (30.0, -20.0))
               + 2.0) < 1e-9
    # 旋转 90°：弧圆心转 (20,30)，精
    # 确二十元素，南/东端帽（相对弧
    # 圆心方位）与锚圆顶舌精确 0.5，
    # 圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, 30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor circle 横长 +
    # SE 偏移 gr_arc fill solid 同 mm
    # 几何（size 0.762x0.254、弧
    # start (0.508,-0.508) mid
    # (0.5823948776,-0.6876051224)
    # end (0.762,-0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -5..31/-31..5 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_arc '
        '(start 0.508 -0.508) '
        '(mid 0.5823948776 '
        '-0.6876051224) '
        '(end 0.762 -0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Circle", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert abs(fels[0].radius - 5.0) < 1e-9
    assert fels[0].center == (0.0, 0.0)
    fcaps = sorted(
        el.center for el in fels[1:]
        if type(el).__name__ == "Circle")
    assert fcaps == [(20.0, -20.0),
                     (30.0, -30.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 5.0) < 1e-9
    assert abs(max(fxs) - 31.0) < 1e-9
    assert abs(min(fys) + 31.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9



def test_ze_annulus_custom_anchor_circle_gr_arc_nw_offset_fill_solid_gap():
    # Round ZE：check3 anchor circle 与
    # gr_arc fill solid NW 偏移舌形
    # gap 精确 pin。几何为 ZD SE 面
    # 原点镜像（锚圆短边半径 5 + NW
    # 偏移四分之一弧 center (-30,20)
    # r10 描边宽 2，实心扇区在圆心
    # NE 象限），同 YV/YW/YX/YY/YZ/
    # ZA/ZB/ZC/ZD 精确口径：内存元
    # 素精确二十（锚圆 Circle + 两端
    # 帽 Circle + 扇区十七 Polygon），
    # 东/北端帽舌心、对角外壁舌心、
    # 锚圆顶/西/东/底舌心精确 0.5，
    # 锚圆对角舌心
    # (-7.5/sqrt2,7.5/sqrt2) 精确
    # 0.5 为 circle 判别探针（rect/
    # oval 锚则负 gap），圆心/扇区内
    # 舌精确 -2；fill none 精确十九
    # 元素、圆心舌距弧带内缘约 6.99
    # 区间对照；宽描边 4 东舌外移精
    # 确二十元素、零宽 solid 二元素，
    # 旋转 90° 精确二十元素、弧随转
    # 至 SW。元素 type 序/端帽/锚圆
    # 逐项断言，文件解析同 mm 几何
    # （size 0.762x0.254、弧三点与描
    # 边宽 0.0508）零 unknown、精确
    # 二十元素并补包围盒 -31..5/
    # -5..31 与端帽几何断言。硬编码
    # 坐标推导同 ZD 镜像：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,20) 距帽心 (-20,20) 为
    # 3.5-1-2=0.5；北端帽舌心
    # (-30,33.5) 同理 0.5；对角外壁
    # 舌心圆心 + (13.5,13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, 20.0),
                         (-30.0 + diag,
                          20.0 + diag),
                         (-30.0, 30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Circle", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, 30.0),
                    (-20.0, 20.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (-16.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, 20.0 + diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # circle 判别探针锚圆对角舌心距
    # 圆心 7.5 精确 0.5（rect 角铜/
    # oval 胶囊则舌心落铜内负 gap），
    # 正负判别锚形；圆心/扇区内舌精
    # 确负 gap（舌心落铜内恒返 -舌
    # 半径 -2）。
    diag_anchor = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-diag_anchor, diag_anchor))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-23.0, 27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (-30.0, 20.0)) < 7.0
    # 宽描边 4 东舌外移至 -15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素（锚圆 + 扇
    # 区），东舌 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, 20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-16.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-30.0, 20.0))
               + 2.0) < 1e-9
    # 旋转 90°：弧圆心转 (-20,-30)，
    # 精确二十元素，东/南端帽与锚圆顶
    # 舌精确 0.5，圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-20.0, -30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor circle 横长 +
    # NW 偏移 gr_arc fill solid 同 mm
    # 几何（size 0.762x0.254、弧
    # start (-0.508,0.508) mid
    # (-0.5823948776,0.6876051224)
    # end (-0.762,0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -31..5/-5..31 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_arc '
        '(start -0.508 0.508) '
        '(mid -0.5823948776 '
        '0.6876051224) '
        '(end -0.762 0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Circle", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert abs(fels[0].radius - 5.0) < 1e-9
    assert fels[0].center == (0.0, 0.0)
    fcaps = sorted(
        el.center for el in fels[1:]
        if type(el).__name__ == "Circle")
    assert fcaps == [(-30.0, 30.0),
                     (-20.0, 20.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 31.0) < 1e-9
    assert abs(max(fxs) - 5.0) < 1e-9
    assert abs(min(fys) + 5.0) < 1e-9
    assert abs(max(fys) - 31.0) < 1e-9


def test_zf_annulus_custom_anchor_circle_gr_arc_sw_offset_fill_solid_gap():
    # Round ZF：check3 anchor circle 与
    # gr_arc fill solid SW 偏移舌形
    # gap 精确 pin（circle×gr_arc 四
    # 向闭合）。几何为 ZE NW 面 x 轴
    # 镜像（锚圆短边半径 5 + SW 偏
    # 移四分之一弧 center (-30,-20)
    # r10 描边宽 2，实心扇区在圆心
    # SE 象限），同 YV/YW/YX/YY/YZ/
    # ZA/ZB/ZC/ZD/ZE 精确口径：内存
    # 元素精确二十（锚圆 Circle + 两
    # 端帽 Circle + 扇区十七
    # Polygon），东/南端帽舌心、对
    # 角外壁舌心、锚圆顶/西/东/底
    # 舌心精确 0.5，锚圆对角舌心
    # (-7.5/sqrt2,-7.5/sqrt2) 精确
    # 0.5 为 circle 判别探针（rect/
    # oval 锚则负 gap），圆心/扇区内
    # 舌精确 -2；fill none 精确十九
    # 元素、圆心舌距弧带内缘约 6.99
    # 区间对照；宽描边 4 东舌外移精
    # 确二十元素、零宽 solid 二元素，
    # 旋转 90° 精确二十元素、弧随转
    # 至 SE。元素 type 序/端帽/锚圆
    # 逐项断言，文件解析同 mm 几何
    # （size 0.762x0.254、弧三点与描
    # 边宽 0.0508）零 unknown、精确
    # 二十元素并补包围盒 -31..5/
    # -31..5 与端帽几何断言。硬编码
    # 坐标推导同 ZE 镜像：端帽半径
    # 1、舌探针半径 2，东端帽舌心
    # (-16.5,-20) 距帽心 (-20,-20)
    # 为 3.5-1-2=0.5；南端帽舌心
    # (-30,-33.5) 同理 0.5；对角外
    # 壁舌心圆心 + (13.5,-13.5)/sqrt2
    # 距外缘 r11 为 13.5-11-2=0.5。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        diag = 10.0 / math.sqrt(2.0)
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-20.0, -20.0),
                         (-30.0 + diag,
                          -20.0 - diag),
                         (-30.0, -30.0)))
        prim = kicad.CustomPrimitive(
            "gr_arc", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] \
        == ["Circle", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert len(els) == 20
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    caps = sorted(
        el.center for el in els[1:]
        if type(el).__name__ == "Circle")
    assert caps == [(-30.0, -30.0),
                    (-20.0, -20.0)]
    assert all(
        el.radius == 1.0 for el in els[1:]
        if type(el).__name__ == "Circle")
    assert abs(min_gap(els, (-16.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -33.5))
               - 0.5) < 1e-9
    diag = 13.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-30.0 + diag, -20.0 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # circle 判别探针锚圆对角舌心距
    # 圆心 7.5 精确 0.5（rect 角铜/
    # oval 胶囊则舌心落铜内负 gap），
    # 正负判别锚形；圆心/扇区内舌精
    # 确负 gap（舌心落铜内恒返 -舌
    # 半径 -2）。
    diag_anchor = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-diag_anchor, -diag_anchor))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -20.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (-23.0, -27.0))
               + 2.0) < 1e-9
    # fill none：精确十九元素（无扇区
    # 填腔多边形一），圆心舌距弧带内
    # 缘 r9 为 9-2=7（多边形分段采样
    # 实测约 6.99，区间断言）。
    els_none = elements(fill=False)
    assert len(els_none) == 19
    assert 6.9 < min_gap(
        els_none, (-30.0, -20.0)) < 7.0
    # 宽描边 4 东舌外移至 -15.5 处
    # gap 仍 0.5、圆心精确 -2；零宽
    # solid 仍成扇区二元素（锚圆 + 扇
    # 区），东舌 1.5、圆心精确 -2。
    assert len(elements(width=4.0)) == 20
    assert abs(min_gap(elements(width=4.0),
                       (-15.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(elements(width=4.0),
                       (-30.0, -20.0))
               + 2.0) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__
            for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-16.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-30.0, -20.0))
               + 2.0) < 1e-9
    # 旋转 90°：弧圆心转 (20,-30)，
    # 精确二十元素，东/北端帽与锚圆
    # 顶舌精确 0.5，圆心精确 -2。
    els = elements(angle=90.0)
    assert len(els) == 20
    assert abs(min_gap(els, (33.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -16.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (20.0, -30.0))
               + 2.0) < 1e-9
    # 文件解析：anchor circle 横长 +
    # SW 偏移 gr_arc fill solid 同 mm
    # 几何（size 0.762x0.254、弧
    # start (-0.508,-0.508) mid
    # (-0.5823948776,-0.6876051224)
    # end (-0.762,-0.762)、描边宽
    # 0.0508）零 unknown，精确二十元
    # 素，包围盒 -31..5/-31..5 与端
    # 帽同内存口径，unknown 键不虚
    # 构。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) '
        '(net 0 "") (net 1 "GND") '
        '(footprint "X" (layer "F.Cu") '
        '(at 0 0) (pad "1" smd custom '
        '(at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_arc '
        '(start -0.508 -0.508) '
        '(mid -0.5823948776 '
        '-0.6876051224) '
        '(end -0.762 -0.762) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count \
        == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" \
        not in scan
    assert "footprint_unknown_count" not in scan
    fels = board.to_check3_elements()
    assert len(fels) == 20
    assert [type(el).__name__ for el in fels] \
        == ["Circle", "Circle", "Circle"] \
        + ["Polygon"] * 17
    assert abs(fels[0].radius - 5.0) < 1e-9
    assert fels[0].center == (0.0, 0.0)
    fcaps = sorted(
        el.center for el in fels[1:]
        if type(el).__name__ == "Circle")
    assert fcaps == [(-30.0, -30.0),
                     (-20.0, -20.0)]
    fxs = []
    fys = []
    for el in fels:
        if isinstance(el, check3_mod.Polygon):
            fxs += [pt[0] for pt in el.points]
            fys += [pt[1] for pt in el.points]
        else:
            fxs += [el.center[0] - el.radius,
                    el.center[0] + el.radius]
            fys += [el.center[1] - el.radius,
                    el.center[1] + el.radius]
    assert abs(min(fxs) + 31.0) < 1e-9
    assert abs(max(fxs) - 5.0) < 1e-9
    assert abs(min(fys) + 31.0) < 1e-9
    assert abs(max(fys) - 5.0) < 1e-9


def test_zg_annulus_custom_anchor_circle_gr_poly_sw_offset_fill_solid_gap():
    # Round ZG：check3 anchor circle 与
    # gr_poly fill solid SW 偏移舌形
    # gap 精确 pin（几何为 XI NE 面
    # 双轴镜像，circle×gr_poly 四向
    # 闭合；同 YV/YW/YX/YY/YZ/ZA/ZB/
    # ZC/ZD/ZE/ZF 精确口径）：锚圆短
    # 边半径 5 + SW 偏移方块 gr_poly
    # 四点 (-26.5,-16.5)..(-16.5,-6.5)
    # 描边宽 2 fill solid。硬编码坐标
    # 推导：块中心 (-21.5,-11.5)、半
    # 宽 5+描边半宽 1 => 实心外廓
    # -27.5..-15.5/-17.5..-5.5，舌探
    # 针半径 2：南舌心 (-21.5,-20)
    # 距外廓南边 -17.5 为 2.5、减探
    # 针半径 2 得 gap 0.5；西舌心
    # (-30,-11.5) 距西边 -27.5 同理
    # 0.5；锚圆顶舌心 (0,7.5) 距锚圆
    # r5 为 2.5-2=0.5；锚圆对角舌心
    # (-7.5/√2,-7.5/√2) 精确 0.5 为
    # circle 判别探针（rect/oval 锚则
    # 负 gap）；块心实心精确 -2（fill
    # none 腔心舌 2.0 对照）；宽描边
    # 4 南舌外移、零宽 solid 仍成块，
    # 旋转 90° 块随转至 SE。元素
    # type 序/锚圆/包围盒逐项断言，
    # 文件解析同 mm 几何零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, -16.5),
                         (-16.5, -16.5),
                         (-16.5, -6.5),
                         (-26.5, -6.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    xs = []
    ys = []
    for el in els:
        if type(el).__name__ == "Circle":
            xs += [el.center[0] - el.radius,
                   el.center[0] + el.radius]
            ys += [el.center[1] - el.radius,
                   el.center[1] + el.radius]
        else:
            xs += [p[0] for p in el.points]
            ys += [p[1] for p in el.points]
    assert abs(min(xs) + 27.5) < 1e-9
    assert abs(max(xs) - 5.0) < 1e-9
    assert abs(min(ys) + 17.5) < 1e-9
    assert abs(max(ys) - 5.0) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, -11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (-diag, -diag))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, -11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 SE，东舌
    # 0.5、块心精确 -2，锚圆顶舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + SW 偏移
    # gr_poly fill solid 同 mm 几何
    # （size 0.762x0.254、四点与描边
    # 宽 0.0508）零 unknown，十元素，
    # unknown 键不虚构，包围盒与南/
    # 西舌精确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_poly (pts '
        '(xy -0.6731 -0.4191) '
        '(xy -0.4191 -0.4191) '
        '(xy -0.4191 -0.1651) '
        '(xy -0.6731 -0.1651)) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 10
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9


def test_zh_annulus_custom_anchor_circle_gr_poly_nw_offset_fill_solid_gap():
    # Round ZH：check3 anchor circle 与
    # gr_poly fill solid NW 偏移舌形
    # gap 精确 pin（几何为 ZG SW 面
    # 纵轴镜像，circle×gr_poly 四向
    # 闭合；同 YV/YW/YX/YY/YZ/ZA/ZB/
    # ZC/ZD/ZE/ZF/ZG 精确口径）：锚
    # 圆短边半径 5 + NW 偏移方块
    # gr_poly 四点 (-26.5,6.5)..
    # (-16.5,16.5) 描边宽 2 fill
    # solid。硬编码坐标推导：块中
    # 心 (-21.5,11.5)、半宽 5+描边
    # 半宽 1 => 实心外廓
    # -27.5..-15.5/5.5..17.5，舌探
    # 针半径 2：北舌心 (-21.5,20)
    # 距外廓北边 17.5 为 2.5、减探
    # 针半径 2 得 gap 0.5；西舌心
    # (-30,11.5) 距西边 -27.5 同理
    # 0.5；锚圆底舌心 (0,-7.5) 距
    # 锚圆 r5 为 2.5-2=0.5；锚圆对
    # 角舌心 (-7.5/√2,7.5/√2) 精
    # 确 0.5 为 circle 判别探针
    # （rect/oval 锚则负 gap）；块心
    # 实心精确 -2（fill none 腔心舌
    # 2.0 对照）；宽描边 4 北舌外
    # 移、零宽 solid 仍成块，旋转
    # 90° 块随转至 SW。元素 type
    # 序/锚圆/包围盒逐项断言，文件
    # 解析同 mm 几何零 unknown。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        pts = tuple(
            kicad.Point(x / mil, y / mil)
            for x, y in ((-26.5, 6.5),
                         (-16.5, 6.5),
                         (-16.5, 16.5),
                         (-26.5, 16.5)))
        prim = kicad.CustomPrimitive(
            "gr_poly", pts, width / mil,
            fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon", "Polygon",
        "Circle", "Polygon", "Circle",
        "Polygon", "Circle", "Polygon",
        "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    xs = []
    ys = []
    for el in els:
        if type(el).__name__ == "Circle":
            xs += [el.center[0] - el.radius,
                   el.center[0] + el.radius]
            ys += [el.center[1] - el.radius,
                   el.center[1] + el.radius]
        else:
            xs += [p[0] for p in el.points]
            ys += [p[1] for p in el.points]
    assert abs(min(xs) + 27.5) < 1e-9
    assert abs(max(xs) - 5.0) < 1e-9
    assert abs(min(ys) + 5.0) < 1e-9
    assert abs(max(ys) - 17.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (-diag, diag))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 SW，南舌
    # 0.5、块心精确 -2，锚圆底舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NW 偏
    # 移 gr_poly fill solid 同 mm 几
    # 何（size 0.762x0.254、四点与
    # 描边宽 0.0508）零 unknown，十
    # 元素，unknown 键不虚构，包围
    # 盒与北/西舌精确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_poly (pts '
        '(xy -0.6731 0.1651) '
        '(xy -0.4191 0.1651) '
        '(xy -0.4191 0.4191) '
        '(xy -0.6731 0.4191)) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 10
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9


def test_zi_annulus_custom_anchor_circle_gr_rect_nw_offset_fill_solid_gap():
    # Round ZI：check3 anchor circle 与
    # gr_rect fill solid NW 偏移舌形
    # gap 精确 pin（几何为 XH SW 面
    # 纵轴镜像，circle×gr_rect 四向
    # 闭合；同 YV/YW/YX/YY/YZ/ZA/ZB/
    # ZC/ZD/ZE/ZF/ZG/ZH 精确口径）：
    # 锚圆短边半径 5 + NW 偏移矩
    # (-26.5,6.5)..(-16.5,16.5) 描边
    # 宽 2 fill solid。硬编码坐标推
    # 导：矩块中心 (-21.5,11.5)、半
    # 宽 5+描边半宽 1 => 实心外廓
    # -27.5..-15.5/5.5..17.5，舌探针
    # 半径 2：北舌心 (-21.5,20) 距
    # 外廓北边 17.5 为 2.5、减探针
    # 半径 2 得 gap 0.5；西舌心
    # (-30,11.5) 距西边 -27.5 同理
    # 0.5；锚圆底舌心 (0,-7.5) 距锚
    # 圆 r5 为 2.5-2=0.5；锚圆对角
    # 舌心 (-7.5/√2,7.5/√2) 精确
    # 0.5 为 circle 判别探针（rect/
    # oval 锚则负 gap）；块心实心精
    # 确 -2（fill none 腔心舌 2.0 对
    # 照）；宽描边 4 北舌外移、零宽
    # solid 仍成块，旋转 90° 块随转
    # 至 SW。元素 type 序/锚圆/包围
    # 盒逐项断言，文件解析同 mm 几
    # 何零 unknown，二元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((-26.5, 6.5),
                               (-16.5, 16.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    assert els[0].hole_radius == 0.0
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) + 27.5) < 1e-9
    assert abs(max(xs) + 15.5) < 1e-9
    assert abs(min(ys) - 5.5) < 1e-9
    assert abs(max(ys) - 17.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (-diag, diag))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 SW，南舌
    # 0.5、块心精确 -2，锚圆底舌
    # 0.5。
    els = elements(angle=90.0)
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NW 偏
    # 移 gr_rect fill solid 同 mm 几
    # 何（size 0.762x0.254、起终点
    # 与描边宽 0.0508）零 unknown，
    # 二元素，unknown 键不虚构，北/
    # 西舌精确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_rect '
        '(start -0.6731 0.1651) '
        '(end -0.4191 0.4191) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
def test_zj_annulus_custom_anchor_circle_gr_rect_se_offset_fill_solid_gap():
    # Round ZJ：check3 anchor circle 与
    # gr_rect fill solid SE 偏移舌形
    # gap 精确 pin（几何为 ZI NW 面
    # 双轴镜像，circle×gr_rect 四向
    # 闭合；同 YV/YW/YX/YY/YZ/ZA/ZB/
    # ZC/ZD/ZE/ZF/ZG/ZH/ZI 精确口径）：
    # 锚圆短边半径 5 + SE 偏移矩
    # (16.5,-16.5)..(26.5,-6.5) 描边
    # 宽 2 fill solid。硬编码坐标推
    # 导：矩块中心 (21.5,-11.5)、半
    # 宽 5+描边半宽 1 => 实心外廓
    # 15.5..27.5/-17.5..-5.5，舌探针
    # 半径 2：南舌心 (21.5,-20) 距
    # 外廓南边 -17.5 为 2.5、减探针
    # 半径 2 得 gap 0.5；东舌心
    # (30,-11.5) 距东边 27.5 同理
    # 0.5；锚圆顶舌心 (0,7.5) 距锚
    # 圆 r5 为 2.5-2=0.5；锚圆对角
    # 舌心 (7.5/√2,-7.5/√2) 精确
    # 0.5 为 circle 判别探针（rect/
    # oval 锚则负 gap）；块心实心精
    # 确 -2（fill none 腔心舌 2.0 对
    # 照）；宽描边 4 南舌外移、零宽
    # solid 仍成块，旋转 90° 块随转
    # 至 NE。元素 type 序/锚圆/包围
    # 盒逐项断言，文件解析同 mm 几
    # 何零 unknown，二元素。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((16.5, -16.5),
                               (26.5, -6.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].center == (0.0, 0.0)
    assert els[0].hole_radius == 0.0
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 15.5) < 1e-9
    assert abs(max(xs) - 27.5) < 1e-9
    assert abs(min(ys) + 17.5) < 1e-9
    assert abs(max(ys) + 5.5) < 1e-9
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (21.5, -11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (diag, -diag))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, -20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Polygon"]
    assert abs(min_gap(els0, (21.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (21.5, -11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 NE，北舌
    # 0.5、块心精确 -2，锚圆顶舌
    # 0.5。
    els = elements(angle=90.0)
    # 旋转后元素数/type 序/包围盒
    # 断言（ZI 交叉残留）：二元素
    # Circle+Polygon，矩外廓转至
    # NE 5.5..17.5/15.5..27.5。
    assert [type(el).__name__ for el in els] == [
        "Circle", "Polygon"]
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 5.5) < 1e-9
    assert abs(max(xs) - 17.5) < 1e-9
    assert abs(min(ys) - 15.5) < 1e-9
    assert abs(max(ys) - 27.5) < 1e-9
    assert abs(min_gap(els, (11.5, 30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, 21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + SE 偏
    # 移 gr_rect fill solid 同 mm 几
    # 何（size 0.762x0.254、起终点
    # 与描边宽 0.0508）零 unknown，
    # 二元素，unknown 键不虚构，南/
    # 东舌精确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_rect '
        '(start 0.4191 -0.4191) '
        '(end 0.6731 -0.1651) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    # 文件分支包围盒断言（ZI 交叉
    # 残留）：矩外廓
    # 15.5..27.5/-17.5..-5.5 与内存
    # 构造同几何。
    xs = [p[0] for p in els[1].points]
    ys = [p[1] for p in els[1].points]
    assert abs(min(xs) - 15.5) < 1e-9
    assert abs(max(xs) - 27.5) < 1e-9
    assert abs(min(ys) + 17.5) < 1e-9
    assert abs(max(ys) + 5.5) < 1e-9
    assert abs(min_gap(els, (21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, -11.5))
               - 0.5) < 1e-9


def test_zk_annulus_custom_anchor_circle_gr_circle_ne_offset_fill_solid_gap():
    # Round ZK：check3 anchor circle 与
    # gr_circle fill solid NE 偏移舌形
    # gap 精确 pin（XN 同几何弱断言
    # 强化：盘心/锚心负 gap 精确
    # -2、对角舌精确 0.5、包围盒与
    # 文件分支舌精确断言；同
    # YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/
    # ZE/ZF/ZG/ZH/ZI/ZJ 精确口径）：
    # 锚圆短边半径 5 + NE 偏移圆盘
    # center (21.5,11.5) r5 描边宽 2
    # fill solid。硬编码坐标推导：
    # 实心外缘 r5+描边半宽 1=6，舌
    # 探针半径 2：北舌心 (21.5,20)
    # 距盘顶 17.5 为 2.5-2=0.5；东
    # 舌心 (30,11.5) 距盘东缘 27.5
    # 同理 0.5；锚圆底舌心
    # (0,-7.5)、西舌心 (-7.5,0) 距
    # 锚圆 r5 同理 0.5；锚圆对角舌
    # 心 (7.5/√2,7.5/√2) 与盘对角
    # 舌心精确 0.5 为 circle 判别探
    # 针（rect/oval 锚则负 gap）；盘
    # 心与锚心实心精确 -2（fill
    # none 环心舌 2.0 对照）；宽描边
    # 4 北舌外移精确 0.5、原舌心精
    # 确 -0.5，零宽 solid 仍成盘
    # r5 北舌 1.5、盘心 -2，旋转
    # 90° 盘随转至 NW（西舌 0.5、
    # 盘心 -2，旋转后元素数/type
    # 序/包围盒逐项断言）。包围盒
    # 锚圆 -5..5/-5..5、盘
    # 15.5..27.5/5.5..17.5 逐项断
    # 言，文件解析同 mm 几何（size
    # 0.762x0.254、圆心/终点与描边
    # 宽 0.0508）零 unknown，二元
    # 素并补北/东舌与文件分支包围
    # 盒精确断言。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    def bbox(el):
        return (el.center[0] - el.radius,
                el.center[0] + el.radius,
                el.center[1] - el.radius,
                el.center[1] + el.radius)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert els[0].center == (0.0, 0.0)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].hole_radius == 0.0
    assert abs(els[1].center[0] - 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    for got, want in zip(
            bbox(els[0]), (-5.0, 5.0, -5.0, 5.0)):
        assert abs(got - want) < 1e-9
    for got, want in zip(
            bbox(els[1]),
            (15.5, 27.5, 5.5, 17.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 0.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-7.5, 0.0))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (diag, diag))
               - 0.5) < 1e-9
    ddiag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (21.5 + ddiag, 11.5 + ddiag))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：盘随转至 NW，西舌
    # 0.5、盘心精确 -2，锚圆底舌
    # 0.5；旋转后二元素 Circle 序、
    # 盘包围盒 -17.5..-5.5/15.5..
    # 27.5 逐项断言。
    els = elements(angle=90.0)
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    for got, want in zip(
            bbox(els[1]),
            (-17.5, -5.5, 15.5, 27.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-20.0, 21.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, 21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NE 偏
    # 移 gr_circle fill solid 同 mm
    # 几何（size 0.762x0.254、圆心
    # 0.5461/0.2921、终点
    # 0.6731/0.2921、描边宽
    # 0.0508）零 unknown，二元素，
    # unknown 键不虚构，北/东舌精
    # 确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_circle '
        '(center 0.5461 0.2921) '
        '(end 0.6731 0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    # 文件分支包围盒断言：盘
    # 15.5..27.5/5.5..17.5 与内存构
    # 造同几何。
    for got, want in zip(
            bbox(els[1]),
            (15.5, 27.5, 5.5, 17.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (30.0, 11.5))
               - 0.5) < 1e-9


def test_zl_annulus_custom_anchor_circle_gr_circle_nw_offset_fill_solid_gap():
    # Round ZL：check3 anchor circle 与
    # gr_circle fill solid NW 偏移舌形
    # gap 精确 pin（ZK NE 纵轴镜像；
    # 同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/
    # ZE/ZF/ZG/ZH/ZI/ZJ/ZK 精确口
    # 径）：锚圆短边半径 5 + NW 偏移
    # 圆盘 center (-21.5,11.5) r5 描
    # 边宽 2 fill solid。硬编码坐标
    # 推导：实心外缘 r5+描边半宽
    # 1=6，舌探针半径 2：北舌心
    # (-21.5,20) 距盘顶 17.5 为
    # 2.5-2=0.5；西舌心 (-30,11.5)
    # 距盘西缘 -27.5 同理 0.5；锚圆
    # 底舌心 (0,-7.5)、东舌心
    # (7.5,0) 距锚圆 r5 同理 0.5；锚
    # 圆对角舌心 (-7.5/√2,7.5/√2)
    # 与盘对角舌心精确 0.5 为
    # circle 判别探针（rect/oval 锚
    # 则负 gap）；盘心与锚心实心精
    # 确 -2（fill none 环心舌 2.0
    # 对照）；宽描边 4 北舌外移精确
    # 0.5、原舌心精确 -0.5，零宽
    # solid 仍成盘 r5 北舌 1.5、盘
    # 心 -2，旋转 90° 盘随转至 SW
    # （西舌 0.5、盘心 -2，旋转后
    # 元素数/type 序/包围盒逐项断
    # 言）。包围盒锚圆 -5..5/-5..5、
    # 盘 -27.5..-15.5/5.5..17.5 逐项
    # 断言，文件解析同 mm 几何
    # （size 0.762x0.254、圆心
    # -0.5461/0.2921、终点
    # -0.6731/0.2921、描边宽
    # 0.0508）零 unknown，二元素并
    # 补北/西舌与文件分支包围盒精
    # 确断言。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(-21.5 / mil,
                               11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    def bbox(el):
        return (el.center[0] - el.radius,
                el.center[0] + el.radius,
                el.center[1] - el.radius,
                el.center[1] + el.radius)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert els[0].center == (0.0, 0.0)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].hole_radius == 0.0
    assert abs(els[1].center[0] + 21.5) < 1e-9
    assert abs(els[1].center[1] - 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    for got, want in zip(
            bbox(els[0]), (-5.0, 5.0, -5.0, 5.0)):
        assert abs(got - want) < 1e-9
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, 5.5, 17.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 0.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (-diag, diag))
               - 0.5) < 1e-9
    ddiag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-21.5 - ddiag, 11.5 + ddiag))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：盘随转至 SW，西舌
    # 0.5、盘心精确 -2，锚圆底舌
    # 0.5；旋转后二元素 Circle 序、
    # 盘包围盒 -17.5..-5.5/-27.5..
    # -15.5 逐项断言。
    els = elements(angle=90.0)
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    for got, want in zip(
            bbox(els[1]),
            (-17.5, -5.5, -27.5, -15.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-20.0, -21.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + NW 偏
    # 移 gr_circle fill solid 同 mm
    # 几何（size 0.762x0.254、圆心
    # -0.5461/0.2921、终点
    # -0.6731/0.2921、描边宽
    # 0.0508）零 unknown，二元素，
    # unknown 键不虚构，北/西舌精
    # 确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_circle '
        '(center -0.5461 0.2921) '
        '(end -0.6731 0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    # 文件分支包围盒断言：盘
    # -27.5..-15.5/5.5..17.5 与内存构
    # 造同几何。
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, 5.5, 17.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9


def test_zm_annulus_custom_anchor_circle_gr_circle_sw_offset_fill_solid_gap():
    # Round ZM：check3 anchor circle 与
    # gr_circle fill solid SW 偏移舌形
    # gap 精确 pin（ZL NW 横轴镜像；
    # 同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/
    # ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL 精确口
    # 径，circle×gr_circle 四向闭
    # 合）：锚圆短边半径 5 + SW 偏移
    # 圆盘 center (-21.5,-11.5) r5 描
    # 边宽 2 fill solid。硬编码坐标
    # 推导：实心外缘 r5+描边半宽
    # 1=6，舌探针半径 2：南舌心
    # (-21.5,-20) 距盘底 -17.5 为
    # 2.5-2=0.5；西舌心 (-30,-11.5)
    # 距盘西缘 -27.5 同理 0.5；锚圆
    # 顶舌心 (0,7.5)、东舌心
    # (7.5,0) 距锚圆 r5 同理 0.5；锚
    # 圆对角舌心 (-7.5/√2,-7.5/√2)
    # 与盘对角舌心精确 0.5 为
    # circle 判别探针（rect/oval 锚
    # 则负 gap）；盘心与锚心实心精
    # 确 -2（fill none 环心舌 2.0
    # 对照）；宽描边 4 南舌外移精确
    # 0.5、原舌心精确 -0.5，零宽
    # solid 仍成盘 r5 南舌 1.5、盘
    # 心 -2，旋转 90° 盘随转至 SE
    # （东舌 0.5、盘心 -2，旋转后
    # 元素数/type 序/包围盒逐项断
    # 言）。包围盒锚圆 -5..5/-5..5、
    # 盘 -27.5..-15.5/-17.5..-5.5 逐
    # 项断言，文件解析同 mm 几何
    # （size 0.762x0.254、圆心
    # -0.5461/-0.2921、终点
    # -0.6731/-0.2921、描边宽
    # 0.0508）零 unknown，二元素并
    # 补南/西舌与文件分支包围盒精
    # 确断言。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True,
                 angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(-21.5 / mil,
                               -11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="circle",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    def bbox(el):
        return (el.center[0] - el.radius,
                el.center[0] + el.radius,
                el.center[1] - el.radius,
                el.center[1] + el.radius)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert els[0].center == (0.0, 0.0)
    assert abs(els[0].radius - 5.0) < 1e-9
    assert els[0].hole_radius == 0.0
    assert abs(els[1].center[0] + 21.5) < 1e-9
    assert abs(els[1].center[1] + 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    for got, want in zip(
            bbox(els[0]), (-5.0, 5.0, -5.0, 5.0)):
        assert abs(got - want) < 1e-9
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, -17.5, -5.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, -11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 0.0))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (7.5, 0.0))
               - 0.5) < 1e-9
    diag = 7.5 / math.sqrt(2.0)
    assert abs(min_gap(els, (-diag, -diag))
               - 0.5) < 1e-9
    ddiag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-21.5 - ddiag, -11.5 - ddiag))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Circle", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, -11.5))
               + 2.0) < 1e-9
    # 旋转 90°：盘随转至 SE，东舌
    # 0.5、盘心精确 -2，锚圆顶舌
    # 0.5；旋转后二元素 Circle 序、
    # 盘包围盒 5.5..17.5/-27.5..
    # -15.5 逐项断言。
    els = elements(angle=90.0)
    assert [type(el).__name__ for el in els] == [
        "Circle", "Circle"]
    for got, want in zip(
            bbox(els[1]),
            (5.5, 17.5, -27.5, -15.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    # 文件解析：anchor circle + SW 偏
    # 移 gr_circle fill solid 同 mm
    # 几何（size 0.762x0.254、圆心
    # -0.5461/-0.2921、终点
    # -0.6731/-0.2921、描边宽
    # 0.0508）零 unknown，二元素，
    # unknown 键不虚构，南/西舌精
    # 确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor circle)) '
        '(primitives (gr_circle '
        '(center -0.5461 -0.2921) '
        '(end -0.6731 -0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "circle"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    # 文件分支包围盒断言：盘
    # -27.5..-15.5/-17.5..-5.5 与内存
    # 构造同几何。
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, -17.5, -5.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9

def test_zn_annulus_custom_anchor_oval_gr_circle_sw_offset_fill_solid_gap():
    # Round ZN：check3 anchor oval 与
    # gr_circle fill solid SW 偏移舌形
    # gap 精确 pin（YM SE 纵轴镜像，
    # 同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/
    # ZE/ZF/ZG/ZH/ZI/ZJ/ZK/ZL/ZM 精
    # 确口径，oval×gr_circle 四向闭
    # 合）：横胶囊 30x10 + SW 偏移圆
    # 盘 center (-21.5,-11.5) r5 描边
    # 宽 2 fill solid，实心外缘 r6。
    # 内存元素精确二（胶囊 Polygon +
    # 盘 Circle，type 序逐项断言），
    # 南/西舌心、胶囊顶/东端帽舌心
    # 精确 0.5，SW 对角舌心精确 0.5
    # 为判别探针，盘心实心精确 -2；
    # fill none 环心舌 2.0 对照；宽
    # 描边 4 南舌外移精确 0.5、原舌
    # 心精确 -0.5，零宽 solid 盘 r5
    # 南舌 1.5、盘心 -2，旋转 90°
    # 盘随转至 SE（东舌 0.5、盘心
    # -2，胶囊转竖底舌 0.5）。包围
    # 盒胶囊 -15..15/-5..5、盘
    # -27.5..-15.5/-17.5..-5.5 逐项
    # 断言，文件解析同 mm 几何（size
    # 0.762x0.254、圆心
    # -0.5461/-0.2921、终点
    # -0.6731/-0.2921、描边宽
    # 0.0508）零 unknown、精确二元素
    # 并补南/西舌与文件分支包围盒精
    # 确断言。
    import math

    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_circle", (), width / mil,
            center=kicad.Point(-21.5 / mil,
                               -11.5 / mil),
            radius_mm=5.0 / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    def bbox(el):
        if hasattr(el, "points"):
            xs = [p[0] for p in el.points]
            ys = [p[1] for p in el.points]
            return (min(xs), max(xs),
                    min(ys), max(ys))
        return (el.center[0] - el.radius,
                el.center[0] + el.radius,
                el.center[1] - el.radius,
                el.center[1] + el.radius)

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    for got, want in zip(
            bbox(els[0]),
            (-15.0, 15.0, -5.0, 5.0)):
        assert abs(got - want) < 1e-9
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, -17.5, -5.5)):
        assert abs(got - want) < 1e-9
    assert abs(els[1].center[0] + 21.5) < 1e-9
    assert abs(els[1].center[1] + 11.5) < 1e-9
    assert abs(els[1].radius - 6.0) < 1e-9
    assert els[1].hole_radius == 0.0
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9
    diag = 8.5 / math.sqrt(2.0)
    assert abs(min_gap(
        els, (-21.5 - diag, -11.5 - diag))
        - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, -11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, -11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, -20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Circle"]
    assert abs(els0[1].radius - 5.0) < 1e-9
    assert abs(min_gap(els0, (-21.5, -20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, -11.5))
               + 2.0) < 1e-9
    # 旋转 90°：盘随转至 SE，东舌
    # 0.5、盘心 -2，胶囊转竖底舌
    # 0.5，元素数/type 序不变。
    els = elements(angle=90.0)
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    for got, want in zip(
            bbox(els[1]),
            (5.5, 17.5, -27.5, -15.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (20.0, -21.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + SW 偏移
    # gr_circle fill solid 描边零
    # unknown，精确二元素，unknown
    # 键不虚构，南/西舌与包围盒精
    # 确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_circle '
        '(center -0.5461 -0.2921) '
        '(end -0.6731 -0.2921) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Circle"]
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, -17.5, -5.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, -20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, -11.5))
               - 0.5) < 1e-9


def test_zo_annulus_custom_anchor_oval_gr_rect_nw_offset_fill_solid_gap():
    # Round ZO：check3 anchor oval 与
    # gr_rect fill solid NW 偏移舌形
    # gap 精确 pin（YO 同几何弱断言
    # 强化，同 YV/YW/YX/YY/YZ/ZA/
    # ZB/ZC/ZD/ZE/ZF/ZG/ZH/ZI/ZJ/
    # ZK/ZL/ZM/ZN 精确口径）：横胶
    # 囊 30x10 + NW 偏移矩
    # (-26.5,6.5)..(-16.5,16.5) 描边
    # 宽 2 fill solid，实心外廓
    # -27.5..-15.5/5.5..17.5。内存元
    # 素精确二（胶囊 Polygon + 矩
    # Polygon，type 序逐项断言），
    # 北/西/南/东舌心、胶囊底/东端
    # 帽舌心精确 0.5，块心实心精确
    # -2；fill none 腔心舌 2.0 对
    # 照；宽描边 4 北舌外移精确
    # 0.5、原舌心精确 -0.5，零宽
    # solid 北舌 1.5、块心 -2，旋转
    # 90° 块随转至 SW（南舌 0.5、块
    # 心 -2，胶囊转竖顶舌 0.5，旋转
    # 后元素数/type 序/块包围盒
    # -17.5..-5.5/-27.5..-15.5 逐项断
    # 言）。包围盒胶囊
    # -15..15/-5..5、矩
    # -27.5..-15.5/5.5..17.5 逐项断
    # 言，文件解析同 mm 几何（size
    # 0.762x0.254、矩
    # -0.6731/0.1651..-0.4191/0.4191、
    # 描边宽 0.0508）零 unknown、精
    # 确二元素并补北/西舌与文件分支
    # 包围盒精确断言。
    from geotruth import kicad, cli
    mil = kicad.MIL_PER_MM

    def elements(width=2.0, fill=True, angle=0.0):
        prim = kicad.CustomPrimitive(
            "gr_rect",
            tuple(kicad.Point(x / mil, y / mil)
                  for x, y in ((-26.5, 6.5),
                               (-16.5, 16.5))),
            width / mil, fill=fill)
        pad = kicad.Pad(
            "1", "custom", kicad.Point(0.0, 0.0),
            (30.0 / mil, 10.0 / mil),
            net="GND", copper_layer_ids=(0,),
            custom_anchor="oval",
            custom_primitives=(prim,),
            pad_angle=angle)
        return kicad.KicadBoard(
            pads=(pad,)).to_check3_elements()

    def min_gap(els, center):
        return min(
            check3_mod._distance(
                el, check3_mod.Circle(
                    "VCC", center, 2.0, 0,
                    "tongue", "VIA", (0,)))
            for el in els)

    def bbox(el):
        xs = [p[0] for p in el.points]
        ys = [p[1] for p in el.points]
        return (min(xs), max(xs),
                min(ys), max(ys))

    els = elements()
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    assert all(
        el.kind == "PAD" and el.net == "GND"
        and el.layers == (0,) for el in els)
    assert len(els) == 2
    assert len(elements(width=0.0)) == 2
    assert len(elements(angle=90.0)) == 2
    for got, want in zip(
            bbox(els[0]),
            (-15.0, 15.0, -5.0, 5.0)):
        assert abs(got - want) < 1e-9
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, 5.5, 17.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 3.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-13.0, 11.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-21.5, 11.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, -7.5))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (17.5, 0.0))
               - 0.5) < 1e-9
    assert abs(min_gap(
        elements(fill=False), (-21.5, 11.5))
        - 2.0) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 21.0))
        - 0.5) < 1e-9
    assert abs(min_gap(
        elements(width=4.0), (-21.5, 20.0))
        + 0.5) < 1e-9
    els0 = elements(width=0.0)
    assert [type(el).__name__ for el in els0] == [
        "Polygon", "Polygon"]
    for got, want in zip(
            bbox(els0[1]),
            (-26.5, -16.5, 6.5, 16.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els0, (-21.5, 20.0))
               - 1.5) < 1e-9
    assert abs(min_gap(els0, (-21.5, 11.5))
               + 2.0) < 1e-9
    # 旋转 90°：块随转至 SW，南舌
    # 0.5、块心 -2，胶囊转竖顶舌
    # 0.5，元素数/type 序不变。
    els = elements(angle=90.0)
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    for got, want in zip(
            bbox(els[1]),
            (-17.5, -5.5, -27.5, -15.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-11.5, -30.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-11.5, -21.5))
               + 2.0) < 1e-9
    assert abs(min_gap(els, (0.0, 17.5))
               - 0.5) < 1e-9
    # 文件解析：anchor oval + NW 偏移
    # gr_rect fill solid 描边零
    # unknown，精确二元素，unknown
    # 键不虚构，北/西舌与包围盒精
    # 确断言。
    text = (
        '(kicad_pcb (version 20240108) '
        '(layers (0 "F.Cu" signal)) (net 0 "") '
        '(net 1 "GND") (footprint "X" '
        '(layer "F.Cu") (at 0 0) (pad "1" smd '
        'custom (at 0 0) (size 0.762 0.254) '
        '(layers "F.Cu") (net 1 "GND") '
        '(options (anchor oval)) '
        '(primitives (gr_rect '
        '(start -0.6731 0.1651) '
        '(end -0.4191 0.4191) '
        '(stroke (width 0.0508)) '
        '(fill solid))))))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_pcb"
        path.write_text(text, encoding="utf-8")
        board = kicad.parse_kicad_pcb(str(path))
        scan = cli.scan(str(path))
    assert board.pads[0].custom_anchor == "oval"
    assert board.custom_primitive_unknown_count == 0
    assert board.footprint_unknown_count == 0
    assert "custom_primitive_unknown_count" not in scan
    assert "footprint_unknown_count" not in scan
    els = board.to_check3_elements()
    assert len(els) == 2
    assert [type(el).__name__ for el in els] == [
        "Polygon", "Polygon"]
    for got, want in zip(
            bbox(els[1]),
            (-27.5, -15.5, 5.5, 17.5)):
        assert abs(got - want) < 1e-9
    assert abs(min_gap(els, (-21.5, 20.0))
               - 0.5) < 1e-9
    assert abs(min_gap(els, (-30.0, 11.5))
               - 0.5) < 1e-9


if __name__ == "__main__":
    test_clean_fixture_has_no_foreign_net_short()
    test_clean_fixture_models_expected_elements()
    test_larger_threshold_reports_real_spacing_violation()
    test_thick_foreign_line_is_copper_contact_not_wider_spacing()
    test_spacing_clearance_is_reduced_by_half_widths()
    test_line_to_pad_distance_uses_the_line_half_width()
    test_overlapping_gnd_track_is_foreign_short()
    test_near_parallel_wide_tracks_are_short_at_three_mil_centerline()
    test_near_parallel_track_envelope_is_spacing_violation_not_short()
    test_wide_tracks_beyond_centerline_bbox_still_use_the_copper_envelope()
    test_spacing_bands_split_foreign_clearance_at_four_and_six_mil()
    test_spacing_bands_do_not_absorb_other_dispositions()
    test_cli_check3_returns_findings_and_summary()
    test_cli_rejects_missing_spacing_value()
    test_cli_check3_accepts_pour_clearance_option()
    test_foreign_net_short_detail_exact_kind_and_fields()
    test_spacing_violation_detail_exact_kind_and_fields()
    test_malformed_transform_inputs_counted_not_guessed()
    test_transform_fallback_chain_counts_only_used_value()
    test_bool_and_nonfinite_angle_are_malformed()
    test_cli_check3_dynamic_malformed_keys_nonzero_only()
    test_malformed_pad_angle_counted_not_guessed()
    test_malformed_position_counted_not_guessed()
    test_malformed_pad_center_counted_not_guessed()
    test_malformed_pad_size_and_hole_counted_not_guessed()
    test_malformed_via_center_and_diameter_counted_not_guessed()
    test_malformed_line_endpoint_and_width_counted_not_guessed()
    test_malformed_path_tokens_counted_not_guessed()
    test_malformed_layer_id_counted_not_guessed()
    test_malformed_check3_pad_num_counted_not_guessed()
    test_malformed_check3_padnet_number_counted_not_guessed()
    test_malformed_check3_padnet_pad_id_counted_not_guessed()
    test_malformed_check3_padnet_component_id_counted_not_guessed()
    test_malformed_check3_padnet_pad_net_counted_not_guessed()
    test_malformed_check3_net_name_counted_not_guessed()
    test_malformed_check3_layer_type_counted_not_guessed()
    test_malformed_check3_doc_type_counted_not_guessed()
    test_malformed_check3_pad_type_counted_not_guessed()
    test_malformed_check3_attr_key_counted_not_guessed()
    test_malformed_check3_pad_plated_counted_not_guessed()
    test_malformed_check3_doc_uuid_counted_not_guessed()
    test_malformed_check3_attr_value_counted_not_guessed()
    test_malformed_check3_attr_parent_id_counted_not_guessed()
    test_malformed_check3_component_pad_id_counted_not_guessed()
    test_malformed_check3_line_via_poly_id_counted_not_guessed()
    test_foreign_lt4_clusters_group_by_shared_element_hub()
    test_foreign_lt4_hub_verdict_duplicate_outranks_single_hub()
    test_foreign_lt4_duplicate_excess_sources_split_without_dedup()
    test_foreign_lt4_clusters_zero_case_leaves_result_untouched()
    test_foreign_lt4_clusters_reproduce_saved_corpus_ledger()
    test_foreign_lt4_saved_corpus_rank_divergence_pin()
    test_float_rejects_bool_and_overflow()
    test_annotate_malformed_clearance_does_not_raise()
    test_malformed_component_huge_int_counted_not_dropped()
    test_rn_check3_float_sites_overflow_and_overlong_strings()
    test_rp_coordinate_bound_entry_clamp()
    test_rr_angle_bound_prevents_double_angle_overflow()
    test_rs_malformed_component_position_skips_device()
    test_rt_malformed_pad_center_skips_pad_template_shared()
    test_ru_malformed_via_center_skips_via()
    test_ti_degenerate_geometry_sweep()
    test_tk_layer_table_order_and_stackup_sweep()
    test_tl_layer_before_dochead()
    test_tm_spacing_band_same_net_arc_and_threshold_sweep()
    test_tq_ellipse_pad_and_full_circle_arc()
    test_tt_pour_hole_and_island_rings()
    test_tu_poly_fill_duplicate_ring_parity()
    test_tv_arc_poly_ring_parity_and_key()
    test_tw_intersecting_ring_disclosure()
    test_tx_intersecting_ring_finding_attribution()
    test_ty_pour_margin_multiring_attribution()
    test_tz_pour_margin_arc_circle_and_element_holes()
    test_ua_annulus_circle_distance_and_margin()
    test_ub_annulus_arc_segment_polygon_hole_attribution()
    test_uc_annulus_pour_tongue_hole_margin()
    test_ud_annulus_line_tongue_envelope_margin()
    test_ue_annulus_arc_sampled_tongue_envelope_margin()
    test_uf_annulus_polygon_tongue_envelope_margin()
    test_ug_annulus_concave_pour_tongue_margin()
    test_uh_annulus_concave_element_tongue_margin()
    test_ui_annulus_concave_hole_tongue_margin()
    test_uj_annulus_concave_outer_tongue_sample_boundary()
    test_uk_annulus_polygon_element_concave_tongue_sample_boundary()
    test_ul_annulus_arc_sampled_tongue_margin_sample_boundary()
    test_um_annulus_ellipse_sampled_tongue_margin_boundary()
    test_un_annulus_ellipse_hole_pour_tongue_margin_sampling()
    test_uo_annulus_ellipse_hole_element_tongue_gap_sampling()
    test_up_annulus_ellipse_outer_element_tongue_gap_sampling()
    test_uq_annulus_roundrect_sampled_element_tongue_gap_sampling()
    test_ur_annulus_oval_sampled_element_tongue_gap_sampling()
    test_us_cli_kicad_routing_and_trapezoid_custom_tongue_gap()
    test_ut_cli_scan_report_kicad_routing_and_custom_caps_gap()
    test_uu_annulus_custom_gr_rect_gr_circle_tongue_gap()
    test_uv_annulus_custom_gr_arc_tongue_gap()
    test_uw_annulus_custom_gr_poly_tongue_gap()
    test_ux_annulus_custom_gr_circle_rect_fill_none_tongue_gap()
    test_uy_annulus_custom_anchor_circle_fill_none_tongue_gap()
    test_uz_annulus_custom_anchor_rect_gr_arc_fill_sector_gap()
    test_va_annulus_custom_anchor_circle_gr_arc_fill_sector_gap()
    test_vb_annulus_custom_anchor_rect_gr_poly_fill_none_gap()
    test_vc_annulus_custom_anchor_rect_gr_circle_fill_none_gap()
    test_vd_annulus_custom_anchor_circle_gr_circle_fill_none_gap()
    test_ve_annulus_custom_anchor_circle_gr_rect_fill_none_gap()
    test_vf_annulus_custom_anchor_rect_gr_rect_fill_none_gap()
    test_vg_annulus_custom_anchor_rect_gr_arc_major_sector_gap()
    test_vh_annulus_custom_anchor_rect_gr_poly_concave_gap()
    test_vi_annulus_custom_anchor_circle_gr_poly_concave_gap()
    test_vj_annulus_custom_anchor_circle_gr_line_wide_stroke_gap()
    test_vk_annulus_custom_anchor_rect_gr_line_wide_stroke_gap()
    test_vl_annulus_custom_anchor_rect_gr_arc_sector_gap()
    test_vm_annulus_custom_anchor_circle_full_gr_arc_gap()
    test_vn_annulus_custom_anchor_oval_full_gr_arc_gap()
    test_vo_annulus_custom_anchor_oval_gr_arc_sector_gap()
    test_vp_annulus_custom_anchor_oval_gr_circle_fill_none_gap()
    test_vq_annulus_custom_anchor_oval_gr_rect_fill_none_gap()
    test_vp_stroke_color_length_guard()
    test_vr_annulus_custom_anchor_oval_gr_poly_fill_none_gap()
    test_vs_annulus_custom_anchor_oval_gr_arc_fill_none_gap()
    test_vt_annulus_custom_anchor_oval_gr_line_wide_stroke_gap()
    test_vu_annulus_custom_anchor_oval_gr_poly_fill_solid_gap()
    test_vv_annulus_custom_anchor_oval_gr_circle_fill_solid_gap()
    test_vw_annulus_custom_anchor_oval_gr_rect_fill_solid_gap()
    test_vx_roundrect_pad_corner_tongue_gap()
    test_vy_trapezoid_pad_rect_delta_tongue_gap()
    test_vz_annulus_custom_anchor_rect_gr_poly_fill_solid_gap()
    test_wa_annulus_custom_anchor_rect_gr_circle_fill_solid_gap()
    test_wb_annulus_custom_anchor_rect_gr_rect_fill_solid_gap()
    test_wc_annulus_custom_anchor_circle_gr_rect_fill_solid_gap()
    test_wd_annulus_custom_anchor_oval_gr_rect_fill_solid_gap()
    test_we_annulus_custom_anchor_circle_gr_circle_fill_solid_gap()
    test_wf_annulus_custom_anchor_circle_gr_poly_fill_solid_gap()
    test_wg_annulus_custom_anchor_circle_gr_poly_fill_none_gap()
    test_wh_annulus_custom_anchor_circle_gr_rect_fill_none_gap()
    test_wi_annulus_custom_anchor_oval_gr_rect_fill_none_gap()
    test_wj_annulus_custom_anchor_oval_gr_circle_offset_solid_gap()
    test_wk_annulus_custom_anchor_oval_gr_arc_offset_solid_gap()
    test_wl_annulus_custom_anchor_oval_gr_poly_offset_solid_gap()
    test_wm_annulus_custom_anchor_oval_gr_rect_offset_fill_none_gap()
    test_wn_annulus_custom_anchor_oval_gr_arc_offset_fill_none_gap()
    test_wo_annulus_custom_anchor_oval_gr_circle_offset_solid_gap()
    test_wp_annulus_custom_anchor_oval_gr_poly_offset_fill_none_gap()
    test_wq_annulus_custom_anchor_oval_gr_circle_offset_fill_none_gap()
    test_wr_annulus_custom_anchor_oval_gr_line_offset_gap()
    test_ws_annulus_custom_anchor_rect_gr_circle_offset_fill_none_gap()
    test_wt_annulus_custom_anchor_rect_gr_rect_offset_fill_none_gap()
    test_wu_annulus_custom_anchor_rect_gr_arc_offset_fill_none_gap()
    test_wv_annulus_custom_anchor_rect_gr_poly_offset_fill_none_gap()
    test_ww_annulus_custom_anchor_rect_gr_line_offset_gap()
    test_wx_annulus_custom_anchor_rect_gr_rect_offset_fill_solid_gap()
    test_wy_annulus_custom_anchor_rect_gr_circle_offset_fill_solid_gap()
    test_wz_annulus_custom_anchor_rect_gr_arc_offset_fill_solid_gap()
    test_xa_annulus_custom_anchor_rect_gr_poly_offset_fill_solid_gap()
    test_xb_annulus_custom_anchor_circle_gr_poly_offset_fill_solid_gap()
    test_xc_annulus_custom_anchor_oval_gr_poly_offset_fill_solid_gap()
    test_xd_annulus_custom_anchor_circle_gr_arc_offset_fill_solid_gap()
    test_xe_annulus_custom_anchor_oval_gr_arc_offset_fill_solid_gap()
    test_xf_annulus_custom_anchor_oval_gr_rect_offset_fill_solid_gap()
    test_xg_annulus_custom_anchor_oval_gr_circle_offset_fill_solid_gap()
    test_xh_annulus_custom_anchor_circle_gr_rect_offset_fill_solid_gap()
    test_xi_annulus_custom_anchor_circle_gr_poly_ne_offset_fill_solid_gap()
    test_xj_annulus_custom_anchor_oval_gr_poly_ne_offset_fill_solid_gap()
    test_xk_annulus_custom_anchor_oval_gr_rect_ne_offset_fill_solid_gap()
    test_xl_annulus_custom_anchor_circle_gr_rect_ne_offset_fill_solid_gap()
    test_xm_annulus_custom_anchor_oval_gr_circle_ne_offset_fill_solid_gap()
    test_xn_annulus_custom_anchor_circle_gr_circle_ne_offset_fill_solid_gap()
    test_xo_annulus_custom_anchor_rect_gr_circle_ne_offset_fill_solid_gap()
    test_xp_annulus_custom_anchor_rect_gr_arc_ne_offset_fill_solid_gap()
    test_xq_annulus_custom_anchor_circle_gr_arc_ne_offset_fill_solid_gap()
    test_xr_annulus_custom_anchor_oval_gr_arc_ne_offset_fill_solid_gap()
    test_xs_annulus_custom_anchor_rect_gr_poly_ne_offset_fill_solid_gap()
    test_xt_annulus_custom_anchor_rect_gr_rect_ne_offset_fill_solid_gap()
    test_xu_annulus_custom_anchor_oval_gr_line_ne_offset_gap()
    test_xv_annulus_custom_anchor_rect_gr_line_ne_offset_gap()
    test_xw_annulus_custom_anchor_circle_gr_line_ne_offset_gap()
    test_xx_annulus_custom_anchor_circle_gr_line_se_offset_gap()
    test_xy_annulus_custom_anchor_circle_gr_line_sw_offset_gap()
    test_xz_annulus_custom_anchor_circle_gr_line_nw_offset_gap()
    test_ya_annulus_custom_anchor_oval_gr_line_nw_offset_gap()
    test_yb_annulus_custom_anchor_oval_gr_line_sw_offset_gap()
    test_yc_annulus_custom_anchor_oval_gr_line_se_offset_gap()
    test_yd_annulus_custom_anchor_rect_gr_line_se_offset_gap()
    test_ye_annulus_custom_anchor_rect_gr_line_sw_offset_gap()
    test_yf_annulus_custom_anchor_rect_gr_line_nw_offset_gap()
    test_yg_annulus_custom_anchor_rect_gr_arc_nw_offset_fill_solid_gap()
    test_yh_annulus_custom_anchor_rect_gr_arc_se_offset_fill_solid_gap()
    test_yi_annulus_custom_anchor_oval_gr_arc_se_offset_fill_solid_gap()
    test_yj_annulus_custom_anchor_oval_gr_arc_sw_offset_fill_solid_gap()
    test_yk_annulus_custom_anchor_oval_gr_arc_nw_offset_fill_solid_gap()
    test_yl_annulus_custom_anchor_oval_gr_circle_nw_offset_fill_solid_gap()
    test_ym_annulus_custom_anchor_oval_gr_circle_se_offset_fill_solid_gap()
    test_yn_annulus_custom_anchor_oval_gr_rect_se_offset_fill_solid_gap()
    test_yo_annulus_custom_anchor_oval_gr_rect_nw_offset_fill_solid_gap()
    test_yp_annulus_custom_anchor_oval_gr_poly_nw_offset_fill_solid_gap()
    test_yq_annulus_custom_anchor_oval_gr_poly_se_offset_fill_solid_gap()
    test_yr_annulus_custom_anchor_rect_gr_poly_se_offset_fill_solid_gap()
    test_ys_annulus_custom_anchor_rect_gr_poly_nw_offset_fill_solid_gap()
    test_yt_annulus_custom_anchor_rect_gr_circle_nw_offset_fill_solid_gap()
    test_yu_annulus_custom_anchor_rect_gr_circle_se_offset_fill_solid_gap()
    test_yv_annulus_custom_anchor_rect_gr_arc_se_offset_fill_solid_gap()
    test_yw_annulus_custom_anchor_oval_gr_arc_se_offset_fill_solid_gap()
    test_yx_annulus_custom_anchor_oval_gr_arc_nw_offset_fill_solid_gap()
    test_yy_annulus_custom_anchor_oval_gr_arc_sw_offset_fill_solid_gap()
    test_yz_annulus_custom_anchor_oval_gr_arc_ne_offset_fill_solid_gap()
    test_za_annulus_custom_anchor_rect_gr_arc_ne_offset_fill_solid_gap()
    test_zb_annulus_custom_anchor_rect_gr_arc_nw_offset_fill_solid_gap()
    test_zc_annulus_custom_anchor_rect_gr_arc_sw_offset_fill_solid_gap()
    test_zd_annulus_custom_anchor_circle_gr_arc_se_offset_fill_solid_gap()
    test_ze_annulus_custom_anchor_circle_gr_arc_nw_offset_fill_solid_gap()
    test_zf_annulus_custom_anchor_circle_gr_arc_sw_offset_fill_solid_gap()
    test_zg_annulus_custom_anchor_circle_gr_poly_sw_offset_fill_solid_gap()
    test_zh_annulus_custom_anchor_circle_gr_poly_nw_offset_fill_solid_gap()
    test_zi_annulus_custom_anchor_circle_gr_rect_nw_offset_fill_solid_gap()
    test_zj_annulus_custom_anchor_circle_gr_rect_se_offset_fill_solid_gap()
    test_zk_annulus_custom_anchor_circle_gr_circle_ne_offset_fill_solid_gap()
    test_zl_annulus_custom_anchor_circle_gr_circle_nw_offset_fill_solid_gap()
    test_zm_annulus_custom_anchor_circle_gr_circle_sw_offset_fill_solid_gap()
    test_zn_annulus_custom_anchor_oval_gr_circle_sw_offset_fill_solid_gap()
    test_zo_annulus_custom_anchor_oval_gr_rect_nw_offset_fill_solid_gap()
    # called==defined 断言（Round WN，WM 交
    # 叉残留）：globals 派生计数只数定义，
    # 未入 __main__ 调用表的测试会静默漏跑
    # 而计数照报。现核调用表与定义集逐名一
    # 致（无漏跑/无重复/无幻影调用）。
    _defined = sorted(
        _n for _n, _v in list(globals().items())
        if _n.startswith("test_") and callable(_v))
    # AST 解析调用表（Round WO，WN 交叉残
    # 留）：文本行解析会被注释/字符串里的
    # test_ 行误计、带参调用漏计；现 ast 解
    # 析 __main__ 块内顶层 Call 节点逐名核。
    # 守卫限定（Round WP，WO 交叉残留）：此
    # 前任一顶层 If 块内调用皆入表，非
    # __main__ 条件块的 test_ 调用会误计为
    # 已跑；现只认 __name__=="__main__" 守
    # 卫块（Compare 左 Name __name__、单
    # Eq、右 Constant "__main__"）。
    import ast as _ast
    _tree = _ast.parse(
        open(__file__, encoding="utf-8").read())
    _called = sorted(
        _node.value.func.id
        for _top in _tree.body
        if isinstance(_top, _ast.If)
        and isinstance(_top.test, _ast.Compare)
        and isinstance(_top.test.left, _ast.Name)
        and _top.test.left.id == "__name__"
        and len(_top.test.ops) == 1
        and isinstance(_top.test.ops[0], _ast.Eq)
        and len(_top.test.comparators) == 1
        and isinstance(
            _top.test.comparators[0], _ast.Constant)
        and _top.test.comparators[0].value
        == "__main__"
        for _node in _top.body
        if isinstance(_node, _ast.Expr)
        and isinstance(_node.value, _ast.Call)
        and isinstance(_node.value.func, _ast.Name)
        and _node.value.func.id.startswith("test_"))
    assert _called == _defined, (
        set(_defined) ^ set(_called))
    print(f"{sum(1 for _n, _v in list(globals().items()) if _n.startswith('test_') and callable(_v))} check3 tests passed")
