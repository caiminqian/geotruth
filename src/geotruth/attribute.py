"""Finding 归因（attribution）的受约束原型。

本模块只解释已有 finding，不改变 ``level``。设计上的硬约束：

- 候选原因来自一棵有明确根节点的树，先由确定性规则铺出；
- 每条候选只允许引用本 finding 的 evidence id，不接受「凭空记忆」
  式的证据；
- 建议动作来自封闭枚举，不把模型输出直接变成 shell 命令或静默改分；
- 模型侧是显式的可选适配器（``BohriumAttributionModel``）：只有调用方提供
  model 时才发起请求；模型候选必须引用本次 ``AttributionRequest`` 中出现过的
  evidence id，且 action 必须落在 ``Action`` 封闭枚举内；任何请求、解析或
  校验失败都会回退到确定性规则树，不会改变 finding 的 ``level``。

该模块刻意不把几何 finding 自动写成「已确认缺陷」。``FOREIGN_NET_SHORT``
只说明 XY 投影内接触；真正是否是意外短路还要看 anti-pad、POUR 意图和
成品铜皮。归因结果应作为调查线索展示，而不是覆盖 ``level``。
"""

from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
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


DEFAULT_BOHRIUM_MODEL = "deepseek-v4.1-flash-1214"
DEFAULT_BOHRIUM_BASE_URL = "https://open.bohrium.com/api/v1"


class AttributionModelError(RuntimeError):
    """模型侧响应越过了受约束归因边界，或无法完成一次安全请求。"""


class AttributionModelConfigError(AttributionModelError):
    """缺少模型鉴权或端点配置。"""


# ---------------------------------------------------------------------------
# 候选原因树
# ---------------------------------------------------------------------------


def _read_env_file(path: Path) -> dict[str, str]:
    """读取简单 ``KEY=value`` 文件；没有引用/转义语义。"""
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        else:
            value = value.split(" #", 1)[0].rstrip()
        if key:
            values[key] = value
    return values


def load_bohrium_api_key(
    environ: Mapping[str, str] | None = None,
    env_path: str | os.PathLike[str] | None = None,
) -> str:
    """优先读进程环境；否则读 ``~/.config/opencode/.env``。

    只允许在单次内存中使用返回值，调用方不得把它序列化进报告或测试 fixture。
    """
    source = os.environ if environ is None else environ
    explicit = str(source.get("BOHRIUM_API_KEY", "") or "").strip()
    if explicit:
        return explicit

    if env_path is not None:
        path = Path(env_path)
    else:
        configured = os.environ.get("OPENCODE_ENV_PATH")
        path = Path(configured) if configured else Path.home() / ".config" / "opencode" / ".env"
    try:
        if path.is_file():
            value = _read_env_file(path).get("BOHRIUM_API_KEY", "").strip()
            if value:
                return value
    except OSError:
        pass
    raise AttributionModelConfigError(
        "Bohrium attribution model requires BOHRIUM_API_KEY; set it in the process "
        "environment or in ~/.config/opencode/.env"
    )


def load_bohrium_base_url(
    environ: Mapping[str, str] | None = None,
    config_path: str | os.PathLike[str] | None = None,
) -> str:
    """解析 OpenAI-compatible base URL，允许测试/部署显式覆盖。"""
    source = os.environ if environ is None else environ
    for name in ("BOHRIUM_BASE_URL", "BOHRIUM_API_BASE"):
        value = str(source.get(name, "") or "").strip()
        if value:
            return value.rstrip("/")

    path = (
        Path(config_path)
        if config_path is not None
        else Path.home() / ".config" / "opencode" / "opencode.json"
    )
    try:
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            provider = raw.get("provider", {}).get("bohrium", {})
            value = provider.get("options", {}).get("baseURL")
            if isinstance(value, str) and value:
                return value.rstrip("/")
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return DEFAULT_BOHRIUM_BASE_URL


def _coerce_action(value: Any) -> Action:
    """只接受 ``Action`` 成员（或与之一致的字符串/``value`` 包装）。"""
    if isinstance(value, Action):
        return value
    if isinstance(value, Mapping):
        value = value.get("value", value.get("name"))
    if value is None:
        raise AttributionModelError("candidate action is missing")
    try:
        return Action(str(value).strip())
    except ValueError:
        raise AttributionModelError(f"unknown action {value!r}") from None


