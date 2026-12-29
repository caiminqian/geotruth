"""测试：约束性 finding 归因原型。

这些测试不修改 check3 的 level，也不依赖具体模型；它们验证三件事：
候选与 evidence id 的绑定、动作枚举封闭性，以及不会把几何 finding
偷偷升级成「已确认根因」。使用轻量的 SimpleNamespace 模拟
check3/PourFinding 的最小字段。
"""

import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import attribute


class _FakeHTTPResponse:
    def __init__(self, payload):
        self._bytes = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def read(self):
        return self._bytes


def _finding(kind="FOREIGN_NET_SHORT", **detail):
    level = detail.pop("level", "HARD")
    return SimpleNamespace(kind=kind, level=level, detail=detail)


def _cause_ids(tree):
    return [node.cause_id for node in tree.candidate_leaves()]


def test_contact_candidate_is_bound_to_existing_evidence():
    finding = _finding(
        primitive_id_a="line-17",
        primitive_id_b="pad-4",
        kind_a="LINE",
        kind_b="PAD",
        net_a="GND",
        net_b="$1N1",
        clearance=0.0,
        center_a=(10.0, 20.0),
        center_b=(10.0, 20.0),
    )
    tree = attribute.attribute_finding(finding)

    assert tree.finding_kind == "FOREIGN_NET_SHORT"
    assert _cause_ids(tree) == ["foreign_net_contact"]
    contact = next(node for node in tree.candidate_leaves()
                   if node.cause_id == "foreign_net_contact")
    assert contact.action is attribute.Action.INSPECT_GEOMETRY
    assert {item.evidence_id for item in tree.evidence} == {
        "ev-geometry",
        "ev-level",
        "ev-nets",
    }
    assert contact.evidence_ids == ("ev-geometry", "ev-nets")
    assert tree.to_dict()["actions"] == ["inspect_geometry"]
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': 'LINE', 'kind_b': 'PAD', 'primitive_id_a': 'line-17', 'primitive_id_b': 'pad-4', 'clearance': 0.0, 'center_a': (10.0, 20.0), 'center_b': (10.0, 20.0)}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '$1N1'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level']}


def test_spacing_is_not_served_as_contact():
    finding = _finding(
        kind="SPACING_VIOLATION",
        net_a="GND",
        net_b="$1N1",
        clearance=5.9,
        kind_a="LINE",
        kind_b="LINE",
    )
    tree = attribute.attribute_finding(finding)
    claims = " ".join(node.claim for node in tree.candidate_leaves())

    assert _cause_ids(tree) == ["clearance_below_threshold"]
    assert "未发现零距离接触" in claims
    assert tree.to_dict()["actions"] == ["inspect_geometry"]
    assert tree.to_dict() == {'finding_kind': 'SPACING_VIOLATION', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'clearance_below_threshold', 'claim': '两者未发现零距离接触，但净距低于当前最小间距阈值；这是间距违例，本身不足以断言 X/Y 投影之外的短路。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'clearance_below_threshold', 'claim': '两者未发现零距离接触，但净距低于当前最小间距阈值；这是间距违例，本身不足以断言 X/Y 投影之外的短路。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': 'LINE', 'kind_b': 'LINE', 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 5.9, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '$1N1'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level']}


