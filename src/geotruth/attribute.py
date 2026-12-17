"""Finding 归因（attribution）的受约束原型。

本模块只解释已有 finding，不改变 ``level``。设计上的硬约束：

- 候选原因来自一棵有明确根节点的树，先由确定性规则铺出；
- 每条候选只允许引用本 finding 的 evidence id，不接受「凭空记忆」
  式的证据；
- 建议动作来自封闭枚举，不把模型输出直接变成 shell 命令或静默改分。
- 本版本的模型侧不是在线调用：规则层先产出候选和 action；模型接口
  （``AttributionModel``）预留给后续替换，默认不会被调用。

该模块刻意不把几何 finding 自动写成「已确认缺陷」。``FOREIGN_NET_SHORT``
只说明 XY 投影内接触；真正是否是意外短路还要看 anti-pad、POUR 意图和
成品铜皮。归因结果应作为调查线索展示，而不是覆盖 ``level``。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

# ---------------------------------------------------------------------------
# 证据与动作词表
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Evidence:
    """某条 finding 派生出的、可被候选依据引用的证据包。"""

    evidence_id: str
    kind: str
    summary: str
    data: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_id": self.evidence_id,
            "kind": self.kind,
            "summary": self.summary,
            "data": dict(self.data),
        }


class Action(str, Enum):
    """对外建议动作；枚举之外的动作不会下发。"""

    INSPECT_GEOMETRY = "inspect_geometry"
    VERIFY_NET_DECLARATION = "verify_net_declaration"
    READ_IMPLIED_COPPER = "read_implied_copper"
    ESCALATE = "escalate_to_human"


# ---------------------------------------------------------------------------
# 候选原因树
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CauseNode:
    """树中的一个节点。根节点通常承载“禁止越级推断”的说明。

    ``evidence_ids`` 必须是 ``AttributionTree.evidence`` 中已存在的 id。
    只有叶子节点需要 ``action``；中间节点可以用来分层表达 candidate 共同前置
    条件，但本实现只使用一层根 + 叶子。
    """

    cause_id: str
    claim: str
    evidence_ids: tuple[str, ...] = ()
    children: tuple["CauseNode", ...] = ()
    action: Action | None = None

    def is_leaf(self) -> bool:
        return not self.children

    def to_dict(self) -> dict[str, Any]:
        return {
            "cause_id": self.cause_id,
            "claim": self.claim,
            "evidence_ids": list(self.evidence_ids),
            "children": [child.to_dict() for child in self.children],
            "action": self.action.value if self.action is not None else None,
        }


@dataclass(frozen=True)
class AttributionTree:
    """某条 finding 的 candidate-cause tree。

    根节点只是结果容器，不作为「一个可能原因」参与比较。真正的候选是
    ``candidate_leaves()`` 返回的叶子；调用方据此渲染，而不需要重新遍历。
    """

    finding_kind: str
    root: CauseNode
    evidence: tuple[Evidence, ...] = ()
    source: str = "deterministic-rule-layer"

    def candidate_leaves(self) -> tuple[CauseNode, ...]:
        result: list[CauseNode] = []

        def walk(node: CauseNode) -> None:
            if node.children:
                for child in node.children:
                    walk(child)
            elif node is not self.root:
                result.append(node)

        walk(self.root)
        return tuple(result)

    def actions(self) -> tuple[Action, ...]:
        actions = []
        for leaf in self.candidate_leaves():
            if leaf.action is None:
                raise ValueError(f"candidate {leaf.cause_id} has no action")
            if leaf.action not in actions:
                actions.append(leaf.action)
        return tuple(actions)

    def to_dict(self) -> dict[str, Any]:
        evidence = [item.to_dict() for item in self.evidence]
        return {
            "finding_kind": self.finding_kind,
            "source": self.source,
            "root": self.root.to_dict(),
            "candidates": [leaf.to_dict() for leaf in self.candidate_leaves()],
            "evidence": evidence,
            "actions": [action.value for action in self.actions()],
            "evidence_ids": [item.evidence_id for item in self.evidence],
        }


# ---------------------------------------------------------------------------
# 模型调用边界（本实现保持为协议桩，不触网）
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AttributionRequest:
    finding_kind: str
    evidence: tuple[Evidence, ...]


class AttributionModel(Protocol):
    """可选模型侧。未提供时只使用下面的确定性规则层。"""

    def propose(self, request: AttributionRequest) -> Mapping[str, Any]:
        """返回可选的归因提示；当前实现不消费该输出。"""
        raise NotImplementedError


def _detail(finding: object) -> dict[str, Any]:
    """返回 finding 的 detail；缺失或形状异常时退化为空字典。

    旧版外部调用可能传入 ``None``、字符串或其它非映射的 ``detail``。这种输入
    不能因为 ``dict(...)`` 里的 ``ValueError`` 整条失败；更安全的做法是当作
    “没有附加字段”，并让后续候选规则决定是否仍有足够证据。
    """

    value = getattr(finding, "detail", None)
    if value is None and isinstance(finding, Mapping):  # 兼容 JSON/dict 形态
        value = finding.get("detail", finding)
    if isinstance(value, Mapping):
        try:
            return dict(value)
        except (TypeError, ValueError):
            return {}
    return {}


def _kind(finding: object) -> str:
    value = getattr(finding, "kind", None)
    if value is None and isinstance(finding, Mapping):
        value = finding.get("kind")
    return str(value or "")


def _field(finding: object, detail: Mapping[str, Any], name: str):
    """从 finding 顶层或 detail 中取同一语义的字段（顶层优先）。"""

    if isinstance(finding, Mapping):
        value = finding.get(name)
    else:
        value = getattr(finding, name, None)
    if value is not None:
        return value
    return detail.get(name)


# ---------------------------------------------------------------------------
# Evidence 绑定
# ---------------------------------------------------------------------------


_GEOMETRY_ID = "ev-geometry"
_NETS_ID = "ev-nets"
_LEVEL_ID = "ev-level"
_ISLAND_ID = "ev-island"
_POUR_ID = "ev-pour"


def build_evidence(finding: object) -> tuple[Evidence, ...]:
    """从同一条 finding 派生证据；不读取 finding 之外的全局状态。"""

    detail = _detail(finding)
    evidence: list[Evidence] = []

    geometry_fields = {
        "kind_a": detail.get("kind_a"),
        "kind_b": detail.get("kind_b"),
        "primitive_id_a": detail.get("primitive_id_a"),
        "primitive_id_b": detail.get("primitive_id_b"),
        "clearance": detail.get("clearance"),
        "center_a": detail.get("center_a"),
        "center_b": detail.get("center_b"),
    }
    if any(value is not None for value in geometry_fields.values()):
        evidence.append(Evidence(
            _GEOMETRY_ID,
            "xy-projected geometry",
            "XY 投影下的图元类型、ID、净距与近似中心。",
            geometry_fields,
        ))

    if detail.get("net_a") is not None or detail.get("net_b") is not None:
        evidence.append(Evidence(
            _NETS_ID,
            "declared-net labels",
            "发现涉及的声明网络名；标签本身不等于电气连通证明。",
            {"net_a": detail.get("net_a"), "net_b": detail.get("net_b")},
        ))

    evidence.append(Evidence(
        _LEVEL_ID,
        "checker level",
        "检查器给出的 level/tag 及其 evidence tags。",
        {
            "level": _field(finding, detail, "level"),
            "tag": detail.get("tag"),
            "evidence_tags": detail.get("evidence_tags", []),
        },
    ))

    if detail.get("co_island") is not None:
        evidence.append(Evidence(
            _ISLAND_ID,
            "copper-island evidence",
            "两端所属的物理铜岛、标签数与元素数；多标签不等于同网证明。",
            {
                "co_island": detail.get("co_island"),
                "island_n_labels": detail.get("island_n_labels"),
                "island_size": detail.get("island_size"),
            },
        ))

    pour_present = (detail.get("kind_a") == "POUR"
                    or detail.get("kind_b") == "POUR")
    if pour_present or detail.get("pour_id") is not None:
        evidence.append(Evidence(
            _POUR_ID,
            "pour-containment evidence",
            "该接触是否落在 POUR 外框内、边缘余量及 keepout 假设。",
            {
                "pour_id": detail.get("pour_id"),
                "containment_margin": detail.get("containment_margin"),
                "pour_keepout": detail.get("pour_keepout"),
                "pour_outline_unresolved": detail.get("pour_outline_unresolved"),
            },
        ))

    return tuple(evidence)


# ---------------------------------------------------------------------------
# 确定性候选规则
# ---------------------------------------------------------------------------


def _undefined_margin(detail: Mapping[str, Any]) -> bool:
    return "containment_margin" in detail and detail.get("containment_margin") is None


def build_deterministic_tree(finding: object) -> AttributionTree:
    """由可观察字段构造候选树；同一 finding 的输出逐字节稳定。"""

    kind = _kind(finding)
    detail = _detail(finding)
    evidence = build_evidence(finding)
    evidence_ids = {item.evidence_id for item in evidence}

    children: list[CauseNode] = []

    if kind == "FOREIGN_NET_SHORT" and _GEOMETRY_ID in evidence_ids:
        # 网络名字段缺失时只引用几何证据，claim 也不把跨网本身当成几何结果；
        # 两者都缺失则不再硬造“接触”，而是走下面的升级候选。
        if _NETS_ID in evidence_ids:
            child_ids = (_GEOMETRY_ID, _NETS_ID)
            claim = ("不同已声明网络的铜包络在当前层的 XY 投影下接触或重叠；"
                     "这是几何层面的短路候选。anti-pad、POUR 翻空等最终铜皮信息"
                     "不在本几何模型中，因此不能据此断言制造后的失效。")
        else:
            child_ids = (_GEOMETRY_ID,)
            claim = ("检查器将此条 finding 记为 FOREIGN_NET_SHORT，且几何细节显示"
                     "两包络在当前层的 XY 投影下接触或重叠；但未附两个已声明网络名，"
                     "无法独立复核跨网关系。anti-pad、POUR 翻空等最终铜皮信息"
                     "不在本几何模型中，因此不能据此断言制造后的失效。")
        children.append(CauseNode("foreign_net_contact", claim, child_ids,
                                  action=Action.INSPECT_GEOMETRY))
    elif kind == "SPACING_VIOLATION" and _GEOMETRY_ID in evidence_ids:
        child_ids = (_GEOMETRY_ID, _NETS_ID) if _NETS_ID in evidence_ids else (_GEOMETRY_ID,)
        children.append(CauseNode(
            "clearance_below_threshold",
            "两者未发现零距离接触，但净距低于当前最小间距阈值；"
            "这是间距违例，本身不足以断言 X/Y 投影之外的短路。",
            child_ids,
            action=Action.INSPECT_GEOMETRY,
        ))

    if not children:
        # 两类“无候选”都要显式升级而不是产出空树：未知 kind 或已知 kind 但
        # 缺少支撑证据时，都不能生成无证据的具体原因。
        evidence_note = ""
        if kind in ("FOREIGN_NET_SHORT", "SPACING_VIOLATION"):
            evidence_note = ("该 finding 的类别可识别，但缺少可用的几何或网络字段，"
                             "因此没有足够的证据把它变成具体候选。")
        children.append(CauseNode(
            "unmatched_finding_shape",
            "没有可用于该 checker 的确定性归因规则。" + evidence_note +
            "只保留原始 finding 的等级，不替它伪造一个具体原因。",
            tuple(item.evidence_id for item in evidence),
            action=Action.ESCALATE,
        ))

    if _POUR_ID in evidence_ids and (
        detail.get("pour_outline_unresolved") is True
        or ((detail.get("kind_a") == "POUR" or detail.get("kind_b") == "POUR")
            and _undefined_margin(detail))
    ):
        children.append(CauseNode(
            "pour_outline_unresolved",
            "接触涉及 POUR 源多边形，但 POUR 的最终 anti-pad/keepout 未被建模"
            "（containment margin 不可用）。这不支持自动判 WARN，也不等同确认短路。",
            (_POUR_ID,),
            action=Action.READ_IMPLIED_COPPER,
        ))

    island_n = detail.get("island_n_labels")
    if (detail.get("co_island") is True
            and (detail.get("multi_label_island") is True
                 or isinstance(island_n, int) and island_n >= 2)
            and _ISLAND_ID in evidence_ids and _GEOMETRY_ID in evidence_ids):
        children.append(CauseNode(
            "multi_net_copper_island",
            "接触两端位于同一个铜岛，但该岛上有多个已声明网络；这是一条标签/声明"
            "歧义，既不能把它们自动合并，也不能据此取消几何发现。",
            (_ISLAND_ID, _GEOMETRY_ID),
            action=Action.VERIFY_NET_DECLARATION,
        ))

    # 保证每个 candidate 的 id 真正指向本次 Evidence；否则等于把解释挂到了
    # 另一条 finding 上。
    for node in children:
        missing = set(node.evidence_ids) - evidence_ids
        if missing:
            raise ValueError(f"cause {node.cause_id} references unknown evidence: {sorted(missing)}")

    root = CauseNode(
        "finding-context",
        "下面只是从同一批几何/声明证据派生的候选解释；不改变 finding.level，"
        "也不把候选当作已确认根因。",
        children=tuple(children),
    )
    return AttributionTree(_kind(finding), root, evidence)


def attribute_finding(finding: object) -> AttributionTree:
    """对单条 finding 做确定性归因；不调用模型。"""

    return build_deterministic_tree(finding)