def normalize_model_proposal(
    proposal: Mapping[str, Any],
    request: AttributionRequest,
) -> tuple[CauseNode, ...]:
    """把模型 JSON 转成已验证的叶子节点；任何越界引用都拒绝整份结果。"""
    if not isinstance(proposal, Mapping):
        raise ValueError("model proposal must be a mapping")
    raw_candidates = proposal.get("candidates")
    if raw_candidates is None:
        if any(key in proposal for key in ("claim", "cause_id", "evidence_ids")):
            raw_candidates = [proposal]
        else:
            raw_candidates = proposal.get("causes")
    if isinstance(raw_candidates, Mapping):
        raw_candidates = [raw_candidates]
    if raw_candidates is None or (
        isinstance(raw_candidates, (list, tuple)) and not raw_candidates
    ):
        raise AttributionModelError("model returned no candidate causes")
    if not isinstance(raw_candidates, (list, tuple)):
        raise AttributionModelError("model candidates must be a list")

    # 候选数量/文本长度限界（Round TJ）：直接调用本函数的
    # 模型输出形态不受 max_tokens 约束，无界候选/claim 会
    # 原样进报告。超界整份拒绝、回退确定性树。
    if len(raw_candidates) > 64:
        raise AttributionModelError("model returned too many candidates")
    known_ids = {item.evidence_id for item in request.evidence}
    candidates: list[CauseNode] = []
    seen_cause_ids: set[str] = set()
    seen_claims: set[tuple] = set()
    for index, raw in enumerate(raw_candidates):
        if not isinstance(raw, Mapping):
            raise AttributionModelError("model candidate must be a mapping")

        claim = raw.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            raise AttributionModelError("model candidate has no claim text")
        if len(claim) > 4000:
            raise AttributionModelError("model candidate claim is too long")

        raw_ids = raw.get("evidence_ids")
        if raw_ids is None:
            raw_ids = raw.get("evidence")
        if isinstance(raw_ids, str):
            raw_ids = [raw_ids]
        if not isinstance(raw_ids, (list, tuple)) or not raw_ids:
            raise AttributionModelError("model candidate has no evidence ids")

        evidence_ids: list[str] = []
        for item in raw_ids:
            # evidence id 只认字符串原样（Round TJ）：此前
            # str(item) 强制转换，非字符串形态可伪造命中。
            if not isinstance(item, str):
                raise AttributionModelError(
                    "model candidate evidence id must be a string")
            evidence_id = item
            if evidence_id not in known_ids:
                raise AttributionModelError(
                    f"model candidate references unknown evidence {evidence_id!r}"
                )
            if evidence_id not in evidence_ids:
                evidence_ids.append(evidence_id)

        action = _coerce_action(raw.get("action"))
        # falsy 非字符串（0/False/[]）此前被 or 跳过、静默
        # 落到 id/默认 id（Round TK，TJ 交叉残留）：在场即
        # 校验，None/空串才视为未设。
        raw_cause_id = raw.get("cause_id")
        if raw_cause_id is None or raw_cause_id == "":
            raw_cause_id = raw.get("id")
        if raw_cause_id is not None and raw_cause_id != "" \
                and not isinstance(raw_cause_id, str):
            raise AttributionModelError("model candidate cause_id must be a string")
        cause_id = (raw_cause_id or f"model-candidate-{index + 1}").strip()
        if not cause_id or len(cause_id) > 128:
            raise AttributionModelError("model candidate has no cause_id")
        if cause_id == "finding-context":
            # 与根节点 id 碰撞（Round TM）：此前原样接受，
            # 下游按 id 引用时根/叶子歧义。保留名整份拒绝、
            # 回退确定性树。
            raise AttributionModelError(
                "model candidate cause_id is reserved")
        if cause_id in seen_cause_ids:
            # 重复 cause_id 此前原样保留两条同 id 候选，
            # 下游按 id 引用时歧义（Round TJ）。
            raise AttributionModelError(
                f"model candidate duplicates cause_id {cause_id!r}")
        # 完全重复候选（claim+evidence+action 全同、仅 id
        # 不同）此前双记（Round TM）：保留首条、顺序稳定，
        # 不让同一解释在候选表里占两席。cause_id 登记移至
        # 去重判断后（Round TN，TM 交叉残留）：此前被跳过
        # 的重复候选 id 已登记，后续不同候选复用该 id 会
        # 被误判重复整份拒绝。
        claim_key = (claim.strip(), tuple(evidence_ids), action)
        if claim_key in seen_claims:
            continue
        seen_claims.add(claim_key)
        seen_cause_ids.add(cause_id)
        candidates.append(CauseNode(
            cause_id=cause_id,
            claim=claim.strip(),
            evidence_ids=tuple(evidence_ids),
            action=action,
        ))
    return tuple(candidates)


