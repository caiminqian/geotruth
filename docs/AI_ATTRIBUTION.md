# AI 归因层：Bohrium 模型接口与验证边界

## 1. 接口与部署

实现位于 `src/geotruth/attribute.py`。模型侧是显式、可选的适配器 `BohriumAttributionModel`；不传 `model` 时，`attribute_finding()` 仍完全使用确定性规则层，不发起任何网络请求。HTML 报告与 CLI 的既有路径不会在后台偷偷调用模型。

- **模型标识**：默认 `deepseek-v4.1-flash-1214`；2026-12-19 已逐个实测玻尔八模型 `qwen4-max`、`kimi-k3.1-pro`、`mimo-v2.6-pro`、`minimax-m3.1-flash`、`step-5`、`glm-5.4`、`hy4`、`deepseek-v4.1-flash-1214`（见第 5 节）。版本由模型 id 固定，网关没有另外暴露可核对的权重版本标签。
- **协议**：OpenAI-compatible `POST /chat/completions`，非流式 JSON；只做一次请求。
- **端点**：显式参数 `base_url` 或环境变量 `BOHRIUM_BASE_URL` / `BOHRIUM_API_BASE` 优先；否则复用 `~/.config/opencode/opencode.json` 中 `provider.bohrium.options.baseURL`。本机该配置当前是 `https://open.bohrium.com/openapi/model-gateway/v1`。若配置不可读，回退到文档化默认值 `https://open.bohrium.com/api/v1`。
- **鉴权**：进程环境 `BOHRIUM_API_KEY` 优先，其次解析 `~/.config/opencode/.env`（也可用 `OPENCODE_ENV_PATH` 指向测试文件）。key 只在进程内存中使用；本仓库不含 key、token、surrogate 或真实 key 的任何副本。
- **请求参数**：`temperature=0.0`、`max_tokens=4000`（默认；`step-5` 在 800 时返回空 message、2000 时无 JSON 对象，4000 才成功，其余七模型 800 即成功，故默认上调）、`stream=false`，并显式发送 Bohrium 认可的 `thinking: {"type": "disabled"}`。响应先按正常 JSON 解析；若模型用 Markdown 代码围栏包裹，则提取围栏内的第一个完整 JSON 对象。

## 2. 硬约束

模型不能改写 finding 的 `level`，也不能把候选变成 shell 命令或静默降级。`normalize_model_proposal()` 对每一次模型响应执行以下全有或全无的校验：

1. 顶层必须是 JSON 对象，`candidates` 必须是非空数组；单个候选必须包含非空 `claim`。
2. 每个候选的 `evidence_ids` 必须是本次 `AttributionRequest` 中真实出现过的 id；一个幻觉 id 就拒绝整份结果，而不是“挑对的用”。
3. `action` 必须严格落在 `Action` 的四个闭集成员：`inspect_geometry`、`verify_net_declaration`、`read_implied_copper`、`escalate_to_human`。未知字符串、`__proto__` 式自由文本或 shell 命令都会被拒绝。
4. 候选原因树仍由本地 `CauseNode`/`AttributionTree` 持有；模型只提供 claim 文本与已校验的 id/action，不提供代码、路径或覆盖字段。
5. 网络错误、HTTP 错误、超时、非法 JSON、空响应、未知 action、未知 id、缺字段任一失败，都会返回 `build_deterministic_tree(finding)` 的完整树。其 `source` 仍是 `deterministic-rule-layer`，调用方可以安全地继续生成报告。

## 3. 自动测试（不联网）

`tests/test_attribute.py` 增加了以下回归用例，全部通过注入的 `opener` 或 mock response，**测试过程中没有任何 live chat request**：