def test_pour_and_multiple_labels_are_additive_context_not_exoneration():
    finding = _finding(
        kind="FOREIGN_NET_SHORT",
        kind_a="PAD",
        kind_b="POUR",
        net_a="GND",
        net_b="3V3",
        clearance=0.0,
        containment_margin=None,
        pour_outline_unresolved=True,
        pour_id="e35",
        co_island=True,
        island_size=4,
        island_n_labels=2,
        multi_label_island=True,
        level="HARD",
    )
    tree = attribute.attribute_finding(finding)
    causes = {node.cause_id: node for node in tree.candidate_leaves()}

    assert list(causes) == [
        "foreign_net_contact",
        "pour_outline_unresolved",
        "multi_net_copper_island",
    ]
    assert causes["pour_outline_unresolved"].action is attribute.Action.READ_IMPLIED_COPPER
    assert causes["multi_net_copper_island"].action is attribute.Action.VERIFY_NET_DECLARATION
    assert finding.level == "HARD"
    serialized = tree.to_dict()
    assert serialized == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}, {'cause_id': 'pour_outline_unresolved', 'claim': '接触涉及 POUR 源多边形，但 POUR 的最终 anti-pad/keepout 未被建模（containment margin 不可用）。这不支持自动判 WARN，也不等同确认短路。', 'evidence_ids': ['ev-pour'], 'children': [], 'action': 'read_implied_copper'}, {'cause_id': 'multi_net_copper_island', 'claim': '接触两端位于同一个铜岛，但该岛上有多个已声明网络；这是一条标签/声明歧义，既不能把它们自动合并，也不能据此取消几何发现。', 'evidence_ids': ['ev-island', 'ev-geometry'], 'children': [], 'action': 'verify_net_declaration'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}, {'cause_id': 'pour_outline_unresolved', 'claim': '接触涉及 POUR 源多边形，但 POUR 的最终 anti-pad/keepout 未被建模（containment margin 不可用）。这不支持自动判 WARN，也不等同确认短路。', 'evidence_ids': ['ev-pour'], 'children': [], 'action': 'read_implied_copper'}, {'cause_id': 'multi_net_copper_island', 'claim': '接触两端位于同一个铜岛，但该岛上有多个已声明网络；这是一条标签/声明歧义，既不能把它们自动合并，也不能据此取消几何发现。', 'evidence_ids': ['ev-island', 'ev-geometry'], 'children': [], 'action': 'verify_net_declaration'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': 'PAD', 'kind_b': 'POUR', 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.0, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '3V3'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}, {'evidence_id': 'ev-island', 'kind': 'copper-island evidence', 'summary': '两端所属的物理铜岛、标签数与元素数；多标签不等于同网证明。', 'data': {'co_island': True, 'island_n_labels': 2, 'island_size': 4}}, {'evidence_id': 'ev-pour', 'kind': 'pour-containment evidence', 'summary': '该接触是否落在 POUR 外框内、边缘余量及 keepout 假设。', 'data': {'pour_id': 'e35', 'containment_margin': None, 'pour_keepout': None, 'pour_outline_unresolved': True}}], 'actions': ['inspect_geometry', 'read_implied_copper', 'verify_net_declaration'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level', 'ev-island', 'ev-pour']}
    assert serialized["actions"] == [
        "inspect_geometry",
        "read_implied_copper",
        "verify_net_declaration",
    ]


def test_all_cause_evidence_ids_are_from_the_same_finding():
    finding = _finding(
        kind="FOREIGN_NET_SHORT",
        kind_a="VIA",
        kind_b="LINE",
        net_a="GND",
        net_b="GND",
        clearance=0.0,
        pour_id=None,
    )
    tree = attribute.attribute_finding(finding)
    ids = {item.evidence_id for item in tree.evidence}
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': 'VIA', 'kind_b': 'LINE', 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.0, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': 'GND'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level']}
    expected_evidence_ids = {
        "foreign_net_contact": {"ev-geometry", "ev-nets"},
    }
    cause_ids = _cause_ids(tree)
    assert cause_ids == ["foreign_net_contact"], (
        f"actual candidate cause ids {cause_ids}"
    )
    for node in tree.candidate_leaves():
        assert node.evidence_ids, node.cause_id
        assert (
            set(node.evidence_ids)
            == expected_evidence_ids.get(node.cause_id)
        ), node.cause_id
        assert ids == {"ev-geometry", "ev-level", "ev-nets"}, (
            f"{node.cause_id}: actual evidence ids {sorted(ids)}"
        )


def test_unknown_kind_escalates_instead_of_inventing_a_cause():
    finding = _finding(kind="SOME_NEW_KIND", net_a="A", net_b="B", clearance=0.5)
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.actions() == (attribute.Action.ESCALATE,)
    assert "伪造" in tree.candidate_leaves()[0].claim
    assert tree.to_dict() == {'finding_kind': 'SOME_NEW_KIND', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'action': None}, 'candidates': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': None, 'kind_b': None, 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.5, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'A', 'net_b': 'B'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['escalate_to_human'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level']}


