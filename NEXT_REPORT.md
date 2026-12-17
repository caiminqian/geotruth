# GeoTruth next-round delivery report

- 日期：2026-12-18
- 交付对象：当前检出；三项顺序交付 + 回归测试；未 push。
- 原始数据基准：`reports/hard8_analysis.json`、`reports/hard8_findings.csv`（2026-12-17 七块板复扫，`min_spacing=6.0 mil`、`pour_clearance=6.0 mil`）。

## 1. `docs/ADJUDICATION.md`：残留 HARD 分类台账

新增 `docs/ADJUDICATION.md`，按七块板分别给出 HARD 的互斥分解。它不是把 `FOREIGN_NET_SHORT` 或 WARN 改名，也没有修改任何 `finding.level`：

| 分类 | 七板合计 | 判定依据 |
|---|---:|---|
| `foreign_net_hard` | 189 | 无多标签岛、无未解析 POUR 外框的 else 分支；这些 finding 的 `clearance` 均 > 0，因此全部属于非零间距类。 |
| `multi_label_island_review` | 2,088 | 接触两端同属一个物理铜岛，岛上至少有两条不同已声明 net。 |
| `multi_label_island__pour_outline_review` | 498 | 同时命中多标签岛，并有 `containment_margin is None` 的 POUR 零距离接触。 |
| **合计** | **2,775** | 三列之和逐板等于 `raw_hard` 与 `dispositioned_hard`；没有 `unclassified`。 |

逐板明细、元素数、findings 数、多标签复核列见同一文件；同一批的 `pour_clearance_assumed_warn` WARN 仍为 7,004，不计入这个 HARD 分母。

### confirmed short = 0 的方法

台账把「确认短路」作为独立状态处理，而不是把 `FOREIGN_NET_SHORT`、多标签岛或 POUR 未解析自动当成短路。按 `docs/metrics.md` §7 的定义，只有逐条裁决同时给出 finding id、物理铜层、两个不同已声明网络，以及可复现的 keepout/anti-pad/POUR 解释为何不成立时，才计一条 confirmed short。

实现上的判断：

- HARD8 CSV 没有 `confirmed` 字段；2,775 条 HARD 的 `tag` 全部为空，没有 `confirmed-short` 标签或 note。
- 没有编辑器铜皮回读、DRC 结果或人工逐条裁决附件；`multi_label_island_review` 与 `pour_outline_unresolved_review` 描述的是标签歧义/POUR 外框不确定性，不是已确认短路，也不是「已否定短路」。
- 原有 keepout WARN 路径（完整包络 + keepout 余量）不是确认短路，六层 fixture 的 64 条 WARN 也只是 anti-pad 假设下的 WARN。

因此本轮记 0 条 confirmed short；这不是「没有几何候选」或「所有 HARD 都可忽略」的口径，而是「没有任何条目进入 confirmed 状态」。2,775 条仍全部保留为候选负载。

## 2. `attribute.py`：缺字段 ValueError 硬化

修复前的问题有两层：

1. `FOREIGN_NET_SHORT` / `SPACING_VIOLATION` 的候选节点无条件引用 `ev-geometry`、`ev-nets`；当 finding 只有 `kind` / `level` 时，`build_evidence()` 不会生成这两项，`build_deterministic_tree()` 的最后一致性检查抛出 `ValueError: cause ... references unknown evidence: [...]`。
2. `detail` 为字符串等非映射时，`dict(value or {})` 也可能抛 `ValueError`（例如 `dictionary update sequence element #0 has length 1`）。

本次加固后的语义：

- `_detail()` 遇到 `None`、非映射的 `detail` 或不可转换的内容时返回 `{}`；不把畸形字段扩散成整份报告的构建失败。
- Candidate 只引用本次 `Evidence` 中真实存在的 id。几何证据齐全但缺网名时，`foreign_net_contact` 仍可保留（claim 明确“未附两个已声明网络名”），不再断言“不同已声明网络”；几何证据也不存在时不编一个接触 claim。
- `multi_net_copper_island` 与 `pour_outline_unresolved` 同样有前置证据检查；缺证据时退回 `unmatched_finding_shape` + `escalate_to_human`，不伪造具体原因。`action` 仍严格限定在既有四个封闭值内。
- 顶层 `level` 与 `detail.level` 的读取口径保持“顶层优先”，JSON/dict 形态与 `SimpleNamespace` 形态保持一致；修复没有改变 `level` 或 disposition。

新增回归测试：`tests/test_attribute.py` 从 5 个扩展到 10 个，覆盖空 detail、network-only、partial geometry、`detail="legacy-non-mapping-detail"`、mapping finding 的顶层 `level` 优先级等情况。旧有 5 个测试仍全部通过。

## 3. HTML 报告：表格行展示归因候选 / 证据 / 动作

`src/geotruth/report_html.py` 新增第七列 `归因候选 · 证据 ID · 动作`，每条 finding 行内显示属性模块生成的候选节点：

- 候选 cause id 与中文 claim；
- 该候选实际引用的 evidence id（如 `ev-geometry, ev-nets`、`ev-island`、`ev-pour`）；
- 该候选封闭动作值（`inspect_geometry`、`verify_net_declaration`、`read_implied_copper`、`escalate_to_human`）。

实现上只调用 `attribute.attribute_finding(finding)` 做只读解释，不修改行级别，也不把模型文本或 shell 命令带入报告；HTML 转义沿用现有 `_esc()`。缺失 detail / 非映射 detail 时由 attribution 的 fallback 产出 `unmatched_finding_shape` + `escalate_to_human`，HTML 本身仍可渲染；样板中的 `class="attrib"` 是 presentation 容器，不是新的结构性 finding。表格下方也加了一行说明：归因列不改变 finding 级别，`escalate_to_human` 不等于「已确认根因」。

随报告结构变化，重新生成了 `reports/sample-demo.html` 与 `reports/sample-sixlayer.html`；两份还是由同一 `generate_report()` 路径生成，确定性测试继续保证同一路径逐字节一致。

## 4. 测试结果

本环境未安装 `pytest`，因此按仓库既有约定逐个运行每个 `tests/test_*.py` 的纯 Python runner。结果：

- 17 个测试模块全部通过（`test_attribute.py` 10/10、`test_report_html.py` 19/19）。
- 仓库共有 130 个 `test_*` 函数；本轮复跑全部通过，失败 0。
- `test_committed_samples_reproducible` 通过意味着两份重新生成的样板与当前代码输出逐字节一致。
- `report_html` 的 HTML 结构校验继续检查标签配平、单 `<html>/<style>/<script>`、无外部资源；新增列没有引入新外部依赖或资源标记。

## 5. 范围与边界

本次未改动 corpus、manifest、阈值、检查规则，也没有重新跑更换参数的 HARD 口径。没有下载 OSHWHub 文件，没有新增 confirmed/未确认的人工裁决，也没有执行 push。上述 `0` 来自「没有 confirmed-cutoff 记录」，不是为了让 checkpoint 通过而压低或删除任何 finding。