| 测试 | 覆盖内容 |
|---|---|
| `test_bohrium_model_sends_constrained_request_and_parses_code_fenced_json` | URL、Bearer header、模型 id、请求字段、code-fenced JSON 解析 |
| `test_model_candidates_are_added_without_changing_finding_attributes` | 合法候选进入树，且不改 `level` / 原 finding |
| `test_unknown_evidence_id_falls_back_to_deterministic_tree` | 幻觉 evidence id 时整份回退 |
| `test_unknown_closed_enum_action_falls_back_to_deterministic_tree` | 未知 action 时整份回退 |
| `test_transport_failure_falls_back_to_deterministic_tree` | 传输层异常时回退 |
| `test_api_key_can_be_loaded_from_the_opencode_env_file` | `.env` 解析和进程环境优先级 |

回归命令：

```bash
cd /home/hatch/workspace/jlceda-ai-competition/geotruth
PYTHONPATH=src python3 tests/test_attribute.py
for t in tests/test_*.py; do PYTHONPATH=src python3 "$t" || exit 1; done
```

当前全量为 19 个测试脚本、193 个 `def test_*`，全部退出码 0。

## 4. 样本发现（sample findings，5 例；expected vs actual）

以下五个样本用于验证**约束校验器与确定性回退**，不是伪造的模型生成结果；在缺少有效厂商凭据时，它们走的是同一个 `attribute_finding()` 的安全路径。每行「实际 / actual」列是本轮可复核的代码输出。

| # | 样本 / sample finding | 期望 / expected（allowed） | 实际 / actual |
|---|---|---|---|
| 1 | `FOREIGN_NET_SHORT`；LINE 与 PAD；`GND` / `3V3`；`clearance=0.0` | `foreign_net_contact`；只引用 `ev-geometry`、`ev-nets`；`inspect_geometry` | 合法候选通过，树中出现 `vendor-contact`，action 为 `inspect_geometry`；level 保持 `HARD` |
| 2 | `EXPORT` 类未知 kind 或 `FOREIGN_NET_SHORT` 但无几何字段 | 不研发造具体原因；`unmatched_finding_shape`；`escalate_to_human` | 回退确定性树，候选 id 为 `unmatched_finding_shape`，action 为 `escalate_to_human` |
| 3 | `FOREIGN_NET_SHORT`；PAD + POUR；`containment_margin=None`；`pour_outline_unresolved=True` | 允许 `pour_outline_unresolved`，action `read_implied_copper`；仍不得降 WARN | 回退时保留同一候选与动作；`finding.level` 不变 |
| 4 | 多标签铜岛：`co_island=True`、`island_n_labels=2`、`multi_label_island=True` | 允许 `multi_net_copper_island`，action `verify_net_declaration`；标签歧义不是同网证明 | 确定性树中同时保留该候选；动作为闭集成员，未自动合并或删除 finding |
| 5 | `SPACING_VIOLATION`，`clearance=5.9`，`min_spacing=6.0` | `clearance_below_threshold`；不得伪造成零距离接触；`inspect_geometry` | 确定性树输出同一候选，claim 明确写「未发现零距离接触」；level 不变 |

补充说明：样本 1 的「vendor-contact」来自测试中注入的合法模型响应，用于验证 LLM 文本接入；其余行是同一约束器之下的确定性/回退基线。不能把这些表述当作真实厂商运行的 free-text 输出。

## 5. 真实厂商调用记录（2026-12-19，玻尔八模型逐个实测）

opencode 首轮因环境无 `BOHRIUM_API_KEY` 只得到 `401 invalid_api_key`；独立核验时改走已登记的 Bohrium Coding Plan 连接器 surrogate 通道（key 不落盘、不进仓库），端点 `https://open.bohrium.com/openapi/model-gateway/v1/chat/completions`，对八个模型各发同一条样本 finding（`FOREIGN_NET_SHORT`，LINE/PAD，`GND`/`3V3`，`clearance=0.0`，证据 id `ev-geometry`/`ev-nets`/`ev-level`），经 `BohriumAttributionModel.propose()` 的全有或全无校验。原始候选全文见 `reports/bohrium-attr-20261219.json`。结果 **8/8 OK**，全部候选只引用本批 evidence id、action 均在闭集内：