def test_missing_supported_fields_escalate_instead_of_unknown_evidence():
    # 曾经的 bug：FOREIGN_NET_SHORT 节点引用 ev-geometry/ev-nets，但只有
    # level、没有几何或网络字段时 build_evidence 不会生成它们，直接抛
    # ValueError。缺证据应降级为“无法定性”，而不是让整条报告构建失败。
    finding = _finding(kind="FOREIGN_NET_SHORT")
    tree = attribute.attribute_finding(finding)
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'action': None}, 'candidates': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'evidence': [{'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['escalate_to_human'], 'evidence_ids': ['ev-level']}

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.actions() == (attribute.Action.ESCALATE,)
    assert (
        set(tree.candidate_leaves()[0].evidence_ids)
        == {item.evidence_id for item in tree.evidence}
        == {"ev-level"}
    )


def test_network_only_failure_does_not_invent_a_geometry_contact():
    finding = _finding(kind="FOREIGN_NET_SHORT", net_a="GND", net_b="3V3")
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.actions() == (attribute.Action.ESCALATE,)
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-nets', 'ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'action': None}, 'candidates': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-nets', 'ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'evidence': [{'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '3V3'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['escalate_to_human'], 'evidence_ids': ['ev-nets', 'ev-level']}


def test_partial_geometry_keeps_the_candidate_but_does_not_claim_nets():
    finding = _finding(kind="FOREIGN_NET_SHORT", clearance=0.0)
    tree = attribute.attribute_finding(finding)
    contact = next(node for node in tree.candidate_leaves()
                   if node.cause_id == "foreign_net_contact")

    assert contact.evidence_ids == ("ev-geometry",)
    assert "FOREIGN_NET_SHORT" in contact.claim
    assert "未附两个已声明网络名" in contact.claim
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '检查器将此条 finding 记为 FOREIGN_NET_SHORT，且几何细节显示两包络在当前层的 XY 投影下接触或重叠；但未附两个已声明网络名，无法独立复核跨网关系。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '检查器将此条 finding 记为 FOREIGN_NET_SHORT，且几何细节显示两包络在当前层的 XY 投影下接触或重叠；但未附两个已声明网络名，无法独立复核跨网关系。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': None, 'kind_b': None, 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.0, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-level']}


def test_malformed_detail_value_is_treated_as_empty():
    finding = SimpleNamespace(kind="FOREIGN_NET_SHORT", level="HARD",
                              detail="legacy-non-mapping-detail")
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.to_dict()["evidence_ids"] == ["ev-level"]
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'action': None}, 'candidates': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'evidence': [{'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['escalate_to_human'], 'evidence_ids': ['ev-level']}


def test_mapping_finding_prefers_top_level_level():
    finding = {
        "kind": "FOREIGN_NET_SHORT",
        "level": "WARN",
        "detail": {
            "kind_a": "LINE",
            "kind_b": "PAD",
            "net_a": "GND",
            "net_b": "3V3",
            "clearance": 0.0,
        },
    }
    tree = attribute.attribute_finding(finding)
    level_evidence = next(item for item in tree.evidence
                          if item.evidence_id == "ev-level")
    assert level_evidence.data["level"] == "WARN"
    assert _cause_ids(tree) == ["foreign_net_contact"]
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': 'LINE', 'kind_b': 'PAD', 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.0, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '3V3'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'WARN', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level']}


def _capture_bohrium_opener(payload):
    calls = []

    def opener(request, timeout=None):
        calls.append((request, timeout))
        return _FakeHTTPResponse(payload)

    return opener, calls


