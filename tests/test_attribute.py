"""测试：约束性 finding 归因原型。

这些测试不修改 check3 的 level，也不依赖具体模型；它们验证三件事：
候选与 evidence id 的绑定、动作枚举封闭性，以及不会把几何 finding
偷偷升级成「已确认根因」。使用轻量的 SimpleNamespace 模拟
check3/PourFinding 的最小字段。
"""

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth import attribute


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
    assert "foreign_net_contact" in _cause_ids(tree)
    contact = next(node for node in tree.candidate_leaves()
                   if node.cause_id == "foreign_net_contact")
    assert contact.action is attribute.Action.INSPECT_GEOMETRY
    assert set(contact.evidence_ids) <= {item.evidence_id for item in tree.evidence}
    assert "ev-nets" in contact.evidence_ids
    assert tree.to_dict()["actions"] == ["inspect_geometry"]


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

    assert "foreign_net_contact" in causes
    assert "pour_outline_unresolved" in causes
    assert "multi_net_copper_island" in causes
    assert causes["pour_outline_unresolved"].action is attribute.Action.READ_IMPLIED_COPPER
    assert causes["multi_net_copper_island"].action is attribute.Action.VERIFY_NET_DECLARATION
    assert finding.level == "HARD"
    serialized = tree.to_dict()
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
    ids = [item.evidence_id for item in tree.evidence]
    for node in tree.candidate_leaves():
        assert node.evidence_ids, node.cause_id
        assert set(node.evidence_ids) <= set(ids)


def test_unknown_kind_escalates_instead_of_inventing_a_cause():
    finding = _finding(kind="SOME_NEW_KIND", net_a="A", net_b="B", clearance=0.5)
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.actions() == (attribute.Action.ESCALATE,)
    assert "伪造" in tree.candidate_leaves()[0].claim


def test_missing_supported_fields_escalate_instead_of_unknown_evidence():
    # 曾经的 bug：FOREIGN_NET_SHORT 节点引用 ev-geometry/ev-nets，但只有
    # level、没有几何或网络字段时 build_evidence 不会生成它们，直接抛
    # ValueError。缺证据应降级为“无法定性”，而不是让整条报告构建失败。
    finding = _finding(kind="FOREIGN_NET_SHORT")
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.actions() == (attribute.Action.ESCALATE,)
    assert set(tree.candidate_leaves()[0].evidence_ids) <= {
        item.evidence_id for item in tree.evidence
    }


def test_network_only_failure_does_not_invent_a_geometry_contact():
    finding = _finding(kind="FOREIGN_NET_SHORT", net_a="GND", net_b="3V3")
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.actions() == (attribute.Action.ESCALATE,)


def test_partial_geometry_keeps_the_candidate_but_does_not_claim_nets():
    finding = _finding(kind="FOREIGN_NET_SHORT", clearance=0.0)
    tree = attribute.attribute_finding(finding)
    contact = next(node for node in tree.candidate_leaves()
                   if node.cause_id == "foreign_net_contact")

    assert contact.evidence_ids == ("ev-geometry",)
    assert "FOREIGN_NET_SHORT" in contact.claim
    assert "未附两个已声明网络名" in contact.claim


def test_malformed_detail_value_is_treated_as_empty():
    finding = SimpleNamespace(kind="FOREIGN_NET_SHORT", level="HARD",
                              detail="legacy-non-mapping-detail")
    tree = attribute.attribute_finding(finding)

    assert _cause_ids(tree) == ["unmatched_finding_shape"]
    assert tree.to_dict()["evidence_ids"] == ["ev-level"]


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
    assert "foreign_net_contact" in _cause_ids(tree)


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
