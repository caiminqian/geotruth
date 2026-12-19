# 归因层实施报告（2026-12-19）

## 结论

1. `docs/ACCEPTANCE.md`、`README.md`、`docs/ADJUDICATION.md` 与 `docs/CORPUS_PLAN.md` 已切换到 15 板口径：15 块（2L×6 / 4L×5 / 6L×4），`raw HARD = dispositioned HARD = 10,811`，`foreign_net_hard = 501`（4.6%），`confirmed short = 0`。逐板总量见 `reports/corpus15-20261219.json`；七板逐 finding CSV 继续作为历史明细。
2. `src/geotruth/attribute.py` 新增可选的 `BohriumAttributionModel` 与显式模型入口 `attribute_finding(finding, model=...)` / `attribute_finding_with_model(...)`。模型默认不启用；本地规则层、HTML 报告和测试行为保持不变。
3. 模型候选采用“全有或全无”的约束：只接受本次证据包中的 id，action 只能来自 `Action` 闭集；HTTP、JSON、schema、证据 id、action 任一不合法都回退 `deterministic-rule-layer`。模型不能修改 `finding.level` 或发出 shell 命令。
4. 单元测试全部通过：17 个脚本、136 个测试函数，全部以注入/mock 的 HTTP opener 运行，没有测试联网调用。`tests/test_attribute.py` 覆盖请求结构、合法候选、幻觉 id、未知 action、传输失败、`.env` key 读取和 code-fenced JSON。
5. 实时厂商抽样：opencode 首轮因环境无 `BOHRIUM_API_KEY` 只得到 `401 invalid_api_key`；独立核验时改走已登记的 Bohrium Coding Plan 连接器 surrogate 通道，对玻尔八模型（`qwen4-max`/`kimi-k3.1-pro`/`mimo-v2.6-pro`/`minimax-m3.1-flash`/`step-5`/`glm-5.4`/`hy4`/`deepseek-v4.1-flash-1214`）各发同一条样本 finding，**8/8 通过约束校验**（候选只引用本批 evidence id、action 在闭集内），全文见 `reports/bohrium-attr-20261219.json` 与 `docs/AI_ATTRIBUTION.md` 第 5 节。`step-5` 须 `max_tokens=4000`（800 空 message、2000 无 JSON），适配器默认已由 1200 上调至 4000。

## 实施内容

### 1. 文档口径同步

- `README.md`：当前摘要标题改为 2026-12-19 的 15 板口径；10,811 / 501（4.6%）和 17,192 WARN 按现有数据更新。
- `docs/ACCEPTANCE.md`：T2/T3 改为 15 块、51,776 元素、28,003 finding、10,811 HARD、17,192 WARN；三类 HARD 账本更新为 501 / 8,606 / 1,704；未分类和 confirmed 口径保持。
- `docs/ADJUDICATION.md`：在文首加入 15-board 头条，并保留 `reports/hard8_analysis.json` / `reports/hard8_findings.csv` 的七板逐条台账，避免把历史逐条数据伪装成新的 15 板明细。
- `docs/CORPUS_PLAN.md`：增加“当前 15 块 / 分层 6/5/4、新增 8 块已有基线”的状态说明；保留原有 7→15 扩张决策和验收前置条件。
- 同步测试计数与执行日期：17 个测试脚本、136 个测试函数；全部 0 failures。

### 2. 模型适配器

- `BOHRIUM_API_KEY` 从进程环境或 `~/.config/opencode/.env` 读取，不写回文件；仓库内不存 key。
- base URL 解析顺序：构造参数 → `BOHRIUM_BASE_URL` / `BOHRIUM_API_BASE` → `opencode.json` 的 `providers.bohrium.options.baseURL` → `https://open.bohrium.com/api/v1`。
- 请求体只包含模型、system/user messages、`temperature`、`max_tokens`、`stream` 和 Bohrium 的 `thinking` 关闭标记；没有使用 stream 也没有保存原始响应。
- `propose()` 返回规范化后的 `{source, candidates}`；`attribute_finding_with_model()` 用 `normalize_model_proposal()` 再校验并构建根节点。非法结果抛错或被捕获后，立即返回现有确定性树。
- `source` 字段用于区分 `bohrium-model:<model>` 与 `deterministic-rule-layer`；这是观测标记，不是 confidence 或 confirmed 状态。

### 3. 测试

新增六个回归测试：

- `test_bohrium_model_sends_constrained_request_and_parses_code_fenced_json`
- `test_model_candidates_are_added_without_changing_finding_attributes`
- `test_unknown_evidence_id_falls_back_to_deterministic_tree`
- `test_unknown_closed_enum_action_falls_back_to_deterministic_tree`
- `test_transport_failure_falls_back_to_deterministic_tree`
- `test_api_key_can_be_loaded_from_the_opencode_env_file`

执行命令：

```bash
cd /home/hatch/workspace/jlceda-ai-competition/geotruth
PYTHONPATH=src python3 tests/test_attribute.py
for t in tests/test_*.py; do PYTHONPATH=src python3 "$t" || exit 1; done
```

实测结果：17/17 脚本退出码 0；136/136 个 `def test_*` 通过；测试中使用的 opener 为本地假对象，未发往 `open.bohrium.com`。

## 实时调用边界

真实模型输出已取得并落盘（见上第 5 点），未把确定性测试结果冒充成模型生成结果。每个模型只测了一条样本 finding；五例样本表（`docs/AI_ATTRIBUTION.md` 第 4 节）仍是约束校验器与确定性回退的基线。key 只经连接器 surrogate 通道使用，未写入仓库。