def test_bohrium_model_sends_constrained_request_and_parses_code_fenced_json():
    evidence = (
        attribute.Evidence(
            "ev-geometry", "xy-projected geometry",
            "XY projection geometry.", {"clearance": 0.0},
        ),
        attribute.Evidence(
            "ev-nets", "declared-net labels",
            "Declared net labels.", {"net_a": "GND", "net_b": "3V3"},
        ),
    )
    request = attribute.AttributionRequest("FOREIGN_NET_SHORT", evidence)
    opener, calls = _capture_bohrium_opener({
        "choices": [{
            "message": {
                "content": (
                    "```json\n"
                    '{"candidates":[{"cause_id":"model-contact",'
                    '"claim":"模型候选：两个已声明网络在 XY 投影下接触",'
                    '"evidence_ids":["ev-geometry","ev-nets"],'
                    '"action":"inspect_geometry"}]}\n'
                    "```"
                ),
            },
        }],
    })
    model = attribute.BohriumAttributionModel(
        api_key="test-key",
        base_url="https://example.test/v1",
        opener=opener,
    )

    result = model.propose(request)

    request_obj, timeout = calls[0]
    assert request_obj.full_url == "https://example.test/v1/chat/completions"
    assert timeout == 120.0
    assert request_obj.get_header("Authorization") == "Bearer test-key"
    body = json.loads(request_obj.data.decode("utf-8"))
    assert body["model"] == attribute.DEFAULT_BOHRIUM_MODEL == "deepseek-v4.1-flash-1214"
    assert body["thinking"] == {"type": "disabled"}
    assert body["temperature"] == 0.0
    assert "ev-geometry" in body["messages"][1]["content"]
    assert "ev-nets" in body["messages"][1]["content"]
    assert result["source"] == "bohrium-model:deepseek-v4.1-flash-1214"
    candidate = result["candidates"][0]
    assert candidate["cause_id"] == "model-contact"
    assert candidate["action"] == "inspect_geometry"
    assert candidate["evidence_ids"] == ["ev-geometry", "ev-nets"]


def test_bohrium_model_rejects_non_finite_and_overflow_timeout():
    # Round RR：None/非法字符串此前裸抛 TypeError/ValueError，
    # 现与非有限/溢出同口径包装 AttributionModelConfigError。
    for bad in (float("inf"), float("nan"), "inf", "nan", "9" * 400,
                None, "abc", [1]):
        try:
            attribute.BohriumAttributionModel(
                api_key="test-key", base_url="https://example.test/v1",
                timeout=bad,
            )
        except attribute.AttributionModelConfigError:
            pass
        else:
            raise AssertionError(f"timeout {bad!r} should be rejected")
    try:
        attribute.BohriumAttributionModel(
            api_key="test-key", base_url="https://example.test/v1",
            timeout=10 ** 400,
        )
    except attribute.AttributionModelConfigError:
        pass
    else:
        raise AssertionError("overflowing timeout should be rejected")


def test_model_candidates_are_added_without_changing_finding_attributes():
    finding = _finding(
        kind="FOREIGN_NET_SHORT",
        kind_a="LINE",
        kind_b="PAD",
        net_a="GND",
        net_b="3V3",
        clearance=0.0,
    )

    class _Model:
        def propose(self, request):
            return {
                "candidates": [{
                    "cause_id": "vendor-contact",
                    "claim": "供应商模型给出的候选解释",
                    "evidence_ids": ["ev-geometry", "ev-nets"],
                    "action": "inspect_geometry",
                }],
            }

    tree = attribute.attribute_finding(finding, model=_Model())

    assert tree.source == "external-model-layer"
    assert _cause_ids(tree) == ["vendor-contact"]
    contact = tree.candidate_leaves()[0]
    assert contact.action is attribute.Action.INSPECT_GEOMETRY
    assert set(contact.evidence_ids) == {"ev-geometry", "ev-nets"}
    assert finding.level == "HARD"


def test_unknown_evidence_id_falls_back_to_deterministic_tree():
    finding = _finding(
        kind="FOREIGN_NET_SHORT",
        kind_a="LINE",
        kind_b="PAD",
        net_a="GND",
        net_b="3V3",
        clearance=0.0,
    )

    class _BadEvidenceModel:
        def propose(self, request):
            return {"candidates": [{
                "cause_id": "hallucinated",
                "claim": "引用了一个不存在的证据",
                "evidence_ids": ["ev-model-memory"],
                "action": "inspect_geometry",
            }]}

    tree = attribute.attribute_finding(finding, model=_BadEvidenceModel())

    assert tree.source == "deterministic-rule-layer"
    assert _cause_ids(tree) == ["foreign_net_contact"]
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry', 'ev-nets'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': 'LINE', 'kind_b': 'PAD', 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.0, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '3V3'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-nets', 'ev-level']}