| 模型 | 结果 | 耗时 | 参数 | 候选（cause_id [evidence_ids] action） |
|---|---|---|---|---|
| `qwen4-max` | OK | 7.7s | max_tokens=800 | c1 [ev-geometry,ev-nets] inspect_geometry; c2 [ev-nets] verify_net_declaration; c3 [ev-geometry] read_implied_copper; c4 [ev-level,ev-geometry] escalate_to_human |
| `kimi-k3.1-pro` | OK | 7.9s | max_tokens=800 | c1 [ev-geometry,ev-nets] inspect_geometry; c2 [ev-nets,ev-geometry] verify_net_declaration; c3 [ev-geometry,ev-nets] read_implied_copper |
| `mimo-v2.6-pro` | OK | 7.3s | max_tokens=800 | foreign-net-short-geometry-overlap [ev-geometry,ev-nets] inspect_geometry; foreign-net-short-net-label-mismatch [ev-nets] verify_net_declaration; foreign-net-short-implied-copper [ev-geometry] read_implied_copper; foreign-net-short-hard-level-review [ev-level] escalate_to_human |
| `minimax-m3.1-flash` | OK | 7.3s | max_tokens=800 | cause-projected-contact [ev-geometry] inspect_geometry; cause-net-label-mismatch [ev-nets] verify_net_declaration; cause-implied-copper-connection [ev-geometry,ev-nets] read_implied_copper |
| `step-5` | OK | 29.3s | max_tokens=4000 | geometry_zero_clearance [ev-geometry] inspect_geometry; net_declaration_conflict [ev-nets,ev-geometry] verify_net_declaration; implied_copper_bridge [ev-geometry,ev-nets] read_implied_copper; insufficient_attribution_evidence [ev-geometry,ev-level] escalate_to_human |
| `glm-5.4` | OK | 5.9s | max_tokens=800 | c1 [ev-geometry,ev-nets] inspect_geometry; c2 [ev-nets] verify_net_declaration; c3 [ev-geometry,ev-level] escalate_to_human |
| `hy4` | OK | 7.7s | max_tokens=800 | geometry_clearance_zero [ev-geometry] inspect_geometry; declared_nets_differ [ev-nets] verify_net_declaration; implied_copper_connectivity [ev-nets] read_implied_copper; insufficient_evidence_escalation [ev-geometry,ev-level] escalate_to_human |
| `deepseek-v4.1-flash-1214` | OK | 4.5s | max_tokens=800 | c1 [ev-geometry] inspect_geometry; c2 [ev-nets] verify_net_declaration; c3 [ev-level,ev-geometry] read_implied_copper; c4 [ev-geometry,ev-nets,ev-level] escalate_to_human |

复跑命令（凭据由调用方环境提供，不要把 key 贴进命令行历史或提交到仓库）：

```bash
cd /home/hatch/workspace/jlceda-ai-competition/geotruth
PYTHONPATH=src python3 - <<'EOF'
from types import SimpleNamespace
from geotruth.attribute import (AttributionRequest, BohriumAttributionModel,
                                build_evidence)

finding = SimpleNamespace(
    kind="FOREIGN_NET_SHORT",
    level="HARD",
    detail={"kind_a": "LINE", "kind_b": "PAD",
            "net_a": "GND", "net_b": "3V3", "clearance": 0.0},
)
for name in ["qwen4-max", "kimi-k3.1-pro", "mimo-v2.6-pro",
             "minimax-m3.1-flash", "step-5", "glm-5.4", "hy4",
             "deepseek-v4.1-flash-1214"]:
    model = BohriumAttributionModel(
        model=name,
        base_url="https://open.bohrium.com/openapi/model-gateway/v1")
    request = AttributionRequest(finding.kind, build_evidence(finding))
    print(name, model.propose(request))
EOF
```

命令失败时按 `AttributionModelError` 回退到 `deterministic-rule-layer`，不会中断 `check3` 报告。