_MODEL_SYSTEM_PROMPT = (
    "你是 PCB 几何 finding 的归因助手。只返回 JSON 对象，不要 Markdown 或解释。"
    "候选原因只能引用用户提供的 evidence_id，不得编造、改写或合并 id；"
    "每条候选必须给出可读的 claim、至少一个本批 evidence id，以及一个闭集动作。"
    "动作只能是：inspect_geometry、verify_net_declaration、read_implied_copper、"
    "escalate_to_human。不要输出 shell 命令，不要建议删除 finding，也不要改变 finding 的 level。"
)

_MODEL_OUTPUT_SCHEMA = {
    "candidates": [{
        "cause_id": "string",
        "claim": "string",
        "evidence_ids": ["one or more ids from the supplied evidence list"],
        "action": (
            "inspect_geometry|verify_net_declaration|"
            "read_implied_copper|escalate_to_human"
        ),
    }],
}


class BohriumAttributionModel:
    """Bohrium OpenAI-compatible chat-completions 适配器。

    默认使用 ``deepseek-v4.1-flash-1214``。``base_url`` 优先使用显式参数或
    ``BOHRIUM_BASE_URL``；否则沿用 opencode 配置里的 provider base，最后回退到
    文档化默认值 ``https://open.bohrium.com/api/v1``。
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = DEFAULT_BOHRIUM_MODEL,
        *,
        timeout: float = 120.0,
        max_tokens: int = 4000,
        opener: Any | None = None,
    ) -> None:
        # 构造参数严格判定（Round TJ）：此前 api_key=123 被
        # str() 强制成 "123" 当密钥、base_url=123 裸抛
        # AttributeError、timeout<=0 照常接受（请求时才在
        # urllib 层炸）、max_tokens="abc" 裸抛 ValueError、
        # True 变 1、负数照常进 payload。现统一包装配置错误。
        key = api_key if api_key is not None else load_bohrium_api_key()
        if not isinstance(key, str) or not key.strip():
            raise AttributionModelConfigError("empty BOHRIUM_API_KEY")
        self._api_key = key.strip()
        if base_url is not None and (
                not isinstance(base_url, str) or not base_url.strip()):
            raise AttributionModelConfigError("invalid base_url")
        self.base_url = (base_url or load_bohrium_base_url()).rstrip("/")
        if model is not None and not isinstance(model, str):
            raise AttributionModelConfigError("invalid model")
        self.model = model or DEFAULT_BOHRIUM_MODEL
        if isinstance(timeout, bool):
            raise AttributionModelConfigError("invalid timeout")
        try:
            timeout_value = float(timeout)
        except (TypeError, ValueError, OverflowError) as exc:
            # None/非法字符串此前裸抛 TypeError/ValueError
            # （Round RR），与非有限/溢出同口径包装配置错误。
            raise AttributionModelConfigError("invalid timeout") from exc
        if not math.isfinite(timeout_value) or timeout_value <= 0:
            raise AttributionModelConfigError("invalid timeout")
        self.timeout = timeout_value
        if isinstance(max_tokens, bool) or not isinstance(
                max_tokens, (int, float)):
            raise AttributionModelConfigError("invalid max_tokens")
        if isinstance(max_tokens, float) and (
                not math.isfinite(max_tokens)
                or not max_tokens.is_integer()):
            raise AttributionModelConfigError("invalid max_tokens")
        if int(max_tokens) <= 0:
            raise AttributionModelConfigError("invalid max_tokens")
        self.max_tokens = int(max_tokens)
        self._opener = opener
        self.tree_source = f"bohrium-model:{self.model}"

    def propose(self, request: AttributionRequest) -> Mapping[str, Any]:
        """发送一次 chat completion，并返回已通过约束校验的候选 JSON。"""
        messages = [
            {"role": "system", "content": _MODEL_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps({
                    "finding_kind": request.finding_kind,
                    "evidence": [item.to_dict() for item in request.evidence],
                    "output_schema": _MODEL_OUTPUT_SCHEMA,
                    "instructions": (
                        "Return only an object that follows output_schema. Use only "
                        "the evidence_id strings listed above. The action enum is "
                        "closed; do not invent commands or supply a new level."
                    ),
                }, ensure_ascii=False),
            },
        ]
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        try:
            response = self._request_json(payload)
        except urllib.error.HTTPError as exc:
            raise AttributionModelError(f"Bohrium request failed with HTTP {exc.code}") from None
        proposal = self._proposal_from_response(response, request)
        candidates = normalize_model_proposal(proposal, request)
        return {
            "source": self.tree_source,
            "candidates": [node.to_dict() for node in candidates],
        }

    def _request_json(self, payload: Mapping[str, Any]) -> Any:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        opener = self._opener or urllib.request.urlopen
        try:
            response = opener(request, timeout=self.timeout)
        except TypeError:
            # 便于测试的 opener 不一定接受 timeout 关键字。
            try:
                response = opener(request)
            except Exception as exc:
                raise AttributionModelError(
                    f"Bohrium request failed: {exc}") from None
        except urllib.error.HTTPError:
            raise
        except Exception as exc:
            # URLError/超时/OSError 此前裸抛（Round TJ）：
            # propose() 只包装 HTTPError，直接调用方拿到
            # 原始网络异常而非统一的 AttributionModelError。
            raise AttributionModelError(
                f"Bohrium request failed: {exc}") from None
        try:
            raw = response.read()
        except AttributeError:
            if hasattr(response, "__enter__"):
                with response as entered:
                    raw = entered.read()
            else:
                raise AttributionModelError("Bohrium response is not readable")
        except Exception as exc:
            raise AttributionModelError(
                f"Bohrium response read failed: {exc}") from None
        if isinstance(raw, str):
            text = raw
        elif isinstance(raw, (bytes, bytearray)):
            text = bytes(raw).decode("utf-8", errors="replace")
        else:
            raise AttributionModelError("Bohrium response is not readable")
        try:
            return json.loads(text)
        except (ValueError, RecursionError):
            # 深嵌套 JSON 此前 RecursionError 裸崩（Round TJ）。
            raise AttributionModelError("Bohrium returned invalid JSON") from None

    @staticmethod
    def _proposal_from_response(data: Any, request: AttributionRequest) -> Mapping[str, Any]:
        if not isinstance(data, Mapping):
            raise AttributionModelError("Bohrium response is not a JSON object")
        choices = data.get("choices")
        if choices:
            if not isinstance(choices, (list, tuple)):
                # choices 为 dict 等形态此前 choices[0] 裸抛
                # KeyError（Round TJ）。
                raise AttributionModelError(
                    "Bohrium response has an invalid choice")
            choice = choices[0]
            if not isinstance(choice, Mapping):
                raise AttributionModelError("Bohrium response has an invalid choice")
            message = choice.get("message")
            if not isinstance(message, Mapping):
                raise AttributionModelError("Bohrium response has no message")
            text = message.get("content")
            if isinstance(text, list):
                parts: list[str] = []
                for part in text:
                    if isinstance(part, str):
                        parts.append(part)
                    elif isinstance(part, Mapping) and isinstance(part.get("text"), str):
                        parts.append(part["text"])
                text = "".join(parts)
            if not isinstance(text, str) or not text.strip():
                if any(key in data for key in ("candidates", "cause_id", "claims")):
                    return data
                raise AttributionModelError("Bohrium response message is empty")
            return _loads_json_or_fenced(text)

        # 有些兼容网关直接返回对象；保留这条路径只用于测试/简单代理平面。
        if any(key in data for key in ("candidates", "cause_id", "claims")):
            return data
        raise AttributionModelError("Bohrium response has no usable message")


def _loads_json_or_fenced(text: str) -> Mapping[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    def _no_duplicate_keys(pairs: list) -> dict:
        # 重复 JSON 键此前静默后值覆盖（Round TJ，与 TH
        # pin_refs 同口径）：模型输出同键两值不可猜，拒绝。
        result: dict = {}
        for key, item in pairs:
            if key in result:
                raise AttributionModelError(
                    "model response contains duplicate JSON keys")
            result[key] = item
        return result

    try:
        value = json.loads(cleaned, object_pairs_hook=_no_duplicate_keys)
    except AttributionModelError:
        raise
    except (ValueError, RecursionError):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise AttributionModelError("model response contains no JSON object") from None
        try:
            value = json.loads(cleaned[start:end + 1],
                               object_pairs_hook=_no_duplicate_keys)
        except AttributionModelError:
            raise
        except (ValueError, RecursionError):
            raise AttributionModelError("model response contains invalid JSON") from None
    if not isinstance(value, Mapping):
        raise AttributionModelError("model response is not a JSON object")
    return value


# ---------------------------------------------------------------------------
# 确定性候选规则与模型回退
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
        """返回可选的归因提示；实现方必须遵守 ``normalize_model_proposal``。"""
        raise NotImplementedError


def _detail(finding: object) -> dict[str, Any]:
    """返回 finding 的 detail；缺失或形状异常时退化为空字典。

    旧版外部调用可能传入 ``None``、字符串或其它非映射的 ``detail``。这种输入
    不能因为 ``dict(...)`` 里的 ``ValueError`` 整条失败；更安全的做法是当作
    “没有附加字段”，并让后续候选规则决定是否仍有足够证据。
    """

    value = getattr(finding, "detail", None)
    if isinstance(finding, Mapping):  # 兼容 JSON/dict 形态
        value = finding.get("detail", finding)
        if not isinstance(value, Mapping):
            # detail 畸形（非映射）时回退顶层字段（Round TJ）：
            # 此前整表几何/网络字段被丢弃、归因降级为无证据
            # 升级，即便顶层字段齐全。
            value = {key: item for key, item in finding.items()
                     if key != "detail"}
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
    return value if isinstance(value, str) else ""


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


def _json_safe(value: Any, _depth: int = 0,
               _seen: frozenset = frozenset()) -> Any:
    """证据数据 JSON 安全化（Round TJ/TM）。

    非有限浮点（NaN/inf）此前原样进 Evidence.data，
    ``to_dict``/请求 payload 序列化出非法 JSON ``NaN``；
    嵌套容器同理递归清洗，非有限数降级 ``None``（未知）。
    Round TM 补齐其余不可序列化形态：set/frozenset 此前
    ``json.dumps`` 裸崩 TypeError、bytes 同崩、自引用容器
    RecursionError——现 set 按 repr 排序成 list（顺序稳定）、
    bytes 按 UTF-8 replace 解码、循环引用与超深嵌套降级
    ``None``、非字符串键转字符串、其余未知类型降级
    ``None``，证据表永远可序列化。
    """
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", "replace")
    if _depth > 32 or id(value) in _seen:
        return None
    seen = _seen | {id(value)}
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item, _depth + 1, seen)
                for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return [_json_safe(item, _depth + 1, seen)
                for item in sorted(value, key=repr)]
    if isinstance(value, list):
        return [_json_safe(item, _depth + 1, seen) for item in value]
    if isinstance(value, tuple):
        return tuple(_json_safe(item, _depth + 1, seen)
                     for item in value)
    return None


def build_evidence(finding: object) -> tuple[Evidence, ...]:
    """从同一条 finding 派生证据；不读取 finding 之外的全局状态。"""

    detail = {key: _json_safe(item) for key, item in _detail(finding).items()}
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
            "level": _json_safe(_field(finding, detail, "level")),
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
    # 整数值浮点（2.0，JSON 往返常见）此前不认、多标签
    # 候选静默丢失；bool 不算计数（Round TJ）。
    island_n_ok = (
        (isinstance(island_n, int) and not isinstance(island_n, bool))
        or (isinstance(island_n, float) and math.isfinite(island_n)
            and island_n.is_integer()))
    if (detail.get("co_island") is True
            and (detail.get("multi_label_island") is True
                 or island_n_ok and island_n >= 2)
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


def attribute_finding(
    finding: object,
    model: AttributionModel | None = None,
) -> AttributionTree:
    """对单条 finding 做归因；未提供 model 时只跑确定性规则层。

    传入 model 时先请求该模型，再用 ``normalize_model_proposal`` 的同一套约束
    校验；只要请求、JSON 或候选结构有任何不合法项，就直接返回规则层树。
    """
    if model is None:
        return build_deterministic_tree(finding)
    return attribute_finding_with_model(finding, model)


def attribute_finding_with_model(
    finding: object,
    model: AttributionModel,
) -> AttributionTree:
    """可选模型候选 + 完整失败回退；不改变 finding 的 level。"""
    deterministic = build_deterministic_tree(finding)
    try:
        request = AttributionRequest(_kind(finding), build_evidence(finding))
        proposal = model.propose(request)
        candidates = normalize_model_proposal(proposal, request)
    except Exception:
        # 瞬时错误、鉴权错误、非 JSON、幻觉 evidence id、未知 action 等一律
        # 回退；归因层不能让一次模型调用打断主检查报告。
        return deterministic
    if not candidates:
        return deterministic

    root = CauseNode(
        "finding-context",
        "下面只是从同一批几何/声明证据派生的候选解释；模型只整理候选文本，"
        "不改变 finding.level，也不把候选当作已确认根因。",
        children=candidates,
    )
    source = getattr(model, "tree_source", None)
    if not isinstance(source, str) or not source:
        source = "external-model-layer"
    return AttributionTree(_kind(finding), root, request.evidence, source=source)
