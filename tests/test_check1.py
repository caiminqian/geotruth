"""检查①（网络名与几何连通一致性）测试。

好样本：Demo 闭环原理图（VCC→R1→LED→GND，网表已验证）应零发现。
坏样本：对好样本源文件做真实格式变异（逐行记录 head||body| 格式不变）：
1. 删掉 VCC 线桩 LINE —— 复刻 Demo 历史缺陷（标号仅与引脚重合、无导线穿过）；
2. 在主连线上克隆第二个 VCC 标号 —— 同名异岛；
3. 主连线起点平移 5 单位 —— 引脚脱接 + 端点 near-miss。

运行：python -m pytest tests/ -q，或用纯 python runner 逐个调用 test_* 函数。
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import cli
from geotruth import check1 as check1_mod
from geotruth.check1 import check_connectivity
from geotruth.extract import placements
from geotruth.report_html import normalize_level

FIXTURE = Path(__file__).parent / "fixtures" / "demo" / "P1.esch2"

VCC_STUB_LINE_ID = "fa4da7def2e1dcee"   # LINE: (280,300)->(250,300)
MAIN_WIRE_LINE_ID = "c864037b41fab945"  # LINE: (320,300)->(480,300)
VCC_FLAG_COMP_ID = "d28a8ade45cd0fed"   # COMPONENT: VCC 标号 @ (280,300)


def _read_lines() -> list[str]:
    return FIXTURE.read_text(encoding="utf-8").splitlines()


def _split(line: str) -> tuple[dict, dict]:
    """与 parse.iter_records 同等宽容：空 body 或坏 JSON 返回空 dict。"""
    try:
        head_s, body_s = line.split("||", 1)
        body_s = body_s.rstrip("|")
        return json.loads(head_s), (json.loads(body_s) if body_s else {})
    except (ValueError, json.JSONDecodeError):
        return {}, {}


def _join(head: dict, body: dict) -> str:
    return json.dumps(head, ensure_ascii=False) + "||" + \
        json.dumps(body, ensure_ascii=False) + "|"


def _write_tmp(lines: list[str]) -> Path:
    f = tempfile.NamedTemporaryFile(
        "w", suffix=".esch2", delete=False, encoding="utf-8")
    f.write("\n".join(lines))
    f.close()
    return Path(f.name)


def _kinds(findings) -> list[str]:
    return [f.kind for f in findings]


def test_good_fixture_zero_findings():
    findings = check_connectivity(FIXTURE)
    assert findings == [], f"好样本应零发现，实际：{findings}"


def test_missing_vcc_stub_flag_unattached():
    lines = [ln for ln in _read_lines()
             if not (ln.strip().startswith("{")
                     and _split(ln)[0].get("id") == VCC_STUB_LINE_ID)]
    assert len(lines) == len(_read_lines()) - 1  # 确实删掉了一行
    findings = check_connectivity(_write_tmp(lines))
    kinds = _kinds(findings)
    assert kinds == ["NET_FLAG_UNATTACHED", "PIN_UNCONNECTED"]
    flag_hit = [f for f in findings if f.kind == "NET_FLAG_UNATTACHED"]
    assert len(flag_hit) == 1, f"实际发现：{findings}"
    flag = flag_hit[0]
    assert flag.net == "VCC"
    assert (flag.x, flag.y) == (280.0, 300.0)
    assert flag.detail == {"component_id": VCC_FLAG_COMP_ID}
    # 同一脱接点也是 R1 的引脚，应同时报引脚未连接
    assert kinds == ["NET_FLAG_UNATTACHED", "PIN_UNCONNECTED"]
    pin_hit = [f for f in findings if f.kind == "PIN_UNCONNECTED"]
    assert len(pin_hit) == 1, f"实际发现：{findings}"
    pin = pin_hit[0]
    assert (pin.x, pin.y) == (280.0, 300.0)
    assert pin.detail == {
        "designator": "R1",
        "part_id": "0603WAF1002T5E.1",
        "component_id": "082aed1b23535510",
    }


def test_duplicate_vcc_flag_creates_islands():
    lines = _read_lines()
    new_comp_id = "testvccflag0000001"
    extra: list[str] = []
    n_attr = 0
    for ln in lines:
        if "||" not in ln:
            continue
        head, body = _split(ln)
        if head.get("type") == "COMPONENT" and head.get("id") == VCC_FLAG_COMP_ID:
            body = dict(body, x=400)  # 落在主连线 (320..480,300) 上
            extra.append(_join(dict(head, id=new_comp_id), body))
        elif head.get("type") == "ATTR" and body.get("parentId") == VCC_FLAG_COMP_ID:
            n_attr += 1
            extra.append(_join(
                dict(head, id=f"testvccattr{n_attr:04d}"),
                dict(body, parentId=new_comp_id)))
    assert len(extra) == 16 and n_attr == 15, (len(extra), n_attr)  # 克隆确实生成
    findings = check_connectivity(_write_tmp(lines + extra))
    assert _kinds(findings) == ["SAME_NET_DISCONNECTED_ISLANDS"], f"实际发现：{findings}"
    hits = [f for f in findings
            if f.kind == "SAME_NET_DISCONNECTED_ISLANDS"]
    assert len(hits) == 1, f"实际发现：{findings}"
    assert hits[0].net == "VCC", f"实际发现：{findings}"


def test_same_net_disconnected_islands_detail():
    """同名异岛回归：exact kind + 关键 detail 字段（components 为两个根）。"""
    lines = _read_lines()
    new_comp_id = "regvccflag0000001"
    extra: list[str] = []
    n_attr = 0
    for ln in lines:
        if "||" not in ln:
            continue
        head, body = _split(ln)
        if head.get("type") == "COMPONENT" and head.get("id") == VCC_FLAG_COMP_ID:
            body = dict(body, x=400)  # 落在主连线 (320..480,300) 上
            extra.append(_join(dict(head, id=new_comp_id), body))
        elif head.get("type") == "ATTR" and body.get("parentId") == VCC_FLAG_COMP_ID:
            n_attr += 1
            extra.append(_join(
                dict(head, id=f"regvccattr{n_attr:04d}"),
                dict(body, parentId=new_comp_id)))
    assert len(extra) == 16 and n_attr == 15, (len(extra), n_attr)
    findings = check_connectivity(_write_tmp(lines + extra))
    hits = [f for f in findings
            if f.kind == "SAME_NET_DISCONNECTED_ISLANDS"]
    assert len(hits) == 1, f"实际发现：{findings}"
    hit = hits[0]
    assert hit.kind == "SAME_NET_DISCONNECTED_ISLANDS"
    assert hit.net == "VCC"
    assert hit.detail == {"components": [0, 1]}
    assert hit.message == "网络 VCC 的标号落在 2 个互不相连的导线分量上（同名异岛）"


def test_shifted_wire_start_near_miss():
    lines = []
    for ln in _read_lines():
        if "||" in ln and _split(ln)[0].get("id") == MAIN_WIRE_LINE_ID:
            head, body = _split(ln)
            assert body["startX"] == 320
            ln = _join(head, dict(body, startX=325))
        lines.append(ln)
    findings = check_connectivity(_write_tmp(lines))
    kinds = _kinds(findings)
    assert kinds == ["PIN_UNCONNECTED", "WIRE_ENDPOINT_NEAR_MISS"]
    nm = [f for f in findings if f.kind == "WIRE_ENDPOINT_NEAR_MISS"]
    assert len(nm) == 1, f"实际发现：{findings}"
    assert (nm[0].x, nm[0].y) == (325.0, 300.0)
    assert nm[0].detail == {
        "wire_id": "502da926e2406f5c",
        "target": [320.0, 300.0],
        "distance": 5.0,
    }
    assert kinds == ["PIN_UNCONNECTED", "WIRE_ENDPOINT_NEAR_MISS"]
    pin_hit = [f for f in findings if f.kind == "PIN_UNCONNECTED"]
    assert len(pin_hit) == 1, f"实际发现：{findings}"
    assert (pin_hit[0].x, pin_hit[0].y) == (320.0, 300.0)
    assert pin_hit[0].detail == {
        "designator": "R1",
        "part_id": "0603WAF1002T5E.1",
        "component_id": "082aed1b23535510",
    }


def test_wire_endpoint_near_miss_detail_exact_kind_and_fields():
    """专用回归：主连线起点平移 5 单位至 (325,300)，near-miss 精确。"""
    lines = []
    for ln in _read_lines():
        if "||" in ln and _split(ln)[0].get("id") == MAIN_WIRE_LINE_ID:
            head, body = _split(ln)
            assert body["startX"] == 320
            ln = _join(head, dict(body, startX=325))
        lines.append(ln)
    assert len(lines) == len(_read_lines())
    findings = check_connectivity(_write_tmp(lines))
    hits = [f for f in findings if f.kind == "WIRE_ENDPOINT_NEAR_MISS"]
    assert len(hits) == 1, f"实际发现：{findings}"
    hit = hits[0]
    assert hit.kind == "WIRE_ENDPOINT_NEAR_MISS"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # check1 无 severity 字段
    assert normalize_level(serialized) == "HARD"  # 默认 HARD 级别
    assert serialized["kind"] == "WIRE_ENDPOINT_NEAR_MISS"
    assert serialized["net"] is None
    assert serialized["x"] == 325.0
    assert serialized["y"] == 300.0
    assert serialized["detail"] == {
        "wire_id": "502da926e2406f5c",
        "target": [320.0, 300.0],
        "distance": 5.0,
    }
    assert serialized["message"] == (
        "导线端点 (325,300) 距连接点 (320,300) 仅 5.0 单位却未接上"
        "（疑似差一点没连上）"
    )
    assert serialized == {
        "kind": "WIRE_ENDPOINT_NEAR_MISS",
        "net": None,
        "x": 325.0,
        "y": 300.0,
        "detail": {
            "wire_id": "502da926e2406f5c",
            "target": [320.0, 300.0],
            "distance": 5.0,
        },
        "message": (
            "导线端点 (325,300) 距连接点 (320,300) 仅 5.0 单位却未接上"
            "（疑似差一点没连上）"
        ),
    }


def test_pin_unconnected_detail_exact_kind_and_fields():
    """专用回归：删掉 VCC 线桩后 R1 引脚未连接，kind/severity/detail/message 精确。"""
    lines = [ln for ln in _read_lines()
             if not (ln.strip().startswith("{")
                     and _split(ln)[0].get("id") == VCC_STUB_LINE_ID)]
    assert len(lines) == len(_read_lines()) - 1
    findings = check_connectivity(_write_tmp(lines))
    hits = [f for f in findings if f.kind == "PIN_UNCONNECTED"]
    assert len(hits) == 1, f"实际发现：{findings}"
    hit = hits[0]
    assert hit.kind == "PIN_UNCONNECTED"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # check1 无 severity 字段
    assert normalize_level(serialized) == "HARD"  # 默认 HARD 级别
    assert serialized["kind"] == "PIN_UNCONNECTED"
    assert serialized["net"] is None
    assert serialized["x"] == 280.0
    assert serialized["y"] == 300.0
    assert serialized["detail"] == {
        "designator": "R1",
        "part_id": "0603WAF1002T5E.1",
        "component_id": "082aed1b23535510",
    }
    assert serialized["message"] == (
        "器件 R1 有引脚在 (280,300) 未落在任何导线段上"
    )
    assert serialized == {
        "kind": "PIN_UNCONNECTED",
        "net": None,
        "x": 280.0,
        "y": 300.0,
        "detail": {
            "designator": "R1",
            "part_id": "0603WAF1002T5E.1",
            "component_id": "082aed1b23535510",
        },
        "message": (
            "器件 R1 有引脚在 (280,300) 未落在任何导线段上"
        ),
    }


def test_floating_wire_detected():
    """悬空导线：一条导线分量上既无引脚也无标号，应报 FLOATING_WIRE。"""
    lines = _read_lines()
    extra: list[str] = []
    for ln in lines:
        if "||" not in ln:
            continue
        head, body = _split(ln)
        if head.get("type") == "WIRE" and head.get("id") == "502da926e2406f5c":
            extra.append(_join(dict(head, id="floatwire0000001"), body))
        elif head.get("type") == "LINE" and head.get("id") == MAIN_WIRE_LINE_ID:
            extra.append(_join(
                dict(head, id="floatline0000001"),
                dict(body, lineGroup="floatwire0000001",
                     startX=900, startY=900, endX=950, endY=900)))
    assert len(extra) == 2  # WIRE + LINE 克隆均生成
    findings = check_connectivity(_write_tmp(lines + extra))
    hits = [f for f in findings if f.kind == "FLOATING_WIRE"]
    assert len(hits) == 1, f"实际发现：{findings}"
    assert hits[0].detail == {"wire_ids": ["floatwire0000001"]}


def test_floating_wire_detail_exact_kind_and_fields():
    """专用回归：克隆孤立导线，FLOATING_WIRE 的 kind/severity/detail/message 精确。"""
    lines = _read_lines()
    extra: list[str] = []
    for ln in lines:
        if "||" not in ln:
            continue
        head, body = _split(ln)
        if head.get("type") == "WIRE" and head.get("id") == "502da926e2406f5c":
            extra.append(_join(dict(head, id="floatwire0000001"), body))
        elif head.get("type") == "LINE" and head.get("id") == MAIN_WIRE_LINE_ID:
            extra.append(_join(
                dict(head, id="floatline0000001"),
                dict(body, lineGroup="floatwire0000001",
                     startX=900, startY=900, endX=950, endY=900)))
    assert len(extra) == 2
    findings = check_connectivity(_write_tmp(lines + extra))
    hits = [f for f in findings if f.kind == "FLOATING_WIRE"]
    assert len(hits) == 1, f"实际发现：{findings}"
    hit = hits[0]
    assert hit.kind == "FLOATING_WIRE"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # check1 无 severity 字段
    assert normalize_level(serialized) == "HARD"  # 默认 HARD 级别
    assert serialized["kind"] == "FLOATING_WIRE"
    assert serialized["net"] is None
    assert serialized["x"] is None
    assert serialized["y"] is None
    assert serialized["detail"] == {"wire_ids": ["floatwire0000001"]}
    assert serialized["message"] == (
        "导线分量上既无器件引脚也无网络标号（悬空导线）"
    )
    assert serialized == {
        "kind": "FLOATING_WIRE",
        "net": None,
        "x": None,
        "y": None,
        "detail": {"wire_ids": ["floatwire0000001"]},
        "message": (
            "导线分量上既无器件引脚也无网络标号（悬空导线）"
        ),
    }


def test_net_flag_unattached_detail_exact_kind_and_fields():
    """专用回归：删掉 VCC 线桩后 VCC 标号脱接，kind/severity/detail/message 精确。"""
    lines = [ln for ln in _read_lines()
             if not (ln.strip().startswith("{")
                     and _split(ln)[0].get("id") == VCC_STUB_LINE_ID)]
    assert len(lines) == len(_read_lines()) - 1
    findings = check_connectivity(_write_tmp(lines))
    hits = [f for f in findings if f.kind == "NET_FLAG_UNATTACHED"]
    assert len(hits) == 1, f"实际发现：{findings}"
    hit = hits[0]
    assert hit.kind == "NET_FLAG_UNATTACHED"
    serialized = hit.to_dict()
    assert "severity" not in serialized  # check1 无 severity 字段
    assert normalize_level(serialized) == "HARD"  # 默认 HARD 级别
    assert serialized["kind"] == "NET_FLAG_UNATTACHED"
    assert serialized["net"] == "VCC"
    assert serialized["x"] == 280.0
    assert serialized["y"] == 300.0
    assert serialized["detail"] == {
        "component_id": "d28a8ade45cd0fed",
    }
    assert serialized["message"] == (
        "网络标号 VCC 在 (280,300) 未落在任何导线段上"
        "——仅与引脚坐标重合不构成连接"
    )
    assert serialized == {
        "kind": "NET_FLAG_UNATTACHED",
        "net": "VCC",
        "x": 280.0,
        "y": 300.0,
        "detail": {"component_id": "d28a8ade45cd0fed"},
        "message": (
            "网络标号 VCC 在 (280,300) 未落在任何导线段上"
            "——仅与引脚坐标重合不构成连接"
        ),
    }


def _mutate_components(**changes) -> Path:
    lines = []
    for ln in _read_lines():
        head, body = _split(ln)
        if head.get("type") == "COMPONENT":
            body = dict(body, **changes)
            lines.append(_join(head, body))
        else:
            lines.append(ln)
    return _write_tmp(lines)


def test_malformed_transform_inputs_counted_not_guessed():
    # Round NU：与 check2 同口径。isMirror="false" 不得误翻转；
    # rotation 字符串/bool/NaN/inf 不得静默进几何，"abc" 不得抛错；
    # 只计数披露并回退默认（角 0、非镜像）。None 未设不计数。
    n = len(placements(FIXTURE))
    assert n > 0
    for bad_angle in ("180", "abc", True, float("nan"), float("inf")):
        tmp = _mutate_components(rotation=bad_angle, isMirror="false")
        stats = {"malformed_rotation_inputs": 0,
                 "malformed_mirror_inputs": 0}
        check_connectivity(tmp, stats)  # 此前 "abc" 在此抛 ValueError
        # 变异给空 COMPONENT 墓碑补了非空 body（仍缺 x/y）：Round QW
        # 起按非空坐标畸形记录计一次，rotation/mirror 计数不变。
        # Round TI：NaN/Infinity 常量另计非有限常量（n+1 含墓碑）。
        expected = {"malformed_rotation_inputs": n,
                    "malformed_mirror_inputs": n,
                    "malformed_check1_component_coordinate_inputs": 1}
        if isinstance(bad_angle, float):
            expected["malformed_record_nonfinite_constants"] = n + 1
        assert stats == expected, (bad_angle, stats)
        stats2 = {"malformed_rotation_inputs": 0,
                  "malformed_mirror_inputs": 0}
        got = placements(tmp, stats2)
        # Round QX：同一墓碑补 body 记录在 placements 侧亦计一次
        # 坐标畸形，rotation/mirror 计数不变。
        expected2 = {"malformed_rotation_inputs": n,
                     "malformed_mirror_inputs": n,
                     "malformed_placement_coordinate_inputs": 1}
        if isinstance(bad_angle, float):
            expected2["malformed_record_nonfinite_constants"] = n + 1
        assert stats2 == expected2, (bad_angle, stats2)
        assert all(p.rotation == 0.0 and p.mirror is False
                   for p in got), got
    # None 视为未设：不计数、不抛错（此前 float(None) 抛 TypeError）。
    tmp = _mutate_components(rotation=None, isMirror=None)
    stats = {"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0}
    check_connectivity(tmp, stats)
    assert stats == {"malformed_rotation_inputs": 0,
                     "malformed_mirror_inputs": 0,
                     "malformed_check1_component_coordinate_inputs": 1}, stats
    assert all(p.rotation == 0.0 and p.mirror is False
               for p in placements(tmp))
    # 合法布尔 true 是真镜像，不计数。
    tmp = _mutate_components(isMirror=True)
    stats = {"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0}
    got = placements(tmp, stats)
    assert stats["malformed_mirror_inputs"] == 0, stats
    assert all(p.mirror is True for p in got), got


def test_cli_malformed_transform_dynamic_keys_only_when_nonzero():
    # 零畸形基线 schema 不变（无动态键）；非零才出现计数键。
    baseline1 = cli.check1(str(FIXTURE))
    assert set(baseline1) == {"file", "findings"}, baseline1.keys()
    baseline_scan = cli.scan(str(FIXTURE))
    assert set(baseline_scan) == {"file", "inventory", "placements"}, \
        baseline_scan.keys()
    n = len(placements(FIXTURE))
    tmp = _mutate_components(rotation="180", isMirror="false")
    result1 = cli.check1(str(tmp))
    assert result1["malformed_rotation_inputs"] == n, result1.keys()
    assert result1["malformed_mirror_inputs"] == n, result1.keys()
    result_scan = cli.scan(str(tmp))
    assert result_scan["malformed_rotation_inputs"] == n
    assert result_scan["malformed_mirror_inputs"] == n
    assert all(p["rotation"] == 0.0 and p["mirror"] is False
               for p in result_scan["placements"])


_QO_KEYS = (
    "malformed_rotation_inputs", "malformed_mirror_inputs",
    "malformed_check1_attr_parent_id_inputs",
    "malformed_check1_attr_key_inputs",
    "malformed_check1_pin_part_id_inputs",
    "malformed_check1_component_head_id_inputs",
    "malformed_check1_component_part_id_inputs",
    "malformed_check1_line_group_inputs",
    "malformed_check1_designator_inputs",
    "malformed_check1_global_net_name_inputs",
)


def _qo_stats() -> dict:
    return {k: 0 for k in _QO_KEYS}


def _write_records(records: list[tuple[dict, dict]]) -> Path:
    return _write_tmp([_join(h, b) for h, b in records])


def test_qo_attr_parent_id_key_strict_coercion():
    # Round QO：ATTR parentId/key 只认字符串，畸形计数不猜 join。
    comp = ({"type": "COMPONENT", "id": "123"},
            {"x": 0, "y": 0, "partId": "P1"})
    legal = ({"type": "ATTR", "id": "a1"},
             {"parentId": "123", "key": "Designator", "value": "R9"})
    st = _qo_stats()
    insts, segs, pins = check1_mod._load(_write_records([comp, legal]), st)
    assert [i.inst_id for i in insts] == ["123"]
    assert insts[0].designator == "R9"
    assert all(st[k] == 0 for k in _QO_KEYS), st
    # 真值/假值非字符串 parentId 均计数、不伪造到合法字符串 id "123"。
    for bad in (123, True, False, 0, [], {}):
        attr = ({"type": "ATTR", "id": "a1"},
                {"parentId": bad, "key": "Designator", "value": "R9"})
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([comp, attr]), st)
        assert insts[0].designator is None, (bad, insts[0])
        assert st["malformed_check1_attr_parent_id_inputs"] == 1, (bad, st)
        assert st["malformed_check1_attr_key_inputs"] == 0, (bad, st)
    # 缺失/None 未设不计数。
    for attr_body in ({"key": "Designator", "value": "R9"},
                      {"parentId": None, "key": "Designator",
                       "value": "R9"}):
        attr = ({"type": "ATTR", "id": "a1"}, attr_body)
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([comp, attr]), st)
        assert insts[0].designator is None
        assert st["malformed_check1_attr_parent_id_inputs"] == 0, st
    # key 同样严格；parentId 缺失时畸形 key 仍独立读取计数（QN 读序）。
    for bad in (123, True, False, 0, [], {}):
        attr = ({"type": "ATTR", "id": "a1"},
                {"parentId": "123", "key": bad, "value": "R9"})
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([comp, attr]), st)
        assert insts[0].designator is None, (bad, insts[0])
        assert st["malformed_check1_attr_key_inputs"] == 1, (bad, st)
        assert st["malformed_check1_attr_parent_id_inputs"] == 0, (bad, st)
    attr = ({"type": "ATTR", "id": "a1"},
            {"key": bad, "value": "R9"})
    st = _qo_stats()
    check1_mod._load(_write_records([comp, attr]), st)
    assert st["malformed_check1_attr_key_inputs"] == 1, st
    for key_body in ({}, {"parentId": "123", "value": "R9"},
                     {"parentId": "123", "key": None, "value": "R9"}):
        attr = ({"type": "ATTR", "id": "a1"}, key_body)
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([comp, attr]), st)
        assert insts[0].designator is None
        assert st["malformed_check1_attr_key_inputs"] == 0, st


def test_qo_pin_component_part_id_head_id_strict_coercion():
    # Round QO：PIN/COMPONENT partId 与 COMPONENT head id 严格 join。
    comp = ({"type": "COMPONENT", "id": "c1"},
            {"x": 0, "y": 0, "partId": "P1"})
    pin = ({"type": "PIN", "id": "p1"}, {"x": 5, "y": 5, "partId": "P1"})
    st = _qo_stats()
    insts, _, pins = check1_mod._load(_write_records([comp, pin]), st)
    assert pins == {"P1": [(5.0, 5.0)]}, pins
    assert all(st[k] == 0 for k in _QO_KEYS), st
    # PIN partId=123 不得强制成 "123" 命中合法字符串 partId="123"。
    comp123 = ({"type": "COMPONENT", "id": "c1"},
               {"x": 0, "y": 0, "partId": "123"})
    for bad in (123, True, False, 0, [], {}):
        badpin = ({"type": "PIN", "id": "p1"},
                  {"x": 5, "y": 5, "partId": bad})
        st = _qo_stats()
        insts, _, pins = check1_mod._load(
            _write_records([comp123, badpin]), st)
        assert pins == {}, (bad, pins)
        assert st["malformed_check1_pin_part_id_inputs"] == 1, (bad, st)
    for pin_body in ({"x": 5, "y": 5}, {"x": 5, "y": 5, "partId": None}):
        badpin = ({"type": "PIN", "id": "p1"}, pin_body)
        st = _qo_stats()
        check1_mod._load(_write_records([comp, badpin]), st)
        assert st["malformed_check1_pin_part_id_inputs"] == 0, st
    # x/y 缺失门先于 partId：不读 partId、不计数。
    nopos = ({"type": "PIN", "id": "p1"}, {"partId": 123})
    st = _qo_stats()
    check1_mod._load(_write_records([comp, nopos]), st)
    assert st["malformed_check1_pin_part_id_inputs"] == 0, st
    # COMPONENT partId 畸形计数一次且不建实例（PIN 合法也不成 join）。
    legal_pin = ({"type": "PIN", "id": "p1"},
                 {"x": 5, "y": 5, "partId": "123"})
    for bad in (123, True, False, 0, [], {}):
        badcomp = ({"type": "COMPONENT", "id": "c1"},
                   {"x": 0, "y": 0, "partId": bad})
        st = _qo_stats()
        insts, _, _ = check1_mod._load(
            _write_records([badcomp, legal_pin]), st)
        assert insts == [], (bad, insts)
        assert st["malformed_check1_component_part_id_inputs"] == 1, (bad, st)
        assert st["malformed_check1_component_head_id_inputs"] == 0, (bad, st)
    for comp_body in ({"x": 0, "y": 0}, {"x": 0, "y": 0, "partId": None}):
        badcomp = ({"type": "COMPONENT", "id": "c1"}, comp_body)
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([badcomp]), st)
        assert insts == []
        assert st["malformed_check1_component_part_id_inputs"] == 0, st
    # COMPONENT head id 畸形：计数且不与合法 parentId "123" 成 join。
    attr = ({"type": "ATTR", "id": "a1"},
            {"parentId": "123", "key": "Designator", "value": "R9"})
    for bad in (123, True, False, 0, [], {}):
        badcomp = ({"type": "COMPONENT", "id": bad},
                   {"x": 0, "y": 0, "partId": "P1"})
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([badcomp, attr]), st)
        assert [i.inst_id for i in insts] == [""]
        assert insts[0].designator is None, (bad, insts[0])
        assert st["malformed_check1_component_head_id_inputs"] == 1, (bad, st)
    for head in ({}, {"id": None}):
        tr = ({"type": "COMPONENT", **head}, {"x": 0, "y": 0, "partId": "P1"})
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([tr]), st)
        assert [i.inst_id for i in insts] == [""]
        assert st["malformed_check1_component_head_id_inputs"] == 0, st
    # partId 门关掉的 COMPONENT 不读 head id、不计数。
    skip = ({"type": "COMPONENT", "id": 123}, {"x": 0, "y": 0})
    st = _qo_stats()
    check1_mod._load(_write_records([skip]), st)
    assert st["malformed_check1_component_head_id_inputs"] == 0, st


def test_qo_line_group_strict_coercion():
    # Round QO：LINE lineGroup 只认字符串，畸形计数回退 ""。
    for bad in (123, True, False, 0, [], {}):
        rec = ({"type": "LINE", "id": "l1"},
               {"startX": 0, "startY": 0, "endX": 10, "endY": 0,
                "lineGroup": bad})
        st = _qo_stats()
        _, segs, _ = check1_mod._load(_write_records([rec]), st)
        assert [s.wire_id for s in segs] == [""], (bad, segs)
        assert st["malformed_check1_line_group_inputs"] == 1, (bad, st)
    for body in ({"startX": 0, "startY": 0, "endX": 10, "endY": 0},
                 {"startX": 0, "startY": 0, "endX": 10, "endY": 0,
                  "lineGroup": None}):
        rec = ({"type": "LINE", "id": "l1"}, body)
        st = _qo_stats()
        _, segs, _ = check1_mod._load(_write_records([rec]), st)
        assert [s.wire_id for s in segs] == [""]
        assert st["malformed_check1_line_group_inputs"] == 0, st
    # 合法字符串原样（不 strip），不计数。
    rec = ({"type": "LINE", "id": "l1"},
           {"startX": 0, "startY": 0, "endX": 10, "endY": 0,
            "lineGroup": " g1 "})
    st = _qo_stats()
    _, segs, _ = check1_mod._load(_write_records([rec]), st)
    assert [s.wire_id for s in segs] == [" g1 "]
    assert st["malformed_check1_line_group_inputs"] == 0, st


def test_qo_designator_global_net_name_strict_coercion():
    # Round QO：设计符/网络名标签值只认字符串，畸形计数回退 None。
    comp = ({"type": "COMPONENT", "id": "c1"},
            {"x": 0, "y": 0, "partId": "P1"})
    for key, counter, field in (
            ("Designator", "malformed_check1_designator_inputs",
             "designator"),
            ("Global Net Name",
             "malformed_check1_global_net_name_inputs", "net_name")):
        attr = ({"type": "ATTR", "id": "a1"},
                {"parentId": "c1", "key": key, "value": "X1"})
        st = _qo_stats()
        insts, _, _ = check1_mod._load(_write_records([comp, attr]), st)
        assert getattr(insts[0], field) == "X1"
        assert st[counter] == 0, st
        for bad in (123, True, False, 0, [], {}):
            attr = ({"type": "ATTR", "id": "a1"},
                    {"parentId": "c1", "key": key, "value": bad})
            st = _qo_stats()
            insts, _, _ = check1_mod._load(
                _write_records([comp, attr]), st)
            assert getattr(insts[0], field) is None, (key, bad, insts[0])
            assert st[counter] == 1, (key, bad, st)
        # 缺失/None 与合法空串（既有真值门）不计数、落 None。
        for body in ({"parentId": "c1", "key": key},
                     {"parentId": "c1", "key": key, "value": None},
                     {"parentId": "c1", "key": key, "value": ""}):
            attr = ({"type": "ATTR", "id": "a1"}, body)
            st = _qo_stats()
            insts, _, _ = check1_mod._load(
                _write_records([comp, attr]), st)
            assert getattr(insts[0], field) is None, (key, body)
            assert st[counter] == 0, (key, body, st)
    # 逐实例计数：两个合法 COMPONENT 共享 head id 各读一次。
    attr = ({"type": "ATTR", "id": "a1"},
            {"parentId": "c1", "key": "Designator", "value": 7})
    st = _qo_stats()
    insts, _, _ = check1_mod._load(
        _write_records([comp, comp, attr]), st)
    assert len(insts) == 2
    assert st["malformed_check1_designator_inputs"] == 2, st


def test_qo_cli_dynamic_keys_and_scan_unaffected():
    # 八站点畸形各自只带非零动态键；scan 不走 _load，不受影响。
    recs = [
        ({"type": "COMPONENT", "id": "c1"},
         {"x": 0, "y": 0, "partId": "P1"}),
        ({"type": "ATTR", "id": "a1"},
         {"parentId": "c1", "key": "Designator", "value": 7}),
        ({"type": "ATTR", "id": "a2"},
         {"parentId": "c1", "key": "Global Net Name", "value": 8}),
        ({"type": "COMPONENT", "id": 123},
         {"x": 1, "y": 1, "partId": "P1"}),
        ({"type": "COMPONENT", "id": "c2"},
         {"x": 2, "y": 2, "partId": 456}),
        ({"type": "PIN", "id": "p1"},
         {"x": 3, "y": 3, "partId": 789}),
        ({"type": "ATTR", "id": "a3"},
         {"parentId": 11, "key": 22, "value": "v"}),
        ({"type": "LINE", "id": "l1"},
         {"startX": 0, "startY": 0, "endX": 10, "endY": 0,
          "lineGroup": 33}),
    ]
    tmp = _write_records(recs)
    result = cli.check1(str(tmp))
    expected = {
        "malformed_check1_attr_parent_id_inputs": 1,
        "malformed_check1_attr_key_inputs": 1,
        "malformed_check1_pin_part_id_inputs": 1,
        "malformed_check1_component_head_id_inputs": 1,
        "malformed_check1_component_part_id_inputs": 1,
        "malformed_check1_line_group_inputs": 1,
        "malformed_check1_designator_inputs": 1,
        "malformed_check1_global_net_name_inputs": 1,
    }
    for k, v in expected.items():
        assert result.get(k) == v, (k, result.get(k), result.keys())
    scan_result = cli.scan(str(tmp))
    # Round QP：scan 现在有自己的 placement partId 计数键（COMPONENT
    # partId=456 计 1）；check1 的畸形键仍不出现在 scan 输出。
    assert scan_result.get("malformed_placement_part_id_inputs") == 1, \
        scan_result.keys()
    assert not any(k != "malformed_placement_part_id_inputs"
                   and ("malformed" in k or k.endswith("_inputs"))
                   for k in scan_result), scan_result.keys()


def test_qp_placement_part_id_strict_coercion():
    # Round QP：COMPONENT partId 只认字符串原样；缺失/None 不计数回退 ""；
    # 在场非字符串（含 0/False/[]/{}）逐放置记录计数一次并回退 ""。
    legal_recs = [
        ({"type": "COMPONENT", "id": "c1"}, {"x": 1, "y": 1, "partId": "P1"}),
        ({"type": "COMPONENT", "id": "c2"},
         {"x": 2, "y": 1, "partId": " padded "}),
        ({"type": "COMPONENT", "id": "c3"}, {"x": 3, "y": 1, "partId": ""}),
        ({"type": "COMPONENT", "id": "c4"}, {"x": 4, "y": 1}),
        ({"type": "COMPONENT", "id": "c5"}, {"x": 5, "y": 1, "partId": None}),
    ]
    st = {"malformed_placement_part_id_inputs": 0}
    got = placements(_write_records(legal_recs), st)
    assert [p.part_id for p in got] == ["P1", " padded ", "", "", ""], got
    assert st["malformed_placement_part_id_inputs"] == 0, st
    for bad in (123, True, False, 0, [1], {"a": 1}, 1.5):
        recs = [
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 1, "y": 1, "partId": "P1"}),
            ({"type": "COMPONENT", "id": "c2"},
             {"x": 2, "y": 1, "partId": bad}),
            ({"type": "COMPONENT", "id": "c3"},
             {"x": 3, "y": 1, "partId": bad}),
        ]
        st = {"malformed_placement_part_id_inputs": 0}
        got = placements(_write_records(recs), st)
        assert [p.part_id for p in got] == ["P1", "", ""], (bad, got)
        assert st["malformed_placement_part_id_inputs"] == 2, (bad, st)
        # stats 缺省不抛错，仍回退 ""。
        assert [p.part_id for p in placements(_write_records(recs))] == \
            ["P1", "", ""], bad


def test_qp_scan_dynamic_key_and_check1_unaffected():
    # Boxed scalar / list / dict / null / missing: scan 动态键只在非零时出现，
    # check1 走 _load 不读 placements，不出现 placement 计数键。
    recs = [
        ({"type": "COMPONENT", "id": "c1"},
         {"x": 1, "y": 1, "partId": "P1"}),
        ({"type": "COMPONENT", "id": "c2"},
         {"x": 2, "y": 1, "partId": 123}),
        ({"type": "COMPONENT", "id": "c3"},
         {"x": 3, "y": 1, "partId": False}),
        ({"type": "COMPONENT", "id": "c4"},
         {"x": 4, "y": 1, "partId": [1]}),
        ({"type": "COMPONENT", "id": "c5"},
         {"x": 5, "y": 1, "partId": None}),
        ({"type": "COMPONENT", "id": "c6"}, {"x": 6, "y": 1}),
    ]
    tmp = _write_records(recs)
    sc = cli.scan(str(tmp))
    assert sc["malformed_placement_part_id_inputs"] == 3, sc.keys()
    assert [p["part_id"] for p in sc["placements"]] == \
        ["P1", "", "", "", "", ""], sc["placements"]
    c1 = cli.check1(str(tmp))
    assert "malformed_placement_part_id_inputs" not in c1, c1.keys()
    # 零畸形合成文件：scan 无该动态键。
    tmp_ok = _write_records(recs[:1])
    sc_ok = cli.scan(str(tmp_ok))
    assert "malformed_placement_part_id_inputs" not in sc_ok, sc_ok.keys()


def test_qt_line_endpoint_inputs_counted_not_guessed():
    # Round QT：check1 LINE 端点只认有限数字（int/float 非 bool）与可
    # float() 为有限数的数字字符串；缺失/None/bool/容器/非数字串/
    # NaN/inf/溢出大整数整条 LINE 跳过一次并计数，线段不入几何。
    key = "malformed_check1_line_endpoint_inputs"

    def probe(body, extra=()):
        rec = ({"type": "LINE", "id": "l1"}, body)
        st = {}
        _, segs, _ = check1_mod._load(
            _write_records([rec, *extra]), st)
        return [(s.wire_id, s.a, s.b) for s in segs], st

    # 合法输入：int/float/数字字符串保持接受（不计数、线段保留）。
    for legal, want in (
        ({"startX": 0, "startY": 0, "endX": 10, "endY": 0},
         [("", (0.0, 0.0), (10.0, 0.0))]),
        ({"startX": 0.0, "startY": 0.0, "endX": 10.5, "endY": 0.0},
         [("", (0.0, 0.0), (10.5, 0.0))]),
        ({"startX": "0", "startY": "0", "endX": "10", "endY": "0"},
         [("", (0.0, 0.0), (10.0, 0.0))]),
        ({"startX": "0.0", "startY": "0.0", "endX": "10.5",
          "endY": "0.0"},
         [("", (0.0, 0.0), (10.5, 0.0))]),
        ({"startX": 0, "startY": 0, "endX": 10, "endY": 0,
          "lineGroup": " g1 "},
         [(" g1 ", (0.0, 0.0), (10.0, 0.0))]),
    ):
        segs, st = probe(legal)
        assert segs == want, (legal, segs)
        assert key not in st, (legal, st)

    # 退化线段 start == end：Round TJ 起与 check2 同口径，
    # 不入几何并计数披露（零长段曾压掉标号/引脚未附着判定）。
    segs, st = probe({"startX": 5, "startY": 0,
                      "endX": 5, "endY": 0})
    assert segs == [], segs
    assert st == {"malformed_check1_degenerate_line_inputs": 1}, st

    # 畸形端点：整条 LINE 跳过并逐记录计数一次；多端点同时畸形
    # 也只计一次；bool 明确拒绝（True/False 均计数）。
    bads = [
        {},
        {"startX": 0, "startY": 0, "endX": 10},  # 缺 endY
        {"startX": None, "startY": 0, "endX": 10, "endY": 0},
        {"startX": 0, "startY": None, "endX": 10, "endY": 0},
        {"startX": [0], "startY": 0, "endX": 10, "endY": 0},
        {"startX": {"a": 1}, "startY": 0, "endX": 10, "endY": 0},
        {"startX": "abc", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "", "startY": 0, "endX": 10, "endY": 0},
        {"startX": True, "startY": 0, "endX": 10, "endY": 0},
        {"startX": False, "startY": 0, "endX": 10, "endY": 0},
        {"startX": "nan", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "inf", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "-inf", "startY": 0, "endX": 10, "endY": 0},
        {"startX": "Infinity", "startY": 0, "endX": 10, "endY": 0},
        {"startX": float("nan"), "startY": 0, "endX": 10, "endY": 0},
        {"startX": float("inf"), "startY": 0, "endX": 10, "endY": 0},
        {"startX": float("-inf"), "startY": 0, "endX": 10, "endY": 0},
        {"startX": 10 ** 400, "startY": 0, "endX": 10, "endY": 0},
        {"startX": None, "startY": None, "endX": None, "endY": None},
    ]
    for bad in bads:
        segs, st = probe(bad)
        # Round TI：NaN/Infinity 常量另计非有限常量一次。
        expected = {key: 1}
        if any(isinstance(v, float) for v in bad.values()):
            expected["malformed_record_nonfinite_constants"] = 1
        assert segs == [] and st == expected, (bad, segs, st)

    # 多条畸形 LINE 逐条计数（l2 不参与几何，l1 仍解码）。
    segs, st = probe(
        {"startX": 0, "startY": 0, "endX": 10, "endY": 0},
        extra=(({"type": "LINE", "id": "l2"},
                {"startX": None, "startY": 0,
                 "endX": 10, "endY": 0}),),
    )
    assert segs == [("", (0.0, 0.0), (10.0, 0.0))], segs
    assert st == {key: 1}, st
    segs, st = probe(
        {"startX": "x", "startY": 0, "endX": 10, "endY": 0},
        extra=(({"type": "LINE", "id": "l2"},
                {"startX": 0, "startY": 0, "endX": [], "endY": 0}),),
    )
    assert segs == [] and st == {key: 2}, (segs, st)

    # 畸形端点上的 lineGroup 仍按原读序读取计数；端点跳过后线段不入几何。
    segs, st = probe({"startX": None, "startY": 0,
                      "endX": 10, "endY": 0, "lineGroup": 33})
    assert segs == [], segs
    assert st == {"malformed_check1_line_group_inputs": 1,
                  key: 1}, st

    # cli.check1：零畸形不出现动态键；畸形记录非零才带计数键。
    baseline = cli.check1(str(FIXTURE))
    assert key not in baseline, baseline.keys()
    tmp = _write_records([
        ({"type": "LINE", "id": "l1"},
         {"startX": None, "startY": 0, "endX": 10, "endY": 0}),
        ({"type": "LINE", "id": "l2"},
         {"startX": 0, "startY": 0, "endX": "abc", "endY": 0}),
    ])
    result = cli.check1(str(tmp))
    assert result.get(key) == 2, result



def test_qw_pin_component_coordinate_inputs_counted_not_guessed():
    # Round QW：PIN/COMPONENT 的 x/y 严格有限判定（复用 QT/QV 同款
    # helper）：有限 int/float（排除 bool）与可 float() 为有限数的
    # 数字字符串合法、不计数；缺失/None/bool/容器/非数字串/NaN/inf/
    # 溢出大整数整条跳过并逐记录计数一次（空 body 墓碑跳过不计数），
    # 畸形不消费 partId/head id/rotation/mirror/designator/net_name。
    pin_key = "malformed_check1_pin_coordinate_inputs"
    comp_key = "malformed_check1_component_coordinate_inputs"

    def probe(typ, body, extra=()):
        rec = ({"type": typ, "id": "r1"}, body)
        st = {}
        insts, segs, pins = check1_mod._load(
            _write_records([rec, *extra]), st)
        return insts, pins, st

    # 合法输入：int/float/数字字符串保持接受（不计数）。
    for typ, body in (
        ("PIN", {"x": 5, "y": 6, "partId": "P1"}),
        ("PIN", {"x": 5.5, "y": -6.25, "partId": "P1"}),
        ("PIN", {"x": "5", "y": "6.5", "partId": "P1"}),
        ("PIN", {"x": "0", "y": "0", "partId": "P1"}),
        ("COMPONENT", {"x": 1, "y": 2, "partId": "P1"}),
        ("COMPONENT", {"x": 1.5, "y": -2.75, "partId": "P1"}),
        ("COMPONENT", {"x": "1", "y": "2.5", "partId": "P1"}),
    ):
        insts, pins, st = probe(typ, body)
        assert pin_key not in st and comp_key not in st, (typ, body, st)
        if typ == "PIN":
            assert pins == {"P1": [(float(body["x"]), float(body["y"]))]}
            assert insts == []
        else:
            assert [(i.x, i.y) for i in insts] == \
                [(float(body["x"]), float(body["y"]))]
            assert pins == {}

    # 空 body 删除墓碑：两站点均跳过、不计数。
    for typ in ("PIN", "COMPONENT"):
        insts, pins, st = probe(typ, {})
        assert insts == [] and pins == {} and st == {}, (typ, st)

    # 畸形坐标（两站点各 19 种形态）：整条跳过并逐记录计数一次。
    bads = [
        {"x": None, "y": 0, "partId": "P1"},
        {"x": 0, "y": None, "partId": "P1"},
        {"y": 0, "partId": "P1"},
        {"x": 0, "partId": "P1"},
        {"x": True, "y": 0, "partId": "P1"},
        {"x": False, "y": 0, "partId": "P1"},
        {"x": [0], "y": 0, "partId": "P1"},
        {"x": {"a": 1}, "y": 0, "partId": "P1"},
        {"x": "abc", "y": 0, "partId": "P1"},
        {"x": "", "y": 0, "partId": "P1"},
        {"x": "nan", "y": 0, "partId": "P1"},
        {"x": "inf", "y": 0, "partId": "P1"},
        {"x": "-inf", "y": 0, "partId": "P1"},
        {"x": "Infinity", "y": 0, "partId": "P1"},
        {"x": float("nan"), "y": 0, "partId": "P1"},
        {"x": float("inf"), "y": 0, "partId": "P1"},
        {"x": float("-inf"), "y": 0, "partId": "P1"},
        {"x": 10 ** 400, "y": 0, "partId": "P1"},
        {"x": None, "y": None, "partId": "P1"},
    ]
    for typ, key in (("PIN", pin_key), ("COMPONENT", comp_key)):
        for bad in bads:
            insts, pins, st = probe(typ, bad)
            assert insts == [] and pins == {}, (typ, bad, insts, pins)
            expected = {key: 1}
            if any(isinstance(v, float) for v in bad.values()):
                expected["malformed_record_nonfinite_constants"] = 1
            assert st == expected, (typ, bad, st)

    # 多条畸形逐条计数；合法记录仍解码（PIN/COMPONENT 混合各计各键）。
    insts, pins, st = probe(
        "PIN", {"x": 1, "y": 2, "partId": "P1"},
        extra=(({"type": "PIN", "id": "p2"},
                {"x": None, "y": 0, "partId": "P1"}),
               ({"type": "COMPONENT", "id": "c1"},
                {"x": "bad", "y": 0, "partId": "P1"}),
               ({"type": "COMPONENT", "id": "c2"},
                {"x": 3, "y": 4, "partId": "P2"})))
    assert pins == {"P1": [(1.0, 2.0)]}, pins
    assert [(i.x, i.y) for i in insts] == [(3.0, 4.0)], insts
    assert st == {pin_key: 1, comp_key: 1}, st

    # 坐标门先于 partId/head id/transform 读取：畸形坐标不消费这些字段。
    recs = [
        ({"type": "PIN", "id": "p1"},
         {"x": None, "y": 0, "partId": 123}),
        ({"type": "COMPONENT", "id": 123},
         {"x": None, "y": 0, "partId": 456, "rotation": "bad",
          "isMirror": "bad"}),
    ]
    st = {}
    insts, _, pins = check1_mod._load(_write_records(recs), st)
    assert insts == [] and pins == {}, (insts, pins)
    assert st == {pin_key: 1, comp_key: 1}, st

    # cli.check1：零畸形不出现动态键；非零才带对应计数键。
    baseline = cli.check1(str(FIXTURE))
    assert pin_key not in baseline and comp_key not in baseline, \
        baseline.keys()
    tmp = _write_records([
        ({"type": "PIN", "id": "p1"},
         {"x": "abc", "y": 0, "partId": "P1"}),
        ({"type": "PIN", "id": "p2"},
         {"x": 0, "y": True, "partId": "P1"}),
        ({"type": "COMPONENT", "id": "c1"},
         {"x": None, "y": 0, "partId": "P1"}),
    ])
    result = cli.check1(str(tmp))
    assert result.get(pin_key) == 2, result
    assert result.get(comp_key) == 1, result


def test_qx_placement_coordinate_inputs_counted_not_guessed():
    # Round QX：extract.placements COMPONENT 坐标只认有限数字
    # （int/float 非 bool）与可 float() 为有限数的数字字符串；
    # 缺失/None/bool/容器/非数字串/NaN/inf/溢出大整数整条跳过
    # 并逐记录计数一次；空 body 墓碑跳过不计数；坐标门先于
    # partId/rotation/mirror 读取，畸形记录不消费这些字段。
    key = "malformed_placement_coordinate_inputs"

    def probe(recs):
        st = {}
        got = placements(_write_records(recs), st)
        return [(p.part_id, p.x, p.y) for p in got], st

    # 合法输入：int/float/数字字符串保持接受（不计数）。
    for body, want in (
        ({"x": 1, "y": 2, "partId": "P1"}, [("P1", 1.0, 2.0)]),
        ({"x": 1.5, "y": -2.5, "partId": "P1"}, [("P1", 1.5, -2.5)]),
        ({"x": "5", "y": "1.5", "partId": "P1"}, [("P1", 5.0, 1.5)]),
        ({"x": 0, "y": 0}, [("", 0.0, 0.0)]),
    ):
        got, st = probe([({"type": "COMPONENT", "id": "c1"}, body)])
        assert got == want, (body, got)
        assert key not in st, (body, st)

    # 空 body 墓碑：跳过不计数。
    got, st = probe([({"type": "COMPONENT", "id": "c1"}, {})])
    assert got == [] and key not in st, (got, st)

    # 畸形坐标：整条跳过逐记录计数一次；双坐标同时畸形也只计一次；
    # partId/rotation/mirror 畸形值不被消费（不产生对应计数）。
    bads = [
        {"y": 1}, {"x": 1},
        {"x": None, "y": 1}, {"x": 1, "y": None},
        {"x": [], "y": 1}, {"x": {"a": 1}, "y": 1},
        {"x": "abc", "y": 1}, {"x": "", "y": 1},
        {"x": True, "y": 1}, {"x": False, "y": 1},
        {"x": "nan", "y": 1}, {"x": "inf", "y": 1},
        {"x": "-inf", "y": 1}, {"x": 10 ** 400, "y": 1},
        {"x": None, "y": "abc"},
    ]
    for bad in bads:
        body = {**bad, "partId": 123, "rotation": "abc",
                "isMirror": "false"}
        got, st = probe([({"type": "COMPONENT", "id": "c1"}, body)])
        assert got == [], (bad, got)
        assert st == {key: 1}, (bad, st)
        # stats 缺省不抛错，仍整条跳过。
        assert placements(_write_records(
            [({"type": "COMPONENT", "id": "c1"}, body)])) == [], bad

    # 多条混合逐条计数，合法记录保留。
    recs = [
        ({"type": "COMPONENT", "id": "c1"},
         {"x": 1, "y": 1, "partId": "P1"}),
        ({"type": "COMPONENT", "id": "c2"}, {"x": None, "y": 1}),
        ({"type": "COMPONENT", "id": "c3"}, {}),
        ({"type": "COMPONENT", "id": "c4"}, {"x": "nan", "y": 1}),
        ({"type": "COMPONENT", "id": "c5"},
         {"x": "3", "y": 4, "partId": "P2"}),
    ]
    got, st = probe(recs)
    assert got == [("P1", 1.0, 1.0), ("P2", 3.0, 4.0)], got
    assert st == {key: 2}, st

    # cli.scan：零畸形不出现动态键；非零才带计数键；
    # check1 走 _load 不读 placements，不出现 placement 坐标键。
    baseline = cli.scan(str(FIXTURE))
    assert key not in baseline, baseline.keys()
    tmp = _write_records(recs)
    sc = cli.scan(str(tmp))
    assert sc.get(key) == 2, sc.keys()
    assert [p["part_id"] for p in sc["placements"]] == ["P1", "P2"], sc
    c1 = cli.check1(str(tmp))
    assert key not in c1, c1.keys()


def test_rl_check1_float_sites_overflow_and_overlong_strings():
    # Round RL：check1 全部 float() 站点审计。rotation 超大 int
    # （±10**400）的 math.isfinite/float 均抛 OverflowError，此前
    # 未捕获中断整批；现与 check4 RF 同款按畸形计数回退 0.0。
    # 坐标数值/字符串两站点（QT/QW）已守卫：补 pin 此前未覆盖的
    # 负超大 int、"±1e999" 与超长数字串（float 静默溢出 inf）。
    for bad_angle in (10 ** 400, -(10 ** 400)):
        tmp = _write_records([
            ({"type": "COMPONENT", "id": "c1"},
             {"x": 0, "y": 0, "partId": "P1", "rotation": bad_angle}),
            ({"type": "ATTR", "id": "a1"},
             {"parentId": "c1", "key": "Designator", "value": "R1"}),
            ({"type": "PIN", "id": "p1"},
             {"x": 0, "y": 0, "partId": "P1"}),
            ({"type": "LINE", "id": "l1"},
             {"startX": 0, "startY": 0, "endX": 10, "endY": 0}),
        ])
        st = {}
        # 回退角 0：引脚落在导线上，零发现、不抛错、计数一次。
        assert check_connectivity(tmp, st) == [], (bad_angle, st)
        assert st == {"malformed_rotation_inputs": 1}, st
        assert cli.check1(str(tmp)).get(
            "malformed_rotation_inputs") == 1
    # 有界安全：超大有限角（1e308 / 10**308）照常接受、不计数。
    for ok_angle in (1e308, 10 ** 308, -90):
        st = {}
        assert check1_mod._transform_angle(ok_angle, st) == \
            float(ok_angle)
        assert st == {}, (ok_angle, st)
    # 坐标两站点：负超大 int 与溢出字符串一律 None（调用方跳过计数）。
    for bad_coord in (-(10 ** 400), "1e999", "-1e999",
                      "9" * 5000, "1" + "0" * 5000):
        assert check1_mod._line_endpoint_coordinate(bad_coord) \
            is None, repr(bad_coord)[:30]
    # LINE 端点超长串整条跳过计数；PIN/COMPONENT 同口径。
    st = {}
    _, segs, _ = check1_mod._load(_write_records([
        ({"type": "LINE", "id": "l1"},
         {"startX": "9" * 5000, "startY": 0, "endX": 10, "endY": 0}),
        ({"type": "PIN", "id": "p1"},
         {"x": "1e999", "y": 0, "partId": "P1"}),
        ({"type": "COMPONENT", "id": "c1"},
         {"x": -(10 ** 400), "y": 0, "partId": "P1"}),
    ]), st)
    assert segs == [], segs
    assert st == {"malformed_check1_line_endpoint_inputs": 1,
                  "malformed_check1_pin_coordinate_inputs": 1,
                  "malformed_check1_component_coordinate_inputs": 1}, st


def test_ro_extract_float_sites_overflow_and_overlong_strings():
    # Round RO（队列 H step 86，候选 (d) 第四片）：extract.py
    # float 站点审计。rotation 的 math.isfinite(value) 本身对
    # 超大 int（+-10**400）抛 OverflowError，此前 placements/
    # cli.scan 未捕获中断整批；现同 check1 RL/check4 RF 按畸形
    # 计数回退 0.0、器件保留。坐标站点（QX）已守卫，补 pin
    # 负超大 int、"+-1e999" 与超长数字串。
    from geotruth import extract as extract_mod

    for bad in (10 ** 400, -(10 ** 400), float("inf"), float("nan"),
                True, "90", "9" * 5000):
        st = {}
        assert extract_mod._transform_angle(bad, st) == 0.0, bad
        assert st == {"malformed_rotation_inputs": 1}, (bad, st)
    # stats 未预置键亦不抛 KeyError（与 partId/坐标 .get 口径一致）。
    st = {}
    assert extract_mod._transform_mirror("bad", st) is False
    assert st == {"malformed_mirror_inputs": 1}, st
    # 有界安全：界内角照常接受不计数；None 未设不计数。
    # 超大有限角（1e308）Round RR 起同阈值钳制计数回退，
    # 见 test_rr_extract_coordinate_and_rotation_bound_clamp。
    for ok in (1e9, -90):
        st = {}
        assert extract_mod._transform_angle(ok, st) == float(ok)
        assert st == {}, (ok, st)
    st = {}
    assert extract_mod._transform_angle(None, st) == 0.0 and st == {}
    # 坐标：负超大 int/溢出串/超长串一律 None（整条跳过计数）；
    # 数字字符串合法接受口径不变。
    for bad in (-(10 ** 400), "1e999", "-1e999", "9" * 5000,
                "-" + "9" * 5000, "inf", "nan", True):
        assert extract_mod._placement_coordinate(bad) is None, \
            repr(bad)[:30]
    assert extract_mod._placement_coordinate("1.5e2") == 150.0
    # 端到端：rotation 超大 int 计数回退、放置保留；坐标超长
    # 串整条跳过计数；cli.scan 动态键在位且可 JSON 序列化。
    tmp = _write_records([
        ({"type": "COMPONENT", "id": "c1"},
         {"x": 100, "y": 200, "partId": "U1", "rotation": 10 ** 400}),
        ({"type": "COMPONENT", "id": "c2"},
         {"x": "9" * 5000, "y": 0, "partId": "U2", "rotation": 90}),
        ({"type": "COMPONENT", "id": "c3"},
         {"x": 1, "y": 2, "partId": "U3", "rotation": -90}),
    ])
    st = {}
    got = placements(tmp, st)
    # Round TK：rotation 归一 [0,360)，-90 现为 270。
    assert [(p.part_id, p.rotation) for p in got] == \
        [("U1", 0.0), ("U3", 270.0)], got
    assert st == {"malformed_rotation_inputs": 1,
                  "malformed_placement_coordinate_inputs": 1}, st
    scanned = cli.scan(str(tmp))
    assert scanned["malformed_rotation_inputs"] == 1, scanned
    assert scanned["malformed_placement_coordinate_inputs"] == 1
    json.dumps(scanned)


def test_rp_coordinate_bound_entry_clamp():
    # Round RP（step 87，RO 选项 (a)）：超大有限坐标入口钳制。
    # 改前 1e308 被接受，_transform 相加溢出 inf 进 JSON、
    # 叉积 inf-inf=nan 使 point_on_segment 误判附着（合成证明）。
    f = check1_mod._line_endpoint_coordinate
    assert f(1e9) == 1e9 and f(-1e9) == -1e9  # 边界含界合法
    assert f("1e9") == 1e9
    for bad in (1e9 + 1, -(1e9 + 1), 1e308, -1e308, "1e308"):
        assert f(bad) is None, bad


def test_rr_extract_coordinate_and_rotation_bound_clamp():
    # Round RR（step 89）：extract 坐标/转角与 check1/2/3 同
    # 阈值 1e9 钳制；改前 1e308 原样进放置表。含界合法，
    # 超界坐标整条跳过计数、转角计数回退 0.0。
    from geotruth import extract as extract_mod

    f = extract_mod._placement_coordinate
    assert f(1e9) == 1e9 and f("-1e9") == -1e9
    for bad in (1e9 + 1, -1e308, "1e308"):
        assert f(bad) is None, bad
    stats = {}
    assert extract_mod._transform_angle(1e9, stats) == 1e9
    assert extract_mod._transform_angle(1e308, stats) == 0.0
    assert stats == {"malformed_rotation_inputs": 1}, stats


def test_tf_malformed_record_head_skipped_not_crash():
    # Round TF 横扫：head 非 dict / type 非字符串曾让全部
    # 入口崩溃（AttributeError / unhashable）；现畸形行跳过、
    # 非字符串 type 按无类型计，合法记录不受影响。
    from geotruth.parse import inventory
    lines = [
        '[1,2]||{}|', '"x"||{}|', '123||{}|', 'null||{}|',
        'true||{}|', '{"type":[1]}||{}|', '{"type":{"x":1}}||{}|',
        '{"type":123}||{}|',
        '{"type":"COMPONENT","id":"c1"}||{"partId":"P","x":1,"y":2}|',
    ]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.esch2"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        assert inventory(path) == {"": 3, "COMPONENT": 1}
        assert cli.check1(str(path))["findings"] == []
        assert cli.scan(str(path))["inventory"] == {
            "": 3, "COMPONENT": 1}
        assert [p.part_id for p in placements(path)] == ["P"]



def test_ti_container_malformed_sweep():
    # Round TI：源工程容器面横扫。深嵌套 JSON RecursionError、
    # 超长整数 ValueError 此前裸崩全部入口；UTF-8 BOM 首条
    # 记录静默丢失、UTF-16 整文件静默零记录；截断行/重复键/
    # NaN 常量静默无披露。现救援编码、畸形行跳过计数、
    # 重复键/非有限常量计数，合法记录不受影响。
    from geotruth.parse import inventory, iter_records
    good = ('{"type":"COMPONENT","id":"c1"}||'
            '{"partId":"P","x":1,"y":2}|\n')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)

        def write(name, data):
            path = root / name
            path.write_bytes(data if isinstance(data, bytes)
                             else data.encode("utf-8"))
            return path

        # 编码救援：BOM / UTF-16 带与不带 BOM 均读出记录。
        for name, data in (
                ("bom.esch2", b"\xef\xbb\xbf" + good.encode()),
                ("u16.esch2", good.encode("utf-16")),
                ("u16le.esch2", good.encode("utf-16-le")),
                ("u16be.esch2", good.encode("utf-16-be"))):
            assert inventory(write(name, data)) == {"COMPONENT": 1}, name

        # 崩溃面：深嵌套 / 超长整数行跳过计数，合法行保留。
        deep = '{"type":"X"}||' + '{"a":' * 20000 + "1" + "}" * 20000
        huge = ('{"type":"COMPONENT"}||{"partId":"P","x":1'
                 + "0" * 5000 + ',"y":2}|')
        stats = {}
        path = write("crash.esch2", deep + "|\n" + huge + "\n" + good)
        assert [r.type for r in iter_records(path, stats)] == ["COMPONENT"]
        assert stats == {"malformed_record_lines": 2}, stats
        assert cli.check1(str(path))["malformed_record_lines"] == 2
        assert cli.scan(str(path))["malformed_record_lines"] == 2

        # 截断尾行 / 无分隔垃圾行计数披露，不静默少报。
        stats = {}
        path = write("trunc.esch2",
                     good + '{"type":"COMPONENT"}||{"partId":"Q"\n'
                     + "garbage-line\n\n")
        assert len(list(iter_records(path, stats))) == 1
        assert stats == {"malformed_record_lines": 2}, stats

        # 重复键保留后值并计数；NaN/Infinity 保留值并计数。
        stats = {}
        path = write(
            "dup.esch2",
            '{"type":"COMPONENT","type":"PIN"}||'
            '{"x":NaN,"y":Infinity,"x":3}|\n')
        records = list(iter_records(path, stats))
        assert records[0].type == "PIN" and records[0].body["x"] == 3
        assert stats == {"malformed_record_duplicate_keys": 2,
                         "malformed_record_nonfinite_constants": 2}, stats

        # 干净输入零计数、cli 无动态键（零案例逐字节不变）。
        stats = {}
        path = write("clean.esch2", good)
        assert len(list(iter_records(path, stats))) == 1 and stats == {}
        assert "malformed_record_lines" not in cli.check1(str(path))


def test_tj_schematic_geometry_sweep():
    # Round TJ：退化线段桥、双属性实例、重复引脚、长线容差、
    # 共线重叠/T 形/交叉口径、镜像旋转组合、TI 容器残留。
    flag = ({"type": "COMPONENT", "id": "f1"},
            {"partId": "flag", "x": 10, "y": 10})
    flag_attr = ({"type": "ATTR", "id": "a1"},
                 {"parentId": "f1", "key": "Global Net Name",
                  "value": "GND"})
    comp = ({"type": "COMPONENT", "id": "c1"},
            {"partId": "p1", "x": 0, "y": 10})
    comp_attr = ({"type": "ATTR", "id": "a2"},
                 {"parentId": "c1", "key": "Designator", "value": "R1"})
    pin = ({"type": "PIN", "id": "pin1"}, {"partId": "p1", "x": 10, "y": 0})
    degenerate = ({"type": "LINE", "id": "l1"},
                  {"lineGroup": "w1", "startX": 10, "startY": 10,
                   "endX": 10, "endY": 10})
    # 零长段落在引脚/标号重合点不再压掉未附着判定，计数披露。
    st = {}
    findings = check_connectivity(
        _write_records([flag, flag_attr, comp, comp_attr, pin,
                        degenerate]), st)
    assert _kinds(findings) == ["NET_FLAG_UNATTACHED",
                                "PIN_UNCONNECTED"], findings
    assert st == {"malformed_check1_degenerate_line_inputs": 1}, st
    # 重复引脚模板同坐标只报一次。
    pin2 = ({"type": "PIN", "id": "pin2"}, {"partId": "p1", "x": 10, "y": 0})
    findings = check_connectivity(
        _write_records([flag, flag_attr, comp, comp_attr, pin, pin2]))
    assert _kinds(findings) == ["NET_FLAG_UNATTACHED",
                                "PIN_UNCONNECTED"], findings
    # 同时带 Designator 与 Global Net Name：引脚照检。
    both = [({"type": "COMPONENT", "id": "c1"},
             {"partId": "p1", "x": 0, "y": 0}),
            ({"type": "ATTR", "id": "a1"},
             {"parentId": "c1", "key": "Designator", "value": "U1"}),
            ({"type": "ATTR", "id": "a2"},
             {"parentId": "c1", "key": "Global Net Name",
              "value": "GND"}),
            ({"type": "PIN", "id": "pin1"},
             {"partId": "p1", "x": 10, "y": 0}),
            ({"type": "LINE", "id": "l1"},
             {"lineGroup": "w1", "startX": 0, "startY": 0,
              "endX": 0, "endY": 50})]
    assert _kinds(check_connectivity(_write_records(both))) == \
        ["PIN_UNCONNECTED", "WIRE_ENDPOINT_NEAR_MISS"]
    # 长段共线点垂距容差随段长缩放；离线点仍不附着。
    import random
    random.seed(1)
    for _ in range(200):
        a, b = random.uniform(-1e9, 1e9), random.uniform(-1e9, 1e9)
        t = random.random()
        assert check1_mod.point_on_segment(
            (a * t, b * t), (0.0, 0.0), (a, b))
    assert not check1_mod.point_on_segment(
        (50.0, 0.001), (0.0, 0.0), (100.0, 0.0))
    # 共线重叠/T 形接触、共线间隙不接触；交叉按接触（已知
    # 限制：无 junction 记录可区分，见模块 docstring）。
    touch = check1_mod.segments_touch
    assert touch((0, 0), (100, 0), (50, 0), (150, 0))
    assert touch((0, 0), (100, 0), (50, 0), (50, 50))
    assert not touch((0, 0), (100, 0), (101, 0), (150, 0))
    assert touch((0, 0), (100, 0), (50, -50), (50, 50))
    assert not touch((0, 0), (100, 0), (50, 1), (50, 50))
    # 镜像旋转组合（先镜像后旋转约定 pin 住）。
    x, y = check1_mod._transform(10, 0, 90, True, 0, 0)
    assert abs(x) < 1e-9 and y == -10.0, (x, y)
    x, y = check1_mod._transform(10, 5, 180, True, 0, 0)
    assert x == 10.0 and abs(y + 5.0) < 1e-9, (x, y)
    x, y = check1_mod._transform(10, 0, 270, False, 100, 100)
    assert abs(x - 100) < 1e-9 and y == 90.0, (x, y)

    # TI 残留一：重复键+截断同行只计 malformed lines，不双计；
    # 成功行重复键照常计数。
    from geotruth.parse import iter_records
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "dup-trunc.esch2"
        path.write_text(
            '{"type":"PIN","type":"PIN"}||{"x":1\n'
            '{"type":"PIN","type":"PIN"}||{"x":NaN}|\n',
            encoding="utf-8")
        st = {}
        records = list(iter_records(path, st))
        assert len(records) == 1, records
        assert st == {"malformed_record_lines": 1,
                      "malformed_record_duplicate_keys": 1,
                      "malformed_record_nonfinite_constants": 1}, st
        # TI 残留二：UTF-16 无 BOM 首部中文为主，二次尝试救援；
        # 纯垃圾含 NUL 仍零记录且畸形计数披露不静默。
        chinese = "中文中文中文中文中文中文中文中文"
        text = (f'{{"type":"ATTR","id":"a1"}}||'
                f'{{"parentId":"c1","key":"Name","value":"{chinese}"}}|\n'
                '{"type":"PIN","id":"p1"}||{"x":1,"y":2}|\n')
        for encoding in ("utf-16-le", "utf-16-be"):
            path = Path(tmp) / f"cn-{encoding}.esch2"
            path.write_bytes(text.encode(encoding))
            st = {}
            records = list(iter_records(path, st))
            assert [r.type for r in records] == ["ATTR", "PIN"], \
                (encoding, records)
            assert st == {}, (encoding, st)
        path = Path(tmp) / "garbage.esch2"
        path.write_bytes(b"\x00\x01\x02\x03garbage\x00\xff" * 4)
        st = {}
        assert list(iter_records(path, st)) == []
        assert st.get("malformed_record_lines", 0) >= 1, st


def test_tk_placement_duplicate_and_rotation_normalize():
    # Round TK：extract 放置面横扫。完全重复放置行此前静默
    # 双记无披露；rotation 450/-90 原样进表与 90/270 同姿态
    # 不同值。同 partId 不同坐标是多实例常态，不计数。
    recs = [
        ({"type": "COMPONENT", "id": "c1"},
         {"x": 0, "y": 0, "partId": "R1", "rotation": 450,
          "isMirror": True}),
        ({"type": "COMPONENT", "id": "c2"},
         {"x": 10, "y": 10, "partId": "R1", "rotation": -90}),
        ({"type": "COMPONENT", "id": "c3"},
         {"x": 0, "y": 0, "partId": "R1", "rotation": 90,
          "isMirror": True}),
        ({"type": "COMPONENT", "id": "c4"},
         {"x": 0, "y": 0, "partId": "R1", "rotation": 90}),
    ]
    st = {}
    got = placements(_write_records(recs), st)
    assert [p.rotation for p in got] == [90.0, 270.0, 90.0, 90.0], got
    assert [p.mirror for p in got] == [True, False, True, False], got
    # c3 与 c1 归一后全等计 1；c4 镜像不同不计；行保留不删。
    assert len(got) == 4 and st == {"duplicate_placement_inputs": 1}, st
    from geotruth import cli
    out = cli.scan(str(_write_records(recs)))
    assert out["duplicate_placement_inputs"] == 1, out.keys()
    clean = cli.scan(str(_write_records(recs[:2])))
    assert "duplicate_placement_inputs" not in clean, clean.keys()


def test_tk_utf16_rescue_buffer_cap():
    # Round TK（TJ 交叉残留）：UTF-16 救援整表缓冲设大小
    # 上限，超限按原编码流式不缓冲；上限内救援不变。
    from geotruth import parse as parse_mod
    from geotruth.parse import iter_records
    line = ('{"type":"COMPONENT","id":"c1"}||'
            '{"x":1,"y":2,"partId":"R1"}|')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "u16.esch2"
        # 中文首部 UTF-16LE 无 BOM：嗅探失效、靠二次救援。
        text = "中文注释行占满首部区域\n" * 600 + line + "\n"
        path.write_bytes(text.encode("utf-16-le"))
        assert len(list(iter_records(path))) == 1
        old = parse_mod._RESCUE_MAX_BYTES
        try:
            parse_mod._RESCUE_MAX_BYTES = 10
            st = {}
            assert list(iter_records(path, st)) == []
            assert st.get("malformed_record_lines", 0) >= 1, st
        finally:
            parse_mod._RESCUE_MAX_BYTES = old



def test_tl_net_label_sweep():
    # Round TL：异名同岛、大小写/空白归一同名异岛、纯空白名、
    # 重复标号去重、$ 自动网名不参与冲突。
    def flag(fid, x, y, name):
        return [({"type": "COMPONENT", "id": fid},
                 {"partId": "flag", "x": x, "y": y}),
                ({"type": "ATTR", "id": fid + "a"},
                 {"parentId": fid, "key": "Global Net Name",
                  "value": name})]

    def wire(wid, x1, y1, x2, y2):
        return ({"type": "LINE", "id": wid},
                {"lineGroup": wid, "startX": x1, "startY": y1,
                 "endX": x2, "endY": y2})

    # VCC 与 GND 同落一根导线：异名同岛（此前零 finding）。
    findings = check_connectivity(_write_records(
        flag("f1", 0, 0, "VCC") + flag("f2", 100, 0, "GND")
        + [wire("w1", 0, 0, 100, 0)]))
    assert _kinds(findings) == ["DIFFERENT_NETS_SAME_ISLAND"], findings
    assert findings[0].detail["nets"] == ["GND", "VCC"], findings
    # $ 自动网名与具名网同岛不报冲突；同名同岛零 finding。
    for name in ("$1N1", "GND", "gnd"):
        findings = check_connectivity(_write_records(
            flag("f1", 0, 0, name) + flag("f2", 100, 0, "GND")
            + [wire("w1", 0, 0, 100, 0)]))
        assert findings == [], (name, findings)
    # 大小写/尾随空格变体分落两岛：同名异岛（此前漏报）。
    for variant in ("gnd", "GND "):
        findings = check_connectivity(_write_records(
            flag("f1", 0, 0, "GND") + flag("f2", 0, 100, variant)
            + [wire("w1", 0, 0, 100, 0), wire("w2", 0, 100, 100, 100)]))
        assert _kinds(findings) == ["SAME_NET_DISCONNECTED_ISLANDS"], \
            (variant, findings)
        assert findings[0].net == "GND", findings
    # 纯空白名：计 malformed 披露、不成标号，导线悬空照报。
    st = {}
    findings = check_connectivity(_write_records(
        flag("f1", 0, 0, " ") + [wire("w1", 0, 0, 100, 0)]), st)
    assert _kinds(findings) == ["FLOATING_WIRE"], findings
    assert st == {"malformed_check1_global_net_name_inputs": 1}, st
    # 重复标号同名同点未附着只报一次。
    findings = check_connectivity(_write_records(
        flag("f1", 0, 0, "VCC") + flag("f2", 0, 0, "vcc")))
    assert _kinds(findings) == ["NET_FLAG_UNATTACHED"], findings



def test_tl_rotation_normalize_edge():
    # Round TL（TK 交叉残留）：-1e-16 % 360 == 360.0，此前
    # rotation=360.0 逸出 [0, 360)；现置 0。
    records = [({"type": "COMPONENT", "id": "c1"},
                {"partId": "p", "x": 0, "y": 0, "rotation": -1e-16}),
               ({"type": "COMPONENT", "id": "c2"},
                {"partId": "p", "x": 10, "y": 0, "rotation": 450})]
    placed = placements(_write_records(records))
    assert [item.rotation for item in placed] == [0.0, 90.0], placed


def test_tn_hierarchy_port_and_package_variant_sweep():
    # Round TN：标号连接点取引脚模板（偏移引脚不再假报/
    # 假绿）；有位号无模板、重复 head id、标签 ATTR 异值
    # 覆盖计数披露；退化线计数接 cli；extract 去重键纳入
    # 位号/封装、yAxisDirection 非 up 披露。
    def flag_records(wire_x):
        return [
            ({"type": "PIN", "id": "p1"},
             {"partId": "FLAG", "x": 10, "y": 0}),
            ({"type": "COMPONENT", "id": "c1"},
             {"partId": "FLAG", "x": 100, "y": 100, "rotation": 0}),
            ({"type": "ATTR", "id": "a1"},
             {"parentId": "c1", "key": "Global Net Name",
              "value": "VCC"}),
            ({"type": "LINE", "id": "l1"},
             {"lineGroup": "w1", "startX": wire_x, "startY": 90,
              "endX": wire_x, "endY": 110}),
        ]
    assert check_connectivity(_write_records(flag_records(110))) == []
    kinds = _kinds(check_connectivity(_write_records(flag_records(100))))
    assert kinds == ["NET_FLAG_UNATTACHED", "FLOATING_WIRE"], kinds

    st = {}
    records = [
        ({"type": "COMPONENT", "id": "c1"},
         {"partId": "NOPINS", "x": 0, "y": 0}),
        ({"type": "ATTR", "id": "a1"},
         {"parentId": "c1", "key": "Designator", "value": "U1"}),
        ({"type": "ATTR", "id": "a2"},
         {"parentId": "c1", "key": "Designator", "value": "U2"}),
        ({"type": "COMPONENT", "id": "c1"},
         {"partId": "NOPINS", "x": 50, "y": 50}),
    ]
    assert check_connectivity(_write_records(records), st) == []
    assert st == {"check1_instances_without_pin_template": 2,
                  "duplicate_check1_component_head_id_inputs": 1,
                  "duplicate_check1_attr_inputs": 1}, st

    degenerate = [
        ({"type": "PIN", "id": "p1"}, {"partId": "R", "x": 0, "y": 0}),
        ({"type": "COMPONENT", "id": "c1"},
         {"partId": "R", "x": 100, "y": 100}),
        ({"type": "ATTR", "id": "a1"},
         {"parentId": "c1", "key": "Designator", "value": "R1"}),
        ({"type": "LINE", "id": "l1"},
         {"lineGroup": "w1", "startX": 100, "startY": 100,
          "endX": 100, "endY": 100}),
    ]
    result = cli.check1(str(_write_records(degenerate)))
    assert result["malformed_check1_degenerate_line_inputs"] == 1, result

    variant = [
        ({"type": "COMPONENT", "id": "c1"},
         {"partId": "R", "x": 100, "y": 100, "rotation": 0}),
        ({"type": "COMPONENT", "id": "c2"},
         {"partId": "R", "x": 100, "y": 100, "rotation": 0}),
        ({"type": "ATTR", "id": "a1"},
         {"parentId": "c1", "key": "Designator", "value": "R1"}),
        ({"type": "ATTR", "id": "a2"},
         {"parentId": "c2", "key": "Designator", "value": "R2"}),
        ({"type": "ATTR", "id": "a3"},
         {"parentId": "c1", "key": "Footprint", "value": "0603"}),
        ({"type": "ATTR", "id": "a4"},
         {"parentId": "c2", "key": "Footprint", "value": "0805"}),
        ({"type": "COMPONENT", "id": "c3"},
         {"partId": "R", "x": 200, "y": 200, "rotation": 0,
          "yAxisDirection": "down"}),
    ]
    st = {}
    assert len(placements(_write_records(variant), st)) == 3
    # Round TO（TN 交叉残留）：标签异值组合计数披露。
    assert st == {"unhandled_y_axis_direction_inputs": 1,
                  "placement_label_conflicts": 1}, st


def test_tp_cross_page_global_net_propagation():
    # Round TP：全局网跨页按名连接（异页分量不报同名
    # 异岛），几何只在同页内判（跨页同坐标不误连、
    # 异页异名同坐标不误报异名同岛）。
    def flag(fid, x, y, name):
        return [({"type": "COMPONENT", "id": fid},
                 {"partId": "flag", "x": x, "y": y}),
                ({"type": "ATTR", "id": fid + "a"},
                 {"parentId": fid, "key": "Global Net Name",
                  "value": name})]

    def wire(wid, x1, y1, x2, y2):
        return ({"type": "LINE", "id": wid},
                {"lineGroup": wid, "startX": x1, "startY": y1,
                 "endX": x2, "endY": y2})

    def doc(uuid):
        return ({"type": "DOCHEAD", "id": "d" + uuid},
                {"uuid": uuid})

    recs = ([doc("p1")] + flag("f1", 0, 0, "GND")
            + [wire("w1", 0, 0, 100, 0)]
            + [doc("p2")] + flag("f2", 0, 500, "GND")
            + [wire("w2", 0, 500, 100, 500)])
    assert check_connectivity(_write_records(recs)) == []
    # 同页同名异岛口径不变。
    recs = ([doc("p1")] + flag("f1", 0, 0, "GND")
            + flag("f2", 0, 500, "GND")
            + [wire("w1", 0, 0, 100, 0),
               wire("w2", 0, 500, 100, 500)])
    assert _kinds(check_connectivity(_write_records(recs))) == [
        "SAME_NET_DISCONNECTED_ISLANDS"]
    # 跨页同坐标导线不构成附着。
    recs = ([doc("p1")] + flag("f1", 0, 0, "VCC")
            + [doc("p2")] + flag("f2", 0, 500, "GND")
            + [wire("w2", -50, 0, 50, 0),
               wire("w3", 0, 500, 100, 500)])
    assert _kinds(check_connectivity(_write_records(recs))) == [
        "NET_FLAG_UNATTACHED", "FLOATING_WIRE"]
    # 异页异名同坐标不报异名同岛。
    recs = ([doc("p1")] + flag("f1", 0, 0, "VCC")
            + [wire("w1", 0, 0, 100, 0)]
            + [doc("p2")] + flag("f2", 50, 0, "GND")
            + [wire("w2", 0, 0, 100, 0)])
    assert check_connectivity(_write_records(recs)) == []


def test_tr_hierarchy_sheet_port_group_attachment():
    # Round TR：带位号层次符号引脚在导线、原点不在
    # 此前假报 NET_FLAG_UNATTACHED+NEAR_MISS；多引脚
    # 纯端口一脚附着另一脚未附着同样假报。现成组判
    # 附着；全未附着仍报一条；纯标号只穿原点口径
    # 不变（TN）。
    def rec(kind, rid, body):
        return ({"type": kind, "id": rid}, body)

    def comp(cid, part, x, attrs):
        out = [rec("COMPONENT", cid,
                   {"partId": part, "x": x, "y": 0})]
        for i, (key, value) in enumerate(attrs):
            out.append(rec("ATTR", f"{cid}a{i}",
                           {"parentId": cid, "key": key,
                            "value": value}))
        return out

    def wire(wid, x1, x2):
        return rec("LINE", wid, {"lineGroup": wid,
                                 "startX": x1, "startY": 0,
                                 "endX": x2, "endY": 0})

    base = [rec("DOCHEAD", "p1", {"uuid": "p1"}),
            rec("PIN", "pin1", {"partId": "SHEET", "x": 10, "y": 0}),
            rec("PIN", "pin2", {"partId": "R", "x": 0, "y": 0})]
    lines = (base
             + comp("s1", "SHEET", 0,
                    [("Designator", "S1"),
                     ("Global Net Name", "SIG")])
             + comp("c1", "R", 200, [("Designator", "R1")])
             + [wire("w1", 10, 200)])
    assert check_connectivity(_write_records(lines)) == []
    # 全未附着仍报一条。
    lines = (base
             + comp("s1", "SHEET", 0,
                    [("Designator", "S1"),
                     ("Global Net Name", "SIG")])
             + comp("c1", "R", 200, [("Designator", "R1")])
             + [wire("w1", 300, 400)])
    kinds = _kinds(check_connectivity(_write_records(lines)))
    assert kinds.count("NET_FLAG_UNATTACHED") == 1, kinds
    # 多引脚纯端口一脚附着不假报。
    lines = [rec("DOCHEAD", "p1", {"uuid": "p1"}),
             rec("PIN", "pin1", {"partId": "PORT", "x": 0, "y": 0}),
             rec("PIN", "pin2",
                 {"partId": "PORT", "x": 0, "y": 100}),
             rec("PIN", "pin3", {"partId": "R", "x": 0, "y": 0})]
    lines += comp("f1", "PORT", 0, [("Global Net Name", "SIG")])
    lines += comp("c1", "R", 200, [("Designator", "R1")])
    lines += [wire("w1", 0, 200)]
    assert check_connectivity(_write_records(lines)) == []


def test_uv_cli_check1_kicad_sch_routing():
    # Round UV：cli check1 原理图侧 KiCad
    # .kicad_sch 路由。此前整页落入记录解析、
    # 静默零 finding（只带 malformed 计数）。
    # 现直解 lib_symbols 引脚/实例/wire/label
    # 进同一判定：标号仅与引脚重合无导线穿过
    # 报 NET_FLAG_UNATTACHED+PIN_UNCONNECTED，
    # 电源符号 Value 为网名，no_connect 抑制
    # 未连引脚，bus/sheet 计数披露不静默，
    # 旋转/镜像/多 unit 引脚变换 pin。
    sch = (
        '(kicad_sch (version 20230121) (generator eeschema) '
        '(lib_symbols '
        '(symbol "Device:R" (symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) (length 2.54) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) (length 2.54) '
        '(name "~") (number "2")))) '
        '(symbol "power:GND" (symbol "GND_1_1" '
        '(pin power_in line (at 0 0 270) (length 0) '
        '(name "GND") (number "1"))))) '
        # R1: pin1 (100,96.19) 导线接 GND 标号；
        # pin2 (100,103.81) 只有 VCC 标号重合。
        '(symbol (lib_id "Device:R") (at 100 100 0) (unit 1) '
        '(property "Reference" "R1") '
        '(property "Value" "10k")) '
        '(wire (pts (xy 100 96.19) (xy 100 90))) '
        '(label "GND" (at 100 90 0)) '
        '(label "VCC" (at 100 103.81 0)) '
        # R2 旋转 90: pin1 左 (46.19,50) pin2 右
        # (53.81,50)，导线贯穿两脚零 finding。
        '(symbol (lib_id "Device:R") (at 50 50 90) (unit 1) '
        '(property "Reference" "R2")) '
        '(wire (pts (xy 40 50) (xy 60 50))) '
        # R3 mirror x: pin1 下 (150,103.81)
        # pin2 上 (150,96.19)，no_connect 压 pin2，
        # pin1 导线接电源符号 GND（同名异岛不报：
        # 与 R1 的 GND 标号同名但异分量——同页
        # 同名异岛应报，见下断言）。
        '(symbol (lib_id "Device:R") (at 150 100 0) '
        '(mirror x) (unit 1) '
        '(property "Reference" "R3")) '
        '(wire (pts (xy 150 103.81) (xy 150 110))) '
        '(symbol (lib_id "power:GND") (at 150 110 0) '
        '(property "Reference" "#PWR01") '
        '(property "Value" "GND")) '
        '(no_connect (at 150 96.19)) '
        '(bus (pts (xy 0 0) (xy 10 0) (xy 10 10))) '
        '(sheet (at 200 200) (size 20 20)))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_sch"
        path.write_text(sch, encoding="utf-8")
        result = cli.check1(str(path))
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds.count("NET_FLAG_UNATTACHED") == 1, result
    assert kinds.count("PIN_UNCONNECTED") == 1, result
    # GND 标号与电源符号 GND 同页异分量：同名异岛。
    assert kinds.count("SAME_NET_DISCONNECTED_ISLANDS") == 1, result
    assert "malformed_record_lines" not in result
    assert result["kicad_sch_bus_segments"] == 2
    assert result["kicad_sch_sheet_instances"] == 1
    pin = [f for f in result["findings"]
           if f["kind"] == "PIN_UNCONNECTED"][0]
    assert pin["detail"]["designator"] == "R1"
    assert pin["detail"]["part_id"] == "Device:R"
    # 畸形根节点不静默：ValueError（cli rc=1）。
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.kicad_sch"
        path.write_text("(kicad_pcb (version 1))",
                        encoding="utf-8")
        try:
            cli.check1(str(path))
        except ValueError:
            pass
        else:
            raise AssertionError("bad root must raise")



def test_uw_kicad_sch_uv_residuals():
    # Round UW 追加（UV 交叉验证窄残留）：
    # wire 畸形 xy 计数并断开折线（不跨连幻影
    # 段）、convert yes 映射 style 2、重复
    # property 首胜计数、电源空 Value 计数、
    # no_connect 0.01mm 容差、label inst_id
    # 取 uuid、mirror 多 token 双翻计数。
    sch = (
        '(kicad_sch (version 20230121) (lib_symbols '
        '(symbol "Device:R" (symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "A") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "B") (number "2"))) '
        '(symbol "R_1_2" '
        '(pin passive line (at 3.81 0 180) '
        '(name "A") (number "1")) '
        '(pin passive line (at -3.81 0 0) '
        '(name "B") (number "2")))) '
        '(symbol "power:GND" (symbol "GND_1_1" '
        '(pin power_in line (at 0 0 270) '
        '(name "GND") (number "1"))))) '
        # R1 convert yes: style2 引脚左右分布，
        # 导线贯穿零 finding；重复 Reference
        # 首胜 R1、计数一。
        '(symbol (lib_id "Device:R") (at 100 100 0) '
        '(unit 1) (convert yes) '
        '(property "Reference" "R1") '
        '(property "Reference" "R9") '
        '(property "Value" "10k")) '
        '(wire (pts (xy 90 100) (xy 110 100))) '
        # R2 mirror x y 双翻：pin1 下 pin2 上，
        # no_connect 偏移 0.005 容差内抑制两脚。
        '(symbol (lib_id "Device:R") (at 200 100 0) '
        '(mirror x y) (unit 1) '
        '(property "Reference" "R2")) '
        '(no_connect (at 200.005 103.81)) '
        '(no_connect (at 199.995 96.19)) '
        # 畸形 xy 断开：标号端无段附着，uuid 入
        # detail；电源空 Value 计数。
        '(wire (pts (xy 300 90) (xy bogus 95) '
        '(xy 300 100))) '
        '(label "GND" (at 300 100 0) (uuid "lbl-1")) '
        '(symbol (lib_id "power:GND") (at 400 100 0) '
        '(property "Reference" "#PWR01") '
        '(property "Value" "")))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_sch"
        path.write_text(sch, encoding="utf-8")
        result = cli.check1(str(path))
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds == ["NET_FLAG_UNATTACHED"], result
    assert result["findings"][0]["detail"][
        "component_id"] == "lbl-1"
    assert result["kicad_sch_malformed_wire_points"] == 1
    assert result["kicad_sch_duplicate_properties"] == 1
    assert result["kicad_sch_power_without_net_name"] == 1
    assert result["kicad_sch_malformed_mirror_inputs"] == 1




def test_ux_cli_scan_kicad_sch_routing():
    # Round UX：cli scan 原理图侧 KiCad
    # .kicad_sch 路由。此前落入 .esch2 记录
    # 解析、inventory 空 placements 空只带
    # malformed_record_lines（合成实测 12），
    # check1/check2 已直解唯 scan 未收尾。
    # 现直解计数/放置，bus/sheet 披露同
    # check1 口径，at 畸形保留行坐标 None
    # 计数，畸形根节点 ValueError（rc=1）。
    sch = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 2.54 270))))) '
        '(symbol (lib_id "Device:R") (at 50 50 90) '
        '(mirror x) (unit 2) '
        '(property "Reference" "R1") '
        '(property "Value" "10k") '
        '(property "Footprint" "R_0603")) '
        '(symbol (lib_id "power:GND") (at 50 60 0) '
        '(property "Reference" "#PWR01") '
        '(property "Value" "GND")) '
        '(symbol (lib_id "Device:R") (at bogus 0 0) '
        '(property "Reference" "R2")) '
        '(wire (pts (xy 50 47.46) (xy 50 40))) '
        '(label "NET1" (at 50 40 0)) '
        '(global_label "VCC" (at 60 40 0)) '
        '(bus (pts (xy 10 10) (xy 20 10))) '
        '(sheet (at 80 80) (size 20 10)) '
        '(no_connect (at 60 60)) '
        '(junction (at 50 40)))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_sch"
        path.write_text(sch, encoding="utf-8")
        result = cli.scan(str(path))
    assert result["units"] == "mm"
    assert result["inventory"] == {
        "lib_symbols": 1, "symbols": 3, "labels": 2,
        "wires": 1, "buses": 1, "sheets": 1,
        "no_connects": 1, "junctions": 1}, result
    first, _power, bad = result["placements"]
    assert first["part_id"] == "R1"
    assert first["footprint"] == "R_0603"
    assert first["value"] == "10k"
    assert (first["x"], first["y"]) == (50.0, 50.0)
    assert first["rotation"] == 90.0
    assert first["mirror"] == "x"
    assert first["unit"] == 2
    assert bad["reference"] == "R2"
    assert bad["x"] is None and bad["y"] == 0.0
    assert result["kicad_sch_bus_segments"] == 1
    assert result["kicad_sch_sheet_instances"] == 1
    assert result[
        "kicad_sch_malformed_symbol_positions"] == 1
    assert "malformed_record_lines" not in result
    # 干净页零披露键不虚构。
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "clean.kicad_sch"
        path.write_text(
            '(kicad_sch (version 20230121) '
            '(symbol (lib_id "Device:R") (at 10 10 0) '
            '(property "Reference" "R1")))',
            encoding="utf-8")
        clean = cli.scan(str(path))
    assert clean["inventory"]["symbols"] == 1
    # VM：无 lib_symbols 注册的 lib_id 回退计数
    # 披露（此前静默），其余披露键不虚构。
    assert clean["kicad_sch_unregistered_lib_ids"] == 1
    assert not [k for k in clean if k.startswith(
        "kicad_sch_")
        and k != "kicad_sch_unregistered_lib_ids"], clean
    # 畸形根节点不静默零元素。
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.kicad_sch"
        path.write_text("(kicad_pcb (version 1))",
                        encoding="utf-8")
        try:
            cli.scan(str(path))
        except ValueError:
            pass
        else:
            raise AssertionError("bad root must raise")
        assert cli.main(["scan", str(path)]) == 1
    # UW 交叉残留：wire xy 多余 token 逐个计
    # 数、退化点 check1/check2 同键同账，bus
    # 退化段计 bus_segments 两路一致。
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "wire.kicad_sch"
        path.write_text(
            '(kicad_sch (version 20230121) '
            '(wire (pts (xy 0 0 extra1 extra2) '
            '(xy 10 0) (xy 10 0) (xy 20 0))) '
            '(bus (pts (xy 0 10) (xy 0 10))))',
            encoding="utf-8")
        one = cli.check1(str(path))
        two = cli.check2(
            str(path),
            str(Path(__file__).parent / "fixtures"
                / "demo" / "PCB2.epcb2"))
    assert one["kicad_sch_malformed_wire_points"] == 2
    assert one["malformed_check1_degenerate_line_inputs"] == 1
    assert one["kicad_sch_bus_segments"] == 1
    assert two["coverage"][
        "kicad_sch_malformed_wire_points"] == 2
    assert two["coverage"][
        "malformed_check1_degenerate_line_inputs"] == 1
    assert two["coverage"]["kicad_sch_bus_segments"] == 1


def test_uy_kicad_sch_sheet_pin_bus_label_propagation():
    # Round UY：hierarchical sheet pin 与 bus
    # label 网名传播。此前 sheet 整段只计数、
    # pin 网名不传播（check2 引脚 net 为 None）
    # 且未连不报；总线标号 DATA[0..7] 落 wire
    # 整串冒充单网、落 bus 误报
    # NET_FLAG_UNATTACHED。现 sheet pin 按标号
    # 点入 check1/check2，总线标号/pin 计数不
    # 猜单网，成员标号 DATA[0] 仍单网，畸形
    # pin/bus_entry 计数披露。
    sch = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) '
        '(symbol (lib_id "Device:R") (at 100 100 0) '
        '(unit 1) (property "Reference" "R1") '
        '(property "Value" "10k")) '
        '(wire (pts (xy 100 96.19) (xy 100 90) '
        '(xy 80 90))) '
        '(wire (pts (xy 100 103.81) (xy 100 110) '
        '(xy 80 110))) '
        '(sheet (at 50 80) (size 30 40) '
        '(property "Sheetname" "sub") '
        '(pin "SIG_A" input (at 80 90 180) '
        '(uuid "u1")) '
        '(pin "SIG_B" output (at 80 110 180) '
        '(uuid "u2")) '
        '(pin "DATA[0..7]" input (at 80 100 180)) '
        '(pin "" input (at 80 95 180)) '
        '(pin "ORPHAN" input (at 80 130 180))) '
        '(label "DATA[0..7]" (at 100 90 0)) '
        '(label "DATA[0]" (at 100 110 0)) '
        '(bus (pts (xy 0 0) (xy 10 0))) '
        '(label "{SDA SCL}" (at 5 0 0)) '
        '(bus_entry (at 5 0) (size 2.54 2.54)))')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_sch"
        path.write_text(sch, encoding="utf-8")
        result = cli.check1(str(path))
        from geotruth.check2 import \
            _load_kicad_sch_components
        stats = {}
        comps = _load_kicad_sch_components(
            str(path), stats)
    # 仅 ORPHAN sheet pin 未落 wire；总线标号
    # 不误报、SIG_A/SIG_B/DATA[0] 同岛异名应
    # 报 DIFFERENT_NETS_SAME_ISLAND 两岛。
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds.count("NET_FLAG_UNATTACHED") == 1, result
    unattached = [f for f in result["findings"]
                  if f["kind"] == "NET_FLAG_UNATTACHED"][0]
    assert unattached["net"] == "ORPHAN"
    assert result["kicad_sch_bus_labels"] == 3
    assert result["kicad_sch_bus_entries"] == 1
    assert result["kicad_sch_malformed_sheet_pins"] == 1
    assert result["kicad_sch_sheet_instances"] == 1
    # check2：pin1 网名来自 sheet pin（总线标
    # 号不覆盖），pin2 异名冲突不猜为 None。
    nets = {pin.number: pin.net
            for pin in comps[0].pins}
    assert nets["1"] == "SIG_A", nets
    assert nets["2"] is None, nets
    assert stats["kicad_sch_bus_labels"] == 3
    assert stats["kicad_sch_malformed_sheet_pins"] == 1
    # UX 交叉残留：scan 角度/unit 畸形计数披
    # 露（此前静默回退 0/1），check1 unit 畸形
    # 同键同账。
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bad.kicad_sch"
        path.write_text(
            '(kicad_sch (version 20230121) '
            '(symbol (lib_id "Device:R") '
            '(at 10 10 bogus) (unit bogus) '
            '(property "Reference" "R9")))',
            encoding="utf-8")
        scan = cli.scan(str(path))
        one = cli.check1(str(path))
    assert scan["placements"][0]["rotation"] == 0.0
    assert scan["placements"][0]["unit"] == 1
    assert scan["kicad_sch_malformed_symbol_angles"] == 1
    assert scan["kicad_sch_malformed_unit_inputs"] == 1
    assert one["kicad_sch_malformed_unit_inputs"] == 1


def test_uz_kicad_sch_bus_member_entry_propagation():
    # Round UZ：bus member label 与 bus_entry 网
    # 名传播。合成证明：两桩同成员 DATA[0] 经
    # bus_entry+同一 bus 此前误报同名异岛；异
    # 成员同 bus 不得误连；一侧无标号不猜；成
    # 员标号落 bus 段误报未连；overbar 成员
    # ~{DATA[0]} 误计总线；畸形 bus_entry 只计
    # 总数不分畸形。现同名经 bus 虚拟连接、落
    # bus 标号计 bus_labels、overbar 按成员、
    # 畸形 entry 逐个计数，check1/check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stubs = (
        '(wire (pts (xy 100 96.19) (xy 100 90) '
        '(xy 60 90))) '
        '(wire (pts (xy 60 130) (xy 100 130) '
        '(xy 100 136.19))) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    # 同成员（含括号空白归一 DATA[ 0 ]）经 bus
    # 相连：无同名异岛，两脚同网。
    result, stats, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stubs + bus
        + '(label "DATA[0]" (at 80 90 0)) '
          '(label "DATA[ 0 ]" (at 80 130 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" \
        not in kinds, result
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    # 异成员同 bus 不连、不误判异名同岛。
    result, _stats, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stubs + bus
        + '(label "DATA[0]" (at 80 90 0)) '
          '(label "DATA[1]" (at 80 130 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "DIFFERENT_NETS_SAME_ISLAND" not in kinds
    assert nets["R2"]["1"] == "DATA[1]"
    # 一侧无标号：成员身份不明不猜，对侧脚无网。
    _result, _stats, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stubs + bus
        + '(label "DATA[0]" (at 80 90 0))')
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] is None
    # 成员落 bus 段计 bus_labels 不误报未连；
    # overbar 成员单网、overbar 范围仍总线；
    # 畸形 bus_entry 逐个计数。
    result, stats, nets = run(
        sym("R1", 100, 100)
        + '(wire (pts (xy 100 96.19) (xy 100 90))) '
          '(bus (pts (xy 0 0) (xy 50 0))) '
          '(label "DATA[0]" (at 25 0 0)) '
          '(label "~{DATA[0]}" (at 100 90 0)) '
          '(label "~{DATA[0..7]}" (at 100 90 0)) '
          '(bus_entry) '
          '(bus_entry (at 0 0) (size 0 0)) '
          '(bus_entry (at 0 5) (size 1 1))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "NET_FLAG_UNATTACHED" not in kinds, result
    assert result["kicad_sch_bus_labels"] == 2
    assert result["kicad_sch_bus_entries"] == 3
    assert result["kicad_sch_malformed_bus_entries"] == 3
    assert nets["R1"]["1"] == "~{DATA[0]}"
    assert stats["kicad_sch_bus_labels"] == 2
    assert stats["kicad_sch_malformed_bus_entries"] == 3
    # UY 交叉残留：总线判定严格正则公共函数。
    from geotruth.check1 import _kicad_label_kind
    assert _kicad_label_kind("DATA[0]") == (
        "member", "DATA[0]")
    assert _kicad_label_kind("DATA[7..0]")[0] == "bus"
    assert _kicad_label_kind("{SDA SCL}")[0] == "bus"
    assert _kicad_label_kind("~{RESET}") == (
        "net", "~{RESET}")
    for bad in ("[0]", "DATA[]", "DATA[0]x",
                "DATA[0..]", "DATA[0,1]", "DATA[0][1]"):
        assert _kicad_label_kind(bad)[0] == "bus", bad


def test_va_kicad_sch_junction_bus_entry_direct():
    # Round VA：junction 与 bus_entry wire 侧直
    # 连引脚/全局成员标号传播。合成证明：交叉
    # 无 junction 此前判同岛（异名误报短路、
    # 同名假连通）；全局成员标号恰落 entry
    # wire 点无桩此前误报未连且虚拟连接不建；
    # 引脚直连 entry 点此前误报 PIN_
    # UNCONNECTED；畸形 junction 全静默。现交
    # 叉须 junction、直连标号名归 entry 配对、
    # 直连引脚附着（无标号不猜网名）、畸形
    # junction 逐个计数，check1/check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    cross = ('(wire (pts (xy 0 50) (xy 100 50))) '
             '(wire (pts (xy 50 0) (xy 50 100))) ')
    # 异名交叉无 junction 不连；有 junction 连。
    result, _s, _n = run(
        cross + '(label "AAA" (at 10 50 0)) '
                '(label "BBB" (at 50 10 0))')
    assert result["findings"] == [], result
    result, stats, _n = run(
        cross + '(label "AAA" (at 10 50 0)) '
                '(label "BBB" (at 50 10 0)) '
                '(junction (at 50 50))')
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds == ["DIFFERENT_NETS_SAME_ISLAND"]
    assert result["kicad_sch_junctions"] == 1
    assert stats["kicad_sch_junctions"] == 1
    # 同名交叉无 junction 异岛；有 junction 连通。
    result, _s, _n = run(
        cross + '(label "AAA" (at 10 50 0)) '
                '(label "AAA" (at 50 10 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert kinds == ["SAME_NET_DISCONNECTED_ISLANDS"]
    result, _s, _n = run(
        cross + '(label "AAA" (at 10 50 0)) '
                '(label "AAA" (at 50 10 0)) '
                '(junction (at 50 50))')
    assert result["findings"] == [], result
    # 畸形 junction 逐个计数（无 at/坐标畸形/
    # 不落 wire·bus）。
    result, stats, _n = run(
        cross + '(junction) (junction (at abc 50)) '
                '(junction (at 200 200))')
    assert result["kicad_sch_junctions"] == 3
    assert result["kicad_sch_malformed_junctions"] == 3
    assert stats["kicad_sch_malformed_junctions"] == 3
    # 全局成员标号直连 entry（无桩）与对侧桩同
    # 名经 bus 相连，不误报未连/异岛。
    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    result, _s, nets = run(
        sym("R2", 100, 140)
        + '(wire (pts (xy 60 130) (xy 100 130) '
          '(xy 100 136.19) (xy 100 143.81))) '
        + bus
        + '(global_label "DATA[0]" (at 60 90 0)) '
          '(label "DATA[0]" (at 80 130 0))')
    assert result["findings"] == [], result
    assert nets["R2"]["1"] == "DATA[0]"
    # 引脚直连 entry 点 + 标号同点：引脚附着且
    # 网名经虚拟段传播；无标号直连引脚附着但
    # 不猜网名。
    bus_c = ('(bus_entry (at 100 96.19) '
             '(size -2.54 2.54)) '
             '(bus (pts (xy 97.46 98.73) '
             '(xy 57.46 98.73) (xy 57.46 132.54))) '
             '(bus_entry (at 60 130) '
             '(size -2.54 2.54)) ')
    stub_c = ('(wire (pts (xy 60 130) (xy 100 130) '
              '(xy 100 136.19) (xy 100 143.81))) ')
    result, _s, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + '(wire (pts (xy 100 103.81) (xy 100 110))) '
          '(label "GND" (at 100 110 0)) '
        + stub_c + bus_c
        + '(label "DATA[0]" (at 80 130 0)) '
          '(label "DATA[0]" (at 100 96.19 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "PIN_UNCONNECTED" not in kinds, result
    assert "NET_FLAG_UNATTACHED" not in kinds, result
    assert nets["R1"]["1"] == "DATA[0]"
    result, _s, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + '(wire (pts (xy 100 103.81) (xy 100 110))) '
          '(label "GND" (at 100 110 0)) '
        + stub_c + bus_c
        + '(label "DATA[0]" (at 80 130 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "PIN_UNCONNECTED" not in kinds, result
    assert nets["R1"]["1"] is None
    # UZ 交叉残留：overbar net 空白归一。
    from geotruth.check1 import _kicad_label_kind
    assert _kicad_label_kind("~{ RESET }") == (
        "net", "~{RESET}")
    assert _kicad_label_kind("~{DATA[ 0 ]}") == (
        "member", "~{DATA[0]}")



def test_vb_kicad_sch_junction_on_bus_bus_side_direct():
    # Round VB：junction 落 bus 段与 bus_entry
    # bus 侧直连标号传播。合成证明：两 bus 内
    # 部交叉无 junction 此前/现均不连（同名异
    # 岛）、junction 落交叉点连通；成员/全局标
    # 号恰落 entry bus 点此前只计 bus_labels
    # 不传播（引脚网名 None），现归该 entry 配
    # 对；落 bus 中段/bus 类标号仍不传播；wire
    # 交叉 bus 带 junction 不误连。check1/
    # check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    # 两 bus 交叉：无 junction 同名异岛，junction
    # 落 bus 交叉点连通且不计畸形。
    cross_bus = (
        sym("R1", 100, 100) + sym("R2", 100, 160)
        + '(wire (pts (xy 100 96.19) (xy 100 90) '
          '(xy 60 90))) '
          '(wire (pts (xy 60 150) (xy 100 150) '
          '(xy 100 156.19))) '
          '(bus_entry (at 60 90) (size -2.54 2.54)) '
          '(bus (pts (xy 57.46 92.54) '
          '(xy 57.46 132.54))) '
          '(bus_entry (at 60 150) '
          '(size -2.54 -2.54)) '
          '(bus (pts (xy 57.46 147.46) (xy 20 147.46) '
          '(xy 20 112) (xy 90 112))) '
          '(label "DATA[0]" (at 80 90 0)) '
          '(label "DATA[0]" (at 80 150 0))')
    result, _s, _n = run(cross_bus)
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" in kinds
    result, stats, nets = run(
        cross_bus + '(junction (at 57.46 112))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" \
        not in kinds, result
    assert result["kicad_sch_junctions"] == 1
    assert "kicad_sch_malformed_junctions" \
        not in result
    assert stats["kicad_sch_junctions"] == 1
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    # bus 侧直连：成员/全局标号恰落 entry bus
    # 点归该 entry，对侧桩同名经 bus 传播。
    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stubs = ('(wire (pts (xy 100 96.19) (xy 100 90) '
             '(xy 60 90))) '
             '(wire (pts (xy 60 130) (xy 100 130) '
             '(xy 100 136.19))) ')
    for direct in ('(label "DATA[0]" '
                   '(at 57.46 92.54 0)) ',
                   '(global_label "DATA[0]" '
                   '(at 57.46 92.54 0)) '):
        result, stats, nets = run(
            sym("R1", 100, 100) + sym("R2", 100, 140)
            + stubs + bus + direct
            + '(label "DATA[0]" (at 80 130 0))')
        kinds = [f["kind"]
                 for f in result["findings"]]
        assert "SAME_NET_DISCONNECTED_ISLANDS" \
            not in kinds, result
        assert nets["R1"]["1"] == "DATA[0]"
        assert nets["R2"]["1"] == "DATA[0]"
        assert result["kicad_sch_bus_labels"] == 1
        assert stats["kicad_sch_bus_labels"] == 1
    # 落 bus 中段/bus 类标号落 bus 点：不传播。
    for direct in ('(label "DATA[0]" '
                   '(at 57.46 112 0)) ',
                   '(label "DATA[0..7]" '
                   '(at 57.46 92.54 0)) '):
        _result, _s, nets = run(
            sym("R1", 100, 100) + sym("R2", 100, 140)
            + stubs + bus + direct
            + '(label "DATA[0]" (at 80 130 0))')
        assert nets["R1"]["1"] is None
        assert nets["R2"]["1"] == "DATA[0]"
    # wire 交叉 bus 带 junction 不误连异名。
    result, _s, _n = run(
        sym("R1", 100, 100) + stubs + bus
        + '(wire (pts (xy 20 112) (xy 90 112))) '
          '(junction (at 57.46 112)) '
          '(label "AAA" (at 30 112 0)) '
          '(label "DATA[0]" (at 80 90 0)) '
          '(label "DATA[0]" (at 80 130 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "DIFFERENT_NETS_SAME_ISLAND" not in kinds
    assert "kicad_sch_malformed_junctions" \
        not in result
    # VA 交叉残留：同 entry 两直连标号坐标跨
    # round(2) 舍入界（59.996/60.006）此前分裂
    # 两合成根误报同名异岛；现以匹配 entry 点
    # 坐标+scope 为键同根。
    result, _s, _n = run(
        bus
        + '(label "DATA[0]" (at 59.996 90 0)) '
          '(label "DATA[0]" (at 60.006 90 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" \
        not in kinds, result
    assert "NET_FLAG_UNATTACHED" not in kinds, result
    # VA 交叉残留：at_attached_point 带 scope
    # 过滤——异页同坐标 entry 不串页附着（单
    # 元口径 pin，KiCad 单页 scope 恒 0）。
    inst_other = check1_mod._Instance(
        inst_id="x", part_id="label", x=60.0, y=90.0,
        rotation=0.0, mirror=False, designator=None,
        net_name="DATA[0]", scope=1)
    findings = check1_mod._check_model(
        [inst_other], [], {},
        attached_points=frozenset({(0, (60.0, 90.0))}))
    assert [f.kind for f in findings] == [
        "NET_FLAG_UNATTACHED"]
    inst_same = check1_mod._Instance(
        inst_id="x", part_id="label", x=60.0, y=90.0,
        rotation=0.0, mirror=False, designator=None,
        net_name="DATA[0]", scope=0)
    assert check1_mod._check_model(
        [inst_same], [], {},
        attached_points=frozenset(
            {(0, (60.0, 90.0))})) == []
    # VA 交叉残留口径明示：junction 两键非互
    # 斥——kicad_sch_junctions 为总数（含畸
    # 形），malformed 为其子集；非交叉 junction
    # （偏离交叉点落单段）合法不计畸形、亦不
    # 使交叉连通。
    cross = ('(wire (pts (xy 0 50) (xy 100 50))) '
             '(wire (pts (xy 50 0) (xy 50 100))) '
             '(label "AAA" (at 10 50 0)) '
             '(label "BBB" (at 50 10 0)) ')
    result, stats, _n = run(
        cross + '(junction (at 52 50)) '
                '(junction (at 200 200))')
    assert result["findings"] == [], result
    assert result["kicad_sch_junctions"] == 2
    assert result["kicad_sch_malformed_junctions"] == 1
    assert stats["kicad_sch_junctions"] == 2
    assert stats["kicad_sch_malformed_junctions"] == 1

def test_vc_kicad_sch_bus_entry_both_side_conflict_sheet_pin():
    # Round VC：bus_entry 双侧直连标号冲突与
    # sheet pin bus 侧直连传播。合成证明：wire
    # 桩 DATA[0]+bus 侧直连 DATA[1]+对侧
    # DATA[0] 此前名集并集配对、bus 侧异名静
    # 默吞零信号；双 bus 侧直连异名同；sheet
    # pin bus 侧异名同。现逐冲突 entry 计
    # kicad_sch_bus_entry_label_conflicts 且
    # 整 entry 不配对（不猜成员、不桥接两成
    # 员）；双侧同名/sheet pin bus 侧同名照
    # 常传播。check1/check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stubs = ('(wire (pts (xy 100 96.19) (xy 100 90) '
             '(xy 60 90))) '
             '(wire (pts (xy 60 130) (xy 100 130) '
             '(xy 100 136.19))) ')
    base = sym("R1", 100, 100) + sym("R2", 100, 140) \
        + stubs + bus
    # 双侧同名直连 + sheet pin bus 侧同名：照
    # 常传播、无冲突计数。
    sheet = ('(sheet (at 20 80) (size 20 20) '
             '(pin "DATA[0]" input '
             '(at 57.46 92.54 0))) ')
    for direct in ('(label "DATA[0]" (at 60 90 0)) '
                   '(label "DATA[0]" '
                   '(at 57.46 92.54 0)) ', sheet):
        result, stats, nets = run(
            base + direct
            + '(label "DATA[0]" (at 80 130 0))')
        kinds = [f["kind"]
                 for f in result["findings"]]
        assert "SAME_NET_DISCONNECTED_ISLANDS" \
            not in kinds, result
        assert nets["R1"]["1"] == "DATA[0]"
        assert nets["R2"]["1"] == "DATA[0]"
        assert "kicad_sch_bus_entry_label_conflicts" \
            not in result
        assert "kicad_sch_bus_entry_label_conflicts" \
            not in stats
    # 冲突三形态：桩名 vs bus 侧异名、双 bus
    # 侧异名、sheet pin bus 侧异名——逐 entry
    # 计数、不配对（同名异岛或网名不传播）。
    sheet1 = ('(sheet (at 20 80) (size 20 20) '
              '(pin "DATA[1]" input '
              '(at 57.46 92.54 0))) ')
    conflicts = (
        '(label "DATA[0]" (at 80 90 0)) '
        '(label "DATA[1]" (at 57.46 92.54 0)) ',
        '(label "DATA[0]" (at 57.46 92.54 0)) '
        '(label "DATA[1]" (at 57.46 92.54 0)) ',
        sheet1 + '(label "DATA[0]" (at 80 90 0)) ')
    for direct in conflicts:
        result, stats, _n = run(
            base + direct
            + '(label "DATA[0]" (at 80 130 0))')
        assert result[
            "kicad_sch_bus_entry_label_conflicts"] == 1
        assert stats[
            "kicad_sch_bus_entry_label_conflicts"] == 1
    result, _s, _n = run(
        base + conflicts[0]
        + '(label "DATA[0]" (at 80 130 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" in kinds
    # 桥接形态：冲突 entry 不再同时匹配两成员
    # （此前虚拟段桥接 DATA[0]/DATA[1] 两岛）。
    bus3 = bus + ('(bus_entry (at 60 110) '
                  '(size -2.54 2.54)) '
                  '(wire (pts (xy 60 110) '
                  '(xy 100 110))) '
                  '(label "DATA[1]" (at 80 110 0)) ')
    result, _s, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stubs + bus3 + conflicts[0]
        + '(label "DATA[0]" (at 80 130 0))')
    kinds = [f["kind"] for f in result["findings"]]
    assert "DIFFERENT_NETS_SAME_ISLAND" not in kinds
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert nets["R1"]["1"] == "DATA[0]"
    # VB 交叉残留：attached_points 类型注解带
    # scope 语义（元素为 (scope, 点) 二元组，
    # 附着只认同 scope，VB 单元 pin 锁定行为）。
    import typing
    hints = typing.get_type_hints(
        check1_mod._check_model)
    assert hints["attached_points"] == frozenset[
        tuple[int, check1_mod.Point]]

def test_vd_kicad_sch_sheet_pin_wire_direct_same_component_entries():
    # Round VD：sheet pin wire 侧直连冲突与同
    # wire 分量多 bus_entry 成员仲裁。合成证
    # 明：sheet pin wire 侧异名冲突已同账计
    # 1 不配对、同名照常传播（pin 锁定）；同
    # 分量带 DATA[0]/DATA[1] 两标号挂两
    # entry 此前逐 entry 重复计冲突（两分量
    # 四 entry 计 4），现按分量去重计 2、不
    # 配对口径不变；直连标号/sheet pin 恰落
    # entry wire 点且 bus 段穿过该点、无 wire
    # 桩时此前 divert 成 bus 侧候选永不匹配
    # 丢名，现按 wire 侧直连传播。check1/
    # check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stubs = ('(wire (pts (xy 100 96.19) (xy 100 90) '
             '(xy 60 90))) '
             '(wire (pts (xy 60 130) (xy 100 130) '
             '(xy 100 136.19))) ')
    base = sym("R1", 100, 100) + sym("R2", 100, 140) \
        + stubs + bus
    # sheet pin wire 侧异名冲突计 1 不配对；
    # 同名照常传播无冲突。
    sheet1 = ('(sheet (at 20 80) (size 20 20) '
              '(pin "DATA[1]" input (at 60 90 0))) ')
    result, stats, _n = run(
        base + sheet1
        + '(label "DATA[0]" (at 80 90 0)) '
        + '(label "DATA[0]" (at 80 130 0))')
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" in kinds
    sheet0 = sheet1.replace("DATA[1]", "DATA[0]")
    result, _s, nets = run(
        base + sheet0
        + '(label "DATA[0]" (at 80 130 0))')
    assert "kicad_sch_bus_entry_label_conflicts" \
        not in result
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    # 同分量多 entry 冲突去重：上下两分量各
    # 带两异名标号、各挂两 entry，计 2 非 4；
    # 下分量异名、上分量单名形态计 1 非 2。
    two_bus = (
        '(bus (pts (xy 87.46 92.54) '
        '(xy 87.46 132.54))) '
        '(bus_entry (at 90 90) (size -2.54 2.54)) '
        '(bus_entry (at 90 130) (size -2.54 2.54)) ')
    result, stats, _n = run(
        base + two_bus
        + '(label "DATA[0]" (at 70 90 0)) '
        + '(label "DATA[1]" (at 85 90 0)) '
        + '(label "DATA[0]" (at 65 130 0)) '
        + '(label "DATA[1]" (at 95 130 0))')
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 2
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 2
    result, _s, _n = run(
        base + two_bus
        + '(label "DATA[0]" (at 70 90 0)) '
        + '(label "DATA[0]" (at 65 130 0)) '
        + '(label "DATA[1]" (at 95 130 0))')
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    # bus 穿 wire 点直连不丢名：R1 pin1 恰在
    # entry wire 点 (60,90)，无 wire 桩，bus
    # 横段穿过该点；标号/sheet pin 直连名经
    # 虚拟段传播到 R1/R2，不计 bus_labels。
    direct_base = (
        sym("R1", 60, 93.81) + sym("R2", 100, 140)
        + '(wire (pts (xy 60 130) (xy 100 130) '
        '(xy 100 136.19))) ' + bus
        + '(bus (pts (xy 40 90) (xy 80 90))) '
        + '(label "DATA[0]" (at 80 130 0))')
    for direct in (
            '(label "DATA[0]" (at 60 90 0)) ', sheet0):
        result, stats, nets = run(direct_base + direct)
        assert "kicad_sch_bus_labels" not in result
        assert "kicad_sch_bus_labels" not in stats
        assert nets["R1"]["1"] == "DATA[0]"
        assert nets["R2"]["1"] == "DATA[0]"
    # VC 交叉残留：单侧多异名同计冲突（wire
    # 侧两异名、无 bus 侧直连，成员不明不配
    # 对）；孤立 entry（bus 点不落 bus 分量）
    # 名集冲突不计披露（单元口径，loader 已
    # 先计畸形 entry）。
    result, stats, _n = run(
        base + '(label "DATA[0]" (at 70 90 0)) '
        + '(label "DATA[1]" (at 85 90 0)) '
        + '(label "DATA[0]" (at 80 130 0))')
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    unit_stats = {}
    virtual = check1_mod._kicad_bus_virtual_segments(
        [((60.0, 90.0), (100.0, 90.0))],
        [((57.46, 92.54), (57.46, 132.54))],
        [((60.0, 90.0), (10.0, 10.0))],
        [((70.0, 90.0), "DATA[0]"),
         ((85.0, 90.0), "DATA[1]")],
        stats=unit_stats)
    assert virtual == []
    assert unit_stats == {}

def test_ve_kicad_sch_sheet_pin_both_side_same_bus_entries():
    # Round VE：sheet pin 双侧直连与同 bus
    # 分量多 entry 成员仲裁。合成证明：sheet
    # pin 双侧同名照常传播、双侧异名冲突计
    # 1 不配对（pin 锁定）；同 bus 三 entry
    # 成员 DATA[0]/DATA[1]/DATA[0] 此前外
    # 侧虚拟段直线穿过中间 entry 桩把异成
    # 员并岛（check1 误报异名同岛、check2
    # 三桩网名全 None），现虚拟段只按端点
    # 并岛、段身不作几何；中间冲突 entry
    # 排除后外侧照常配对；重复同一 entry
    # 直连冲突去重计 1、异点直连冲突逐个
    # 计。check1/check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    def sheetpin(name, x, y):
        return ('(sheet (at 20 80) (size 20 20) '
                f'(pin "{name}" input '
                f'(at {x} {y} 0))) ')

    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stubs = ('(wire (pts (xy 100 96.19) (xy 100 90) '
             '(xy 60 90))) '
             '(wire (pts (xy 60 130) (xy 100 130) '
             '(xy 100 136.19))) ')
    base = sym("R1", 100, 100) + sym("R2", 100, 140) \
        + stubs + bus
    opp = '(label "DATA[0]" (at 80 130 0))'
    # sheet pin 双侧同名传播无冲突；双侧异
    # 名冲突计 1 不配对（同名异岛）。
    result, stats, nets = run(
        base + sheetpin("DATA[0]", 60, 90)
        + sheetpin("DATA[0]", 57.46, 92.54) + opp)
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    assert "kicad_sch_bus_entry_label_conflicts" \
        not in result
    result, stats, _n = run(
        base + sheetpin("DATA[0]", 60, 90)
        + sheetpin("DATA[1]", 57.46, 92.54) + opp)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    kinds = [f["kind"] for f in result["findings"]]
    assert "SAME_NET_DISCONNECTED_ISLANDS" in kinds
    # 同 bus 三 entry 0/1/0：外侧配对、中间
    # 异成员不被虚拟段穿线并岛。
    bus3 = bus + ('(bus_entry (at 60 110) '
                  '(size -2.54 2.54)) '
                  '(wire (pts (xy 60 110) '
                  '(xy 100 110) (xy 100 116.19))) '
                  + sym("R3", 100, 120))
    base3 = sym("R1", 100, 100) + sym("R2", 100, 140) \
        + stubs + bus3
    result, _s, nets = run(
        base3 + '(label "DATA[0]" (at 80 90 0)) '
        + '(label "DATA[1]" (at 80 110 0)) ' + opp)
    kinds = [f["kind"] for f in result["findings"]]
    assert "DIFFERENT_NETS_SAME_ISLAND" not in kinds
    assert "SAME_NET_DISCONNECTED_ISLANDS" not in kinds
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    assert nets["R3"]["1"] == "DATA[1]"
    # 中间冲突 entry（桩 DATA[1]+bus 侧直连
    # DATA[0]）排除计 1，外侧照常配对、中
    # 间桩网名不被吞。
    result, stats, nets = run(
        base3 + '(label "DATA[0]" (at 80 90 0)) '
        + '(label "DATA[1]" (at 80 110 0)) '
        + '(label "DATA[0]" (at 57.46 112.54 0)) '
        + opp)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    kinds = [f["kind"] for f in result["findings"]]
    assert "DIFFERENT_NETS_SAME_ISLAND" not in kinds
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    assert nets["R3"]["1"] == "DATA[1]"
    # 重复同一 entry 直连冲突去重计 1；异点
    # 两直连冲突逐 entry 计 2。
    direct = ('(label "DATA[0]" (at 60 90 0)) '
              '(label "DATA[1]" '
              '(at 57.46 92.54 0)) ')
    result, stats, _n = run(
        base + '(bus_entry (at 60 90) '
        '(size -2.54 2.54)) ' + direct + opp)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    result, stats, _n = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + '(wire (pts (xy 60 130) (xy 100 130) '
        '(xy 100 136.19))) ' + bus
        + '(bus_entry (at 60 110) '
        '(size -2.54 2.54)) ' + direct
        + '(label "DATA[0]" (at 60 110 0)) '
        + '(label "DATA[1]" (at 57.46 112.54 0)) '
        + opp)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 2
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 2
    # VD 交叉残留：两 entry 端点重合负例——
    # entry B 的 bus 点恰为 entry A 的 wire
    # 点 (60,90)，共享点标号 DATA[0] 对 A
    # 是 wire 侧直连、对 B 是 bus 侧直连；
    # B 桩 DATA[1] 与之冲突计 1 不配对、不
    # 经重合端点桥接异成员，A 照常配对。
    # 预扫共享辅助 _kicad_bus_prescan 同账
    # （check1/check2 冲突计数一致即证）。
    result, stats, nets = run(
        base + '(bus (pts (xy 40 90) (xy 80 90))) '
        + '(bus_entry (at 62.54 87.46) '
        '(size -2.54 2.54)) '
        + '(wire (pts (xy 62.54 87.46) '
        '(xy 62.54 70) (xy 100 70) '
        '(xy 100 76.19))) '
        + sym("R3", 100, 80)
        + '(label "DATA[1]" (at 80 70 0)) '
        + '(label "DATA[0]" (at 60 90 0)) ' + opp)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    kinds = [f["kind"] for f in result["findings"]]
    assert "DIFFERENT_NETS_SAME_ISLAND" not in kinds
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    assert nets["R3"]["1"] == "DATA[1]"

def test_vf_kicad_sch_virtual_endpoint_direct_power_label():
    # Round VF：bus_entry 虚拟段端点并岛与直
    # 连引脚/标号/电源端点附着组合仲裁。合
    # 成证明：双侧标号时直连引脚恰落 entry
    # 端点得网、落虚拟段身中点不附着、标号/
    # sheet pin 落段身不毒化传播、近端点容
    # 差内附着外不附着，pin 锁定。真洞：电
    # 源符号网名点此前 check1 不入 label_
    # points、check2 无条件入 net_points——
    # 电源落桩/entry 端点时 check1 虚拟连接
    # 不建误报同名异岛而 check2 正确传播，
    # 电源落 bus 端点时两边都不配对。现电
    # 源点同标号路由（共享 _kicad_net_point_
    # route），check1/check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def power(val, x, y):
        return ('(symbol (lib_id "power:GND") '
                f'(at {x} {y} 0) (unit 1) '
                '(property "Reference" "#PWR01") '
                f'(property "Value" "{val}")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stub1 = ('(wire (pts (xy 100 96.19) (xy 100 90) '
             '(xy 60 90))) ')
    stub2 = ('(wire (pts (xy 60 130) (xy 100 130) '
             '(xy 100 136.19))) ')
    lab1 = '(label "DATA[0]" (at 80 90 0)) '
    lab2 = '(label "DATA[0]" (at 80 130 0)) '
    base = sym("R1", 100, 100) + sym("R2", 100, 140) \
        + stub1 + stub2 + bus + lab1 + lab2
    # 直连引脚恰落 entry 端点得网；落虚拟段
    # 身中点不附着；标号落段身不毒化。
    _r, _s, nets = run(base + sym("R3", 60, 93.81))
    assert nets["R3"]["1"] == "DATA[0]"
    result, _s, nets = run(base + sym("R3", 60, 113.81))
    assert nets["R3"]["1"] is None
    assert nets["R1"]["1"] == "DATA[0]"
    result, _s, nets = run(
        base + '(label "DATA[1]" (at 60 110 0))')
    assert nets["R1"]["1"] == "DATA[0]"
    assert "NET_FLAG_UNATTACHED" in [
        f["kind"] for f in result["findings"]]
    # 电源落桩：check1 不再误报同名异岛，
    # check2 同网传播。
    result, _s, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub1 + stub2 + bus
        + power("DATA[0]", 80, 90) + lab2)
    assert "SAME_NET_DISCONNECTED_ISLANDS" not in [
        f["kind"] for f in result["findings"]]
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    # 电源恰落 entry wire 端点 + 直连引脚同
    # 点：虚拟连接建、引脚得网。
    result, _s, nets = run(
        sym("R1", 60, 93.81) + sym("R2", 100, 140)
        + stub2 + bus + lab2 + power("DATA[0]", 60, 90))
    assert "SAME_NET_DISCONNECTED_ISLANDS" not in [
        f["kind"] for f in result["findings"]]
    assert nets["R1"]["1"] == "DATA[0]"
    # 电源恰落 entry bus 端点：同 bus 侧标
    # 号配对传播，计 bus_labels，不报未附着。
    result, stats, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub1 + stub2 + bus
        + power("DATA[0]", 57.46, 92.54) + lab2)
    assert nets["R1"]["1"] == "DATA[0]"
    assert stats["kicad_sch_bus_labels"] == 1
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    # 电源异名落桩 + 同桩标号：冲突计 1 不
    # 配对，check1/check2 同账。
    result, stats, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub1 + stub2 + bus
        + power("DATA[1]", 80, 90) + lab1 + lab2)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert nets["R1"]["1"] is None
    assert nets["R2"]["1"] == "DATA[0]"
    # VE 交叉残留：虚拟-真实并岛容差与
    # 0.01mm 附着口径统一——entry wire 点垂
    # 偏桩段 0.005mm 此前附着成立、并岛不
    # 成立（EPS 精确落段）岛口径漂移，现端
    # 点距段 <=0.01 并岛；垂偏 1mm 包围盒预
    # 筛后仍不并岛（同名异岛照报）。
    stub_off = ('(wire (pts (xy 100 96.19) '
                '(xy 100 90.005) (xy 60 90.005))) '
                '(label "DATA[0]" (at 80 90.005 0)) ')
    result, _s, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub_off + stub2 + bus + lab2)
    assert "SAME_NET_DISCONNECTED_ISLANDS" not in [
        f["kind"] for f in result["findings"]]
    assert nets["R1"]["1"] == "DATA[0]"
    assert nets["R2"]["1"] == "DATA[0]"
    stub_far = ('(wire (pts (xy 100 96.19) '
                '(xy 100 91) (xy 60 91))) '
                '(label "DATA[0]" (at 80 91 0)) ')
    result, _s, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub_far + stub2 + bus + lab2)
    assert "SAME_NET_DISCONNECTED_ISLANDS" in [
        f["kind"] for f in result["findings"]]
    # VE 交叉残留：冲突去重键容差归一——重
    # 复 entry 端点偏 0.005mm 的同名集直连
    # 冲突只计 1（此前精确键重复计数）。
    result, stats, _n = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub2 + bus
        + '(bus_entry (at 60.005 90) '
        '(size -2.545 2.54)) '
        + '(label "DATA[0]" (at 60 90 0)) '
        + '(label "DATA[0]" (at 60.005 90 0)) '
        + '(label "DATA[1]" (at 57.46 92.54 0)) '
        + lab2)
    assert result[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    assert stats[
        "kicad_sch_bus_entry_label_conflicts"] == 1
    # VE 交叉残留：虚拟对无序去重——entry
    # 声明序 A/B/B/A 时同一对两序出现只留
    # 一条虚拟段。
    from geotruth.check1 import \
        _kicad_bus_virtual_segments
    entry_a = ((60.0, 90.0), (57.46, 92.54))
    entry_b = ((60.0, 130.0), (57.46, 132.54))
    virtual = _kicad_bus_virtual_segments(
        [((60.0, 90.0), (100.0, 90.0)),
         ((60.0, 130.0), (100.0, 130.0))],
        [((57.46, 92.54), (57.46, 132.54))],
        [entry_a, entry_b, entry_b, entry_a],
        [((80.0, 90.0), "DATA[0]"),
         ((80.0, 130.0), "DATA[0]")],
        [], [], {})
    assert virtual == [((60.0, 90.0), (60.0, 130.0))]


def test_vg_kicad_sch_power_multi_pin_bus_entry():
    # Round VG：电源符号多引脚点与 bus_entry
    # 双侧直连组合仲裁。合成证明：双脚同落
    # 桩、单脚附着+悬空脚、旋转/镜像 pin 锁
    # 定。真洞两处：一脚落 entry bus 点配对
    # 成功、另一脚悬空时实例只含悬空点误报
    # NET_FLAG_UNATTACHED（wire 脚附着+悬空
    # 脚按成组附着不报，两路不对称）；同坐
    # 标叠脚逐脚路由 bus_labels 双计。现同
    # 坐标去重，bus 附着在场时实例只保留真
    # 附着 wire 点、全悬空不建实例，check1/
    # check2 同账。
    head = (
        '(kicad_sch (version 20230121) '
        '(lib_symbols (symbol "Device:R" '
        '(symbol "R_1_1" '
        '(pin passive line (at 0 3.81 270) '
        '(name "~") (number "1")) '
        '(pin passive line (at 0 -3.81 90) '
        '(name "~") (number "2")))) '
        '(symbol "power:DUAL" (symbol "DUAL_1_1" '
        '(pin power_in line (at 0 0 0) '
        '(name "A") (number "1")) '
        '(pin power_in line (at 10 0 0) '
        '(name "B") (number "2")))) '
        '(symbol "power:SAME" (symbol "SAME_1_1" '
        '(pin power_in line (at 0 0 0) '
        '(name "A") (number "1")) '
        '(pin power_in line (at 0 0 0) '
        '(name "B") (number "2"))))) ')

    def sym(ref, x, y):
        return (f'(symbol (lib_id "Device:R") '
                f'(at {x} {y} 0) (unit 1) '
                f'(property "Reference" "{ref}") '
                f'(property "Value" "10k")) ')

    def power(val, x, y, lib="power:DUAL", extra=""):
        return (f'(symbol (lib_id "{lib}") '
                f'(at {x} {y} 0) {extra}(unit 1) '
                '(property "Reference" "#PWR01") '
                f'(property "Value" "{val}")) ')

    def run(body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(head + body + ")",
                            encoding="utf-8")
            result = cli.check1(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        nets = {c.designator: {p.number: p.net
                                for p in c.pins}
                for c in comps}
        return result, stats, nets

    bus = ('(bus_entry (at 60 90) (size -2.54 2.54)) '
           '(bus (pts (xy 57.46 92.54) '
           '(xy 57.46 132.54))) '
           '(bus_entry (at 60 130) (size -2.54 2.54)) ')
    stub1 = ('(wire (pts (xy 100 96.19) (xy 100 90) '
             '(xy 60 90))) ')
    stub2 = ('(wire (pts (xy 60 130) (xy 100 130) '
             '(xy 100 136.19))) ')
    lab2 = '(label "DATA[0]" (at 80 130 0)) '
    base = sym("R1", 100, 100) + sym("R2", 100, 140) \
        + stub1 + stub2 + bus
    # 双脚同落桩传播；单脚附着+悬空脚不报
    # 未附着（成组附着口径）。
    result, _s, nets = run(
        base + power("DATA[0]", 80, 90) + lab2)
    assert nets["R1"]["1"] == "DATA[0]"
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    result, _s, nets = run(
        base + power("DATA[0]", 95, 90) + lab2)
    assert nets["R1"]["1"] == "DATA[0]"
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    # 一脚落 entry bus 点配对、另一脚悬空：
    # 此前误报 NET_FLAG_UNATTACHED，现不报
    # 且传播成立；镜像序同账。
    result, stats, nets = run(
        base + power("DATA[0]", 57.46, 92.54) + lab2)
    assert nets["R1"]["1"] == "DATA[0]"
    assert stats["kicad_sch_bus_labels"] == 1
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    result, _s, nets = run(
        base + power("DATA[0]", 47.46, 92.54) + lab2)
    assert nets["R1"]["1"] == "DATA[0]"
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    # 一脚落 bus 段中段、另一脚悬空：同单脚
    # bus 口径不报未附着，bus_labels 披露，
    # 不猜配对。
    result, stats, nets = run(
        base + power("DATA[0]", 57.46, 102.54) + lab2)
    assert nets["R1"]["1"] is None
    assert stats["kicad_sch_bus_labels"] == 1
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    # 同坐标叠脚落 bus 点只计一次 bus_labels
    # （此前逐脚双计），传播照常。
    result, stats, nets = run(
        base + power("DATA[0]", 57.46, 92.54,
                     lib="power:SAME") + lab2)
    assert nets["R1"]["1"] == "DATA[0]"
    assert result["kicad_sch_bus_labels"] == 1
    assert stats["kicad_sch_bus_labels"] == 1
    # 双脚全悬空仍报未附着（不因多脚放行）。
    result, _s, _n = run(
        base + power("DATA[0]", 80, 50) + lab2)
    assert "NET_FLAG_UNATTACHED" in [
        f["kind"] for f in result["findings"]]
    # VF 交叉残留：bus 侧电源无配对负例——
    # 电源落 entry bus 点、对侧桩无同名标号
    # 时不猜配对（R1 网名 None）、bus_labels
    # 披露、不报未附着，check1/check2 同账。
    result, stats, nets = run(
        sym("R1", 100, 100) + sym("R2", 100, 140)
        + stub1 + stub2 + bus
        + power("DATA[0]", 57.46, 92.54))
    assert nets["R1"]["1"] is None
    assert nets["R2"]["1"] is None
    assert result["kicad_sch_bus_labels"] == 1
    assert stats["kicad_sch_bus_labels"] == 1
    assert "NET_FLAG_UNATTACHED" not in [
        f["kind"] for f in result["findings"]]
    # VF 交叉残留：冲突去重欧氏距离——重复
    # 直连冲突 entry 对角偏 (0.008,0.008)
    # 欧氏 0.0113 超容差逐个计 2（此前切比
    # 雪夫盒误判同一漏计）；偏 (0.005,0.005)
    # 欧氏内只计 1。虚拟对容差去重+自环跳
    # 过：偏 0.005 的重复 entry 只留一条虚
    # 拟段，同 wire 点两 entry 自环不产段。
    from geotruth.check1 import \
        _kicad_bus_virtual_segments
    bus_seg = [((57.46, 92.54), (57.46, 132.54))]
    for offset, expected in ((0.008, 2), (0.005, 1)):
        stats = {}
        _kicad_bus_virtual_segments(
            [], bus_seg,
            [((60.0, 90.0), (57.46, 92.54)),
             ((60.0 + offset, 90.0 + offset),
              (57.46 + offset, 92.54 + offset))],
            [((60.0, 90.0), "DATA[0]"),
             ((60.0 + offset, 90.0 + offset),
              "DATA[0]")],
            [],
            [((57.46, 92.54), "DATA[1]"),
             ((57.46 + offset, 92.54 + offset),
              "DATA[1]")],
            stats)
        assert stats[
            "kicad_sch_bus_entry_label_conflicts"] \
            == expected, (offset, stats)
    virtual = _kicad_bus_virtual_segments(
        [((60.0, 90.0), (100.0, 90.0)),
         ((60.0, 130.0), (100.0, 130.0))],
        bus_seg,
        [((60.0, 90.0), (57.46, 92.54)),
         ((60.005, 90.0), (57.46, 92.54)),
         ((60.0, 130.0), (57.46, 132.54))],
        [((80.0, 90.0), "DATA[0]"),
         ((80.0, 130.0), "DATA[0]")],
        [], [], {})
    assert virtual == [((60.0, 90.0), (60.0, 130.0))]
    virtual = _kicad_bus_virtual_segments(
        [], bus_seg,
        [((60.0, 90.0), (57.46, 92.54)),
         ((60.0, 90.0), (57.46, 102.54))],
        [((60.0, 90.0), "DATA[0]")],
        [], [], {})
    assert virtual == []



def test_vh_kicad_sch_power_unit_style_selection():
    # Round VH：电源符号多 unit/style 引脚选择
    # 与 bus_entry 双侧直连组合仲裁。合成证
    # 明：unit2+convert yes 选 _2_2 脚落 entry
    # bus 点配对 pin 锁定。真洞：unit 0/负值、
    # style 3+ 非法值照常入选引脚整组落空且
    # 电源回退原点冒充网名点；重复 unit/
    # convert 只取首个、convert 与 body_style
    # 冲突恒后者胜，全无信号；重复 lib 符号
    # 后声明静默覆盖；lib pin at 畸形静默丢
    # 弃。现共享 _kicad_unit_style 逐声明校验
    # 计数，选脚落空计数且不回退原点，重复
    # lib 首胜计数，畸形 pin 逐个计数，
    # check1/check2/scan 同账。
    lib = (
        '(lib_symbols (symbol "power:GND" '
        '(symbol "GND_1_1" (pin passive line '
        '(at 0 0 0) (name "P") (number "1"))) '
        '(symbol "GND_1_2" (pin passive line '
        '(at 5 0 0) (name "P") (number "1"))) '
        '(symbol "GND_2_1" (pin passive line '
        '(at 0 5 0) (name "P") (number "1"))) '
        '(symbol "GND_2_2" (pin passive line '
        '(at 5 5 0) (name "P") (number "1"))))) ')

    def run(extra, lib_text=lib, body=""):
        text = ('(kicad_sch (version 20231120) ' + lib_text
                + '(symbol (lib_id "power:GND") '
                '(at 100 100 0) ' + extra
                + ' (property "Reference" "#PWR1") '
                '(property "Value" "GND")) ' + body + ')')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(text, encoding="utf-8")
            result = cli.check1(str(path))
            scan = cli.scan(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            _load_kicad_sch_components(str(path), stats)
        return result, scan, stats

    # 合法多 unit/style 零计数；选 _2_2 脚
    # (105,95) 落 wire 桩附着不报未附着。
    wire = '(wire (pts (xy 105 95) (xy 110 95))) '
    result, scan, stats = run(
        '(unit 2) (convert yes)', body=wire)
    assert result["findings"] == []
    assert stats == {}
    assert scan["placements"][0]["unit"] == 2
    # 非法 unit/style 计畸形、按默认选脚。
    for extra in ('(unit 0)', '(unit -1)',
                  '(body_style 3)', '(unit)',
                  '(unit 1) (unit 2)',
                  '(convert yes) (convert no)',
                  '(convert yes) (body_style 1)',
                  '(body_style 1) (convert yes)',
                  '(unit 2 3)'):
        result, scan, stats = run(extra)
        assert result[
            "kicad_sch_malformed_unit_inputs"] == 1, extra
        assert stats[
            "kicad_sch_malformed_unit_inputs"] == 1, extra
        assert scan[
            "kicad_sch_malformed_unit_inputs"] == 1, extra
    result, scan, _s = run('(unit 0)')
    assert scan["placements"][0]["unit"] == 1
    # 选脚落空：unit 3 无此 unit，计数且不回
    # 退原点——原点落 wire 桩亦不假附着/不
    # 报未附着（无实例），披露键在场。
    result, scan, stats = run(
        '(unit 3)',
        body='(wire (pts (xy 100 100) (xy 110 100))) ')
    assert result[
        "kicad_sch_symbol_without_selected_pins"] == 1
    assert stats[
        "kicad_sch_symbol_without_selected_pins"] == 1
    assert all(f["kind"] != "NET_FLAG_UNATTACHED"
               for f in result["findings"])
    # 重复 lib 符号首胜计数；畸形 pin 计数+
    # 选脚落空计数。
    dup_lib = lib[:-2] + (
        ' (symbol "power:GND" (symbol "GND_1_1" '
        '(pin passive line (at 9 9 0) '
        '(name "P") (number "1"))))) ')
    result, _scan, stats = run('(unit 1)', dup_lib)
    assert result["kicad_sch_duplicate_lib_symbols"] == 1
    assert stats["kicad_sch_duplicate_lib_symbols"] == 1
    bad_lib = (
        '(lib_symbols (symbol "power:GND" '
        '(symbol "GND_1_1" (pin passive line '
        '(at bogus 0 0) (name "P") '
        '(number "1"))))) ')
    result, _scan, stats = run('(unit 1)', bad_lib)
    assert result["kicad_sch_malformed_lib_pins"] == 1
    assert result[
        "kicad_sch_symbol_without_selected_pins"] == 1
    assert stats["kicad_sch_malformed_lib_pins"] == 1
    # VG 交叉残留：电源脚落标号点（非 wire
    # 段）+另一脚落 entry bus 点，bus 在场口
    # 径 pin——电源实例不保留非真附着 wire
    # 点、不报电源未附着；标号本身未落导线
    # 的 NET_FLAG_UNATTACHED 照常（component
    # 为标号自身），bus_labels 披露 1。
    dual_lib = (
        '(lib_symbols (symbol "power:DUAL" '
        '(symbol "DUAL_1_1" (pin passive line '
        '(at 0 0 0) (name "A") (number "1")) '
        '(pin passive line (at 10 0 0) '
        '(name "B") (number "2"))))) ')
    body = (
        '(label "GND" (at 90 90 0)) '
        '(bus_entry (at 97.46 87.46) '
        '(size 2.54 2.54)) '
        '(bus (pts (xy 100 90) (xy 110 90))) ')
    text = ('(kicad_sch (version 20231120) ' + dual_lib
            + body
            + '(symbol (lib_id "power:DUAL") '
            '(at 90 90 0) (unit 1) '
            '(property "Reference" "#PWR1") '
            '(property "Value" "GND"))) ')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.kicad_sch"
        path.write_text(text, encoding="utf-8")
        result = cli.check1(str(path))
    assert result["kicad_sch_bus_labels"] == 1
    assert [(f["kind"], f["detail"].get("component_id"))
            for f in result["findings"]] == [
                ("NET_FLAG_UNATTACHED", "")]
    # VG 交叉残留：虚拟去重非传递/顺序依赖
    # pin——链式偏移 0/0.008/0.016mm 两声明
    # 序保留虚拟对条数 3 vs 2（贪心首胜，
    # 不作传递闭包）。
    virtual = check1_mod._kicad_bus_virtual_segments
    bus = [((0.0, 0.0), (100.0, 0.0))]
    points = {"A": (0.0, 10.0), "B": (50.0, 10.0),
              "C": (0.008, 10.0), "D": (0.016, 10.0)}
    kept = []
    for order in ("ABCD", "CBAD"):
        entries = [(points[k], (points[k][0], 0.0))
                   for k in order]
        labels = [(points[k], "DATA[0]") for k in order]
        kept.append(virtual([], bus, entries, labels,
                            (), (), {}))
    assert [len(k) for k in kept] == [3, 2]
    assert {frozenset(pair) for pair in kept[0]} != \
        {frozenset(pair) for pair in kept[1]}


def test_vi_kicad_sch_power_mirror_rotation_unit_style():
    # Round VI：电源符号 mirror/旋转与多
    # unit/style 选脚组合仲裁。合成证明：合法
    # mirror x/y、rot90、rot90+mirror 与
    # unit/style 组合落点零计数 pin 锁定。真
    # 洞：重复 at/lib_id/mirror 节点只取首个
    # 静默、空 (mirror) 静默、at 角度畸形在
    # check1/check2 静默回退 0（scan 独计三路
    # 分裂）、at 多余 token 静默、at 坐标畸形
    # 整符号静默消失。现共享
    # _kicad_symbol_placement 逐项计数，
    # check1/check2/scan 同账。VH 交叉残留：
    # 空 lib 与选脚落空分开计数、普通符号选
    # 脚落空不回退原点、非法 unit/style 空选
    # 裁决（不默认选 1，非法后合法补位照常）。
    lib = (
        '(lib_symbols (symbol "power:GND" '
        '(symbol "GND_1_1" (pin passive line '
        '(at 5 0 0) (name "P") (number "1"))) '
        '(symbol "GND_1_2" (pin passive line '
        '(at 0 5 0) (name "P") (number "1"))) '
        '(symbol "GND_2_1" (pin passive line '
        '(at -5 0 0) (name "P") (number "1"))) '
        '(symbol "GND_2_2" (pin passive line '
        '(at 0 -5 0) (name "P") (number "1"))))) ')

    def run(extra, at="(at 100 100 0)", body="",
            lib_text=lib, symbol=None):
        if symbol is None:
            symbol = ('(symbol (lib_id "power:GND") '
                      + at + ' ' + extra
                      + ' (property "Reference" "#PWR1") '
                      '(property "Value" "GND")) ')
        text = ('(kicad_sch (version 20231120) '
                + lib_text + symbol + body + ')')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(text, encoding="utf-8")
            result = cli.check1(str(path))
            scan = cli.scan(str(path))
            from geotruth.check2 import \
                _load_kicad_sch_components
            stats = {}
            comps = _load_kicad_sch_components(
                str(path), stats)
        return result, scan, stats, comps

    # 合法组合零计数、落点附着。
    for extra, at, wire in (
            ('(unit 2) (convert yes)', "(at 100 100 0)",
             '(wire (pts (xy 100 105) (xy 110 105))) '),
            ('(mirror x) (unit 2) (convert yes)',
             "(at 100 100 0)",
             '(wire (pts (xy 100 95) (xy 110 95))) '),
            ('(mirror y) (unit 2) (convert yes)',
             "(at 100 100 0)",
             '(wire (pts (xy 100 105) (xy 110 105))) '),
            ('(unit 1)', "(at 100 100 90)",
             '(wire (pts (xy 100 95) (xy 110 95))) '),
            ('(mirror x) (unit 1) (convert yes)',
             "(at 100 100 90)",
             '(wire (pts (xy 105 100) (xy 110 100))) ')):
        result, _scan, stats, _comps = run(
            extra, at=at, body=wire)
        assert result["findings"] == [], extra
        assert stats == {}, extra
    wire105 = '(wire (pts (xy 105 100) (xy 110 100))) '
    # 重复声明/空 mirror/角度畸形逐项计数，
    # 三路同账，首声明胜落点不变。
    for extra, at, key in (
            ('(mirror x) (mirror y) (unit 1)',
             "(at 100 100 0)",
             "kicad_sch_malformed_symbol_declarations"),
            ('(at 200 200 0) (unit 1)', "(at 100 100 0)",
             "kicad_sch_malformed_symbol_declarations"),
            ('(lib_id "power:OTHER") (unit 1)',
             "(at 100 100 0)",
             "kicad_sch_malformed_symbol_declarations"),
            ('(mirror) (unit 1)', "(at 100 100 0)",
             "kicad_sch_malformed_mirror_inputs"),
            ('(unit 1)', "(at 100 100 bogus)",
             "kicad_sch_malformed_symbol_angles"),
            ('(unit 1)', "(at 100 100 nan)",
             "kicad_sch_malformed_symbol_angles"),
            ('(unit 1)', "(at 100 100 0 extra)",
             "kicad_sch_malformed_symbol_angles"),
            ('(unit 1)', "(at 100)",
             "kicad_sch_malformed_symbol_positions")):
        result, scan, stats, _comps = run(
            extra, at=at, body=wire105)
        assert result[key] == 1, (extra, result)
        assert stats[key] == 1, (extra, stats)
        assert scan[key] == 1, (extra, scan)
    # VH 残留：空 lib 分开计数、普通符号选脚
    # 落空不回退原点（原点落 wire 亦只报悬空
    # 导线、不假附着）、非法 unit 空选。
    lib_r = ('(lib_symbols (symbol "Device:R" '
             '(symbol "R_1_1" (pin passive line '
             '(at 5 0 0) (name "P") '
             '(number "1"))))) ')
    def regular(unit_decl):
        return ('(symbol (lib_id "Device:R") '
                '(at 100 100 0) ' + unit_decl
                + ' (property "Reference" "R1") '
                '(property "Value" "10k")) ')
    wire_origin = '(wire (pts (xy 100 100) (xy 110 100))) '
    result, _scan, stats, comps = run(
        "", lib_text='(lib_symbols (symbol "Device:R")) ',
        symbol=regular("(unit 1)"), body=wire_origin)
    assert result["kicad_sch_empty_lib_symbols"] == 1
    assert stats["kicad_sch_empty_lib_symbols"] == 1
    assert "kicad_sch_symbol_without_selected_pins" \
        not in result
    for unit_decl in ("(unit 3)", "(unit 0)",
                      "(unit bogus)", "(body_style 3)"):
        result, _scan, stats, comps = run(
            "", lib_text=lib_r,
            symbol=regular(unit_decl), body=wire_origin)
        assert result[
            "kicad_sch_symbol_without_selected_pins"] == 1, \
            unit_decl
        assert stats[
            "kicad_sch_symbol_without_selected_pins"] == 1
        assert [f["kind"] for f in result["findings"]] == \
            ["FLOATING_WIRE"], unit_decl
        assert len(comps[0].pins) == 0, unit_decl
    # 非法后合法补位照常选脚。
    result, _scan, stats, comps = run(
        "", lib_text=lib_r,
        symbol=regular("(unit 0) (unit 1)"), body=wire105)
    assert result["findings"] == []
    assert result["kicad_sch_malformed_unit_inputs"] == 2
    assert len(comps[0].pins) == 1


def test_vj_kicad_sch_power_property_duplicate_malformed():
    # Round VJ：KiCad 电源/普通符号 property
    # Reference/Value 重复畸形仲裁。合成证明改
    # 前：property 缺值/值非标量/名非标量/名
    # 带空白/名大小写异写/额外标量 token 全静
    # 默跳过、符号无声丢弃零信号；首声明空值
    # 阻断后续合法同名（电源 Value "" 后
    # "GND" 网名丢、Reference "" 后 "R1" 位
    # 号丢）；旧式 fields 整段静默。现共享
    # _kicad_symbol_properties：畸形逐项计
    # kicad_sch_malformed_properties，名去空
    # 白/已知五名大小写归一绑定，重复首非空
    # 胜、首空后续非空补位，check1/check2/
    # scan 同账。
    lib = ('(lib_symbols (symbol "Device:R" '
           '(symbol "R_1_1" (pin passive line '
           '(at 0 3.81 270) (length 2.54) '
           '(name "~") (number "1")) '
           '(pin passive line (at 0 -3.81 90) '
           '(length 2.54) (name "~") '
           '(number "2")))) '
           '(symbol "power:GND" (symbol "GND_1_1" '
           '(pin power_in line (at 0 0 270) '
           '(length 0) (name "GND") '
           '(number "1"))))) ')
    wire = ('(wire (pts (xy 100 96.19) (xy 100 90))) '
            '(label "GND" (at 100 90 0)) ')

    def run(props, lib_id="Device:R", at="100 100 0"):
        sch = (f'(kicad_sch (version 20230121) {lib}'
               f'(symbol (lib_id "{lib_id}") (at {at}) '
               f'(unit 1) {props}) {wire})')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.kicad_sch"
            path.write_text(sch, encoding="utf-8")
            return cli.check1(str(path)), cli.scan(str(path))

    # 畸形声明计数、符号不静默消失无从归因。
    for props in (
            '(property "Reference") (property "Value" "10k")',
            '(property "Reference" (at 0 0))',
            '(property (name "Reference") "R1")',
            '(property) (property "Reference" "R1")'):
        result, _scan = run(props)
        assert result[
            "kicad_sch_malformed_properties"] == 1, props
    # 名空白/大小写异写归一绑定+计数，位号在场。
    for props in ('(property " Reference " "R1")',
                  '(property "reference" "R1")',
                  '(property "Reference" "R1" "R2")'):
        result, scan = run(props)
        assert result[
            "kicad_sch_malformed_properties"] == 1, props
        assert scan["placements"][0]["reference"] == "R1"
        assert [f["kind"] for f in result["findings"]] == [
            "PIN_UNCONNECTED"], props
    # 重复首畸形后合法补位；首合法后畸形两键同计。
    result, scan = run(
        '(property "Reference") '
        '(property "Reference" "R1")')
    assert result["kicad_sch_malformed_properties"] == 1
    assert "kicad_sch_duplicate_properties" not in result
    assert scan["placements"][0]["reference"] == "R1"
    result, _scan = run(
        '(property "Reference" "R1") '
        '(property "Reference")')
    assert result["kicad_sch_malformed_properties"] == 1
    assert result["kicad_sch_duplicate_properties"] == 1
    # 首空后续非空补位：电源网名/位号不丢。
    result, scan = run(
        '(property "Reference" "#PWR01") '
        '(property "Value" "") (property "Value" "GND")',
        lib_id="power:GND", at="100 90 0")
    assert result["kicad_sch_duplicate_properties"] == 1
    assert "kicad_sch_power_without_net_name" not in result
    assert scan["placements"][0]["value"] == "GND"
    result, scan = run(
        '(property "Reference" "") '
        '(property "Reference" "R1")')
    assert scan["placements"][0]["reference"] == "R1"
    assert [f["kind"] for f in result["findings"]] == [
        "PIN_UNCONNECTED"]
    # 首非空胜不变；单空 Reference 计畸形。
    result, scan = run(
        '(property "Reference" "R1") '
        '(property "Value" "10k") (property "Value" "20k")')
    assert scan["placements"][0]["value"] == "10k"
    result, _scan = run('(property "Reference" "")')
    assert result["kicad_sch_malformed_properties"] == 1
    # 旧式 fields 每 field 计畸形不绑定；合法
    # at/effects 附属节点零计数。
    result, scan = run(
        '(fields (field (name "Reference") "R1") '
        '(field (name "Value") "10k"))')
    assert result["kicad_sch_malformed_properties"] == 2
    assert scan["placements"][0]["reference"] is None
    result, _scan = run(
        '(property "Reference" "R1" (at 100 95 0) '
        '(effects (font (face "KiCad Font") (size 1.27 1.27) (thickness 0.15) (bold no) (italic no) (line_spacing 1.0) (color 0 0 0 255)) (justify left) (hide no)))')
    assert "kicad_sch_malformed_properties" not in result
    # 电源 Reference 畸形、lib 电源口径照常传播。
    result, scan = run(
        '(property "Reference") (property "Value" "GND")',
        lib_id="power:GND", at="100 90 0")
    assert result["kicad_sch_malformed_properties"] == 1
    assert scan["placements"][0]["value"] == "GND"


if __name__ == "__main__":
    test_good_fixture_zero_findings()
    test_missing_vcc_stub_flag_unattached()
    test_duplicate_vcc_flag_creates_islands()
    test_same_net_disconnected_islands_detail()
    test_shifted_wire_start_near_miss()
    test_wire_endpoint_near_miss_detail_exact_kind_and_fields()
    test_pin_unconnected_detail_exact_kind_and_fields()
    test_floating_wire_detected()
    test_floating_wire_detail_exact_kind_and_fields()
    test_net_flag_unattached_detail_exact_kind_and_fields()
    test_malformed_transform_inputs_counted_not_guessed()
    test_cli_malformed_transform_dynamic_keys_only_when_nonzero()
    test_qo_attr_parent_id_key_strict_coercion()
    test_qo_pin_component_part_id_head_id_strict_coercion()
    test_qo_line_group_strict_coercion()
    test_qo_designator_global_net_name_strict_coercion()
    test_qo_cli_dynamic_keys_and_scan_unaffected()
    test_qp_placement_part_id_strict_coercion()
    test_qp_scan_dynamic_key_and_check1_unaffected()
    test_qt_line_endpoint_inputs_counted_not_guessed()
    test_qw_pin_component_coordinate_inputs_counted_not_guessed()
    test_qx_placement_coordinate_inputs_counted_not_guessed()
    test_rl_check1_float_sites_overflow_and_overlong_strings()
    test_ro_extract_float_sites_overflow_and_overlong_strings()
    test_rp_coordinate_bound_entry_clamp()
    test_rr_extract_coordinate_and_rotation_bound_clamp()
    test_tf_malformed_record_head_skipped_not_crash()
    test_ti_container_malformed_sweep()
    test_tj_schematic_geometry_sweep()
    test_tk_placement_duplicate_and_rotation_normalize()
    test_tk_utf16_rescue_buffer_cap()
    test_tl_net_label_sweep()
    test_tl_rotation_normalize_edge()
    test_tn_hierarchy_port_and_package_variant_sweep()
    test_tp_cross_page_global_net_propagation()
    test_tr_hierarchy_sheet_port_group_attachment()
    test_uv_cli_check1_kicad_sch_routing()
    test_uw_kicad_sch_uv_residuals()
    test_ux_cli_scan_kicad_sch_routing()
    test_uy_kicad_sch_sheet_pin_bus_label_propagation()
    test_uz_kicad_sch_bus_member_entry_propagation()
    test_va_kicad_sch_junction_bus_entry_direct()
    test_vb_kicad_sch_junction_on_bus_bus_side_direct()
    test_vc_kicad_sch_bus_entry_both_side_conflict_sheet_pin()
    test_vd_kicad_sch_sheet_pin_wire_direct_same_component_entries()
    test_ve_kicad_sch_sheet_pin_both_side_same_bus_entries()
    test_vf_kicad_sch_virtual_endpoint_direct_power_label()
    test_vg_kicad_sch_power_multi_pin_bus_entry()
    test_vh_kicad_sch_power_unit_style_selection()
    test_vi_kicad_sch_power_mirror_rotation_unit_style()
    test_vj_kicad_sch_power_property_duplicate_malformed()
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
    print(f"{sum(1 for _n, _v in list(globals().items()) if _n.startswith('test_') and callable(_v))} check1 tests passed")