def test_unknown_closed_enum_action_falls_back_to_deterministic_tree():
    finding = _finding(kind="FOREIGN_NET_SHORT", clearance=0.0)

    class _BadActionModel:
        def propose(self, request):
            return {"candidates": [{
                "cause_id": "dangerous",
                "claim": "不要删除 finding",
                "evidence_ids": ["ev-geometry"],
                "action": "delete_finding",
            }]}

    tree = attribute.attribute_finding(finding, model=_BadActionModel())

    assert tree.source == "deterministic-rule-layer"
    assert _cause_ids(tree) == ["foreign_net_contact"]
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'foreign_net_contact', 'claim': '检查器将此条 finding 记为 FOREIGN_NET_SHORT，且几何细节显示两包络在当前层的 XY 投影下接触或重叠；但未附两个已声明网络名，无法独立复核跨网关系。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry'], 'children': [], 'action': 'inspect_geometry'}], 'action': None}, 'candidates': [{'cause_id': 'foreign_net_contact', 'claim': '检查器将此条 finding 记为 FOREIGN_NET_SHORT，且几何细节显示两包络在当前层的 XY 投影下接触或重叠；但未附两个已声明网络名，无法独立复核跨网关系。anti-pad、POUR 翻空等最终铜皮信息不在本几何模型中，因此不能据此断言制造后的失效。', 'evidence_ids': ['ev-geometry'], 'children': [], 'action': 'inspect_geometry'}], 'evidence': [{'evidence_id': 'ev-geometry', 'kind': 'xy-projected geometry', 'summary': 'XY 投影下的图元类型、ID、净距与近似中心。', 'data': {'kind_a': None, 'kind_b': None, 'primitive_id_a': None, 'primitive_id_b': None, 'clearance': 0.0, 'center_a': None, 'center_b': None}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['inspect_geometry'], 'evidence_ids': ['ev-geometry', 'ev-level']}


def test_transport_failure_falls_back_to_deterministic_tree():
    finding = _finding(kind="FOREIGN_NET_SHORT", net_a="GND", net_b="3V3")

    class _OfflineModel:
        def propose(self, request):
            raise OSError("network unavailable")

    tree = attribute.attribute_finding(finding, model=_OfflineModel())

    assert tree.source == "deterministic-rule-layer"
    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.to_dict() == {'finding_kind': 'FOREIGN_NET_SHORT', 'source': 'deterministic-rule-layer', 'root': {'cause_id': 'finding-context', 'claim': '下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，也不把候选当作已确认根因。', 'evidence_ids': [], 'children': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-nets', 'ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'action': None}, 'candidates': [{'cause_id': 'unmatched_finding_shape', 'claim': '没有可用于该 checker 的确定性归因规则。该 finding 的类别可识别，但缺少可用的几何或网络字段，因此没有足够的证据把它变成具体候选。只保留原始 finding 的等级，不替它伪造一个具体原因。', 'evidence_ids': ['ev-nets', 'ev-level'], 'children': [], 'action': 'escalate_to_human'}], 'evidence': [{'evidence_id': 'ev-nets', 'kind': 'declared-net labels', 'summary': '发现涉及的声明网络名；标签本身不等于电气连通证明。', 'data': {'net_a': 'GND', 'net_b': '3V3'}}, {'evidence_id': 'ev-level', 'kind': 'checker level', 'summary': '检查器给出的 level/tag 及其 evidence tags。', 'data': {'level': 'HARD', 'tag': None, 'evidence_tags': []}}], 'actions': ['escalate_to_human'], 'evidence_ids': ['ev-nets', 'ev-level']}


def test_api_key_can_be_loaded_from_the_opencode_env_file():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / ".env"
        path.write_text(
            '# local runtime override\nBOHRIUM_API_KEY="file-key"\n',
            encoding="utf-8",
        )
        assert attribute.load_bohrium_api_key(environ={}, env_path=path) == "file-key"
        assert attribute.load_bohrium_api_key(
            environ={"BOHRIUM_API_KEY": "process-key"}, env_path=path
        ) == "process-key"


def test_tj_attribution_malformed_sweep():
    # Round TJ：构造参数严格、请求/解析错误统一包装、
    # 重复 cause_id/evidence 形态、detail 回退、非有限清洗。
    import urllib.error

    for kwargs in ({"timeout": -1}, {"timeout": 0}, {"timeout": True},
                   {"max_tokens": "abc"}, {"max_tokens": -5},
                   {"max_tokens": True}, {"max_tokens": 1.5},
                   {"base_url": 123}, {"base_url": "  "},
                   {"model": 123}):
        try:
            attribute.BohriumAttributionModel(api_key="k", **kwargs)
        except attribute.AttributionModelConfigError:
            pass
        else:
            raise AssertionError(f"ctor should reject {kwargs}")
    try:
        attribute.BohriumAttributionModel(api_key=123)
    except attribute.AttributionModelConfigError:
        pass
    else:
        raise AssertionError("ctor should reject non-string api_key")

    finding = {"kind": "FOREIGN_NET_SHORT",
               "detail": {"kind_a": "PAD", "clearance": float("nan"),
                          "net_a": "GND", "net_b": "VCC",
                          "co_island": True, "island_n_labels": 2.0}}
    request = attribute.AttributionRequest(
        "FOREIGN_NET_SHORT", attribute.build_evidence(finding))
    # 非有限 clearance 清洗为 None，证据可严格 JSON 序列化。
    json.dumps([e.to_dict() for e in request.evidence], allow_nan=False)
    # island_n_labels 整数值浮点认多标签候选。
    assert "multi_net_copper_island" in _cause_ids(
        attribute.build_deterministic_tree(finding))
    # detail 畸形回退顶层字段，不丢几何证据。
    flat = {"kind": "FOREIGN_NET_SHORT", "detail": "junk",
             "kind_a": "PAD", "clearance": 0.0,
             "net_a": "GND", "net_b": "VCC"}
    assert _cause_ids(attribute.build_deterministic_tree(flat)) == [
        "foreign_net_contact"]

    # 重复 cause_id / 非字符串 evidence id / 超界候选拒绝。
    base = {"cause_id": "x", "claim": "a",
            "evidence_ids": ["ev-geometry"],
            "action": "inspect_geometry"}
    for proposal in (
            {"candidates": [base, dict(base, claim="b")]},
            {"candidates": [dict(base, evidence_ids=[123])]},
            {"candidates": [dict(base, cause_id=123)]},
            {"candidates": [dict(base, claim="x" * 4001)]},
            {"candidates": [dict(base, cause_id=f"c{i}")
                            for i in range(65)]},
            {"candidates": []}):
        try:
            attribute.normalize_model_proposal(proposal, request)
        except attribute.AttributionModelError:
            pass
        else:
            raise AssertionError(f"proposal should reject: {proposal!r:.80}")

    class _Resp:
        def __init__(self, text):
            self._text = text

        def read(self):
            return self._text.encode()

    def model_with(opener):
        return attribute.BohriumAttributionModel(
            api_key="k", base_url="https://example.test/v1",
            opener=opener)

    # choices 畸形/深嵌套/重复键/网络错误统一 AttributionModelError，
    # 且 attribute_finding_with_model 回退确定性树。
    bad_openers = [
        lambda r, timeout=None: _Resp('{"choices": {"0": {}}}'),
        lambda r, timeout=None: _Resp("[" * 20000 + "]" * 20000),
        lambda r, timeout=None: _Resp(
            '{"choices":[{"message":{"content":'
            '"{\\"candidates\\":[],\\"candidates\\":[]}"}}]}'),
        lambda r, timeout=None: (_ for _ in ()).throw(
            urllib.error.URLError("down")),
        lambda r, timeout=None: (_ for _ in ()).throw(
            TimeoutError("slow")),
    ]
    for opener in bad_openers:
        model = model_with(opener)
        try:
            model.propose(request)
        except attribute.AttributionModelError:
            pass
        else:
            raise AssertionError("propose should wrap failure")
        tree = attribute.attribute_finding_with_model(finding, model)
        assert tree.source == "deterministic-rule-layer", tree.source


def test_tk_cause_id_falsy_non_string_rejected():
    # Round TK（TJ 交叉残留）：cause_id falsy 非字符串
    # （0/False/[]）此前被 or 跳过静默落默认 id；现拒绝。
    # None/空串视为未设，落 id/默认不变。
    finding = {"kind": "FOREIGN_NET_SHORT",
               "detail": {"kind_a": "PAD", "clearance": 0.0,
                          "net_a": "GND", "net_b": "VCC"}}
    request = attribute.AttributionRequest(
        "FOREIGN_NET_SHORT", attribute.build_evidence(finding))
    base = {"claim": "a", "evidence_ids": ["ev-geometry"],
            "action": "inspect_geometry"}
    for bad in (0, False, [], {}, 0.0):
        for key in ("cause_id", "id"):
            proposal = {"candidates": [dict(base, **{key: bad})]}
            try:
                attribute.normalize_model_proposal(proposal, request)
            except attribute.AttributionModelError:
                pass
            else:
                raise AssertionError(
                    f"should reject {key}={bad!r}")
    for ok in (dict(base), dict(base, cause_id=None),
               dict(base, cause_id=""), dict(base, cause_id="x")):
        nodes = attribute.normalize_model_proposal(
            {"candidates": [ok]}, request)
        assert len(nodes) == 1 and nodes[0].cause_id, ok


def test_tm_evidence_integrity_and_candidate_ordering():
    # Round TM：cause_id 与根节点保留名碰撞整份拒绝；完全
    # 重复候选只留首条且顺序稳定；set/bytes/自引用证据
    # 数据不再让 to_dict 序列化裸崩。
    finding = {"kind": "FOREIGN_NET_SHORT",
               "detail": {"kind_a": "LINE", "clearance": 0.0,
                          "net_a": "GND", "net_b": "VCC"}}
    request = attribute.AttributionRequest(
        "FOREIGN_NET_SHORT", attribute.build_evidence(finding))
    base = {"claim": "same", "evidence_ids": ["ev-geometry"],
            "action": "inspect_geometry"}
    try:
        attribute.normalize_model_proposal(
            {"candidates": [dict(base, cause_id="finding-context")]},
            request)
    except attribute.AttributionModelError:
        pass
    else:
        raise AssertionError("reserved cause_id should be rejected")
    nodes = attribute.normalize_model_proposal({"candidates": [
        dict(base, cause_id="b"), dict(base, cause_id="a"),
        dict(base, cause_id="c", claim="other")]}, request)
    assert [node.cause_id for node in nodes] == ["b", "c"], nodes
    circular = {"kind_a": "LINE", "evidence_tags": {"b", "a"}}
    circular["self"] = circular
    for detail in (circular, {"kind_a": b"LINE"}):
        tree = attribute.build_deterministic_tree(
            {"kind": "FOREIGN_NET_SHORT", "detail": detail})
        json.dumps(tree.to_dict())  # 不裸崩即可
    # Round TN（TM 交叉残留）：被完全重复去重跳过的候选
    # cause_id 不登记，后续不同候选复用该 id 不误判重复。
    nodes = attribute.normalize_model_proposal({"candidates": [
        dict(base, cause_id="b"), dict(base, cause_id="a"),
        dict(base, cause_id="a", claim="other")]}, request)
    assert [node.cause_id for node in nodes] == ["b", "a"], nodes


if __name__ == "__main__":
    import traceback

    failures = 0
    for name, function in sorted(globals().items()):
        if name.startswith("test_") and callable(function):
            try:
                function()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    if failures:
        raise SystemExit(1)
