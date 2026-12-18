# GeoTruth 验收表（v1，2026-12-18）

本文是当前提交的验收摘要，不替代各轮技术报告。它把「目标、指标、当前实测、证据文件、状态」放在同一表中，并明确区分：**几何候选数量**（HARD finding）、**已裁决确认短路**（confirmed short）与**测试套件覆盖**。

- 数据基准：`reports/hard8_analysis.json` 与 `reports/hard8_findings.csv`（2026-12-17 七块真实板复扫，`min_spacing=6.0 mil`、`pour_clearance=6.0 mil`）。
- 软件基线：提交 `c415a33`（2026-12-18）。测试执行环境为 CPython 3.12；本机未安装 `pytest`，按仓库约定逐脚本运行纯 Python runner。
- 口径：HARD 是「可复核的几何/间距断言」，不是已确认缺陷；confirmed short 需要逐条人工/可复核裁决，不由 HARD 数量推导。

## 1. 能力验收

| ID | 目标 | 判定指标 | 当前实测值 | 证据文件 | 状态 |
|---|---|---|---|---|---|
| C1 | 检查①：网络名与几何连通一致性 | 干净样本上的误报；变异检出 | 干净样本零发现；删线、克隆标号、平移端点三类真实格式变异均检出（`NET_FLAG_UNATTACHED`、`PIN_UNCONNECTED`、`WIRE_ENDPOINT_NEAR_MISS` 等） | `src/geotruth/check1.py`、`tests/test_check1.py`、`ROADMAP.md` 检查①节（第 25 行） | 已落地（覆盖边界见 docstring） |
| C2 | 检查②：引脚/封装焊盘/参照表三方映射 | 编号集合、功能、极性、不确定性分类 | 基线 R1/D1：0 错误、0 `NO_REFERENCE`；D1 编号与功能互换时 `PIN_FUNCTION_MISMATCH` + `POLARITY_NET_SUSPECT`；焊盘编号集合不一致可检；对称电阻 1↔2 交换不误报 | `CHECK2_REPORT.md`、`src/geotruth/check2.py`、`tests/test_check2.py` | 已落地；仅 2 条策展参照，`NO_REFERENCE` 为 INFO |
| C3 | 检查③：异网间距与短路扫描 | 六层 fixture 的可复核发现、阈值敏感性、变异检出 | 六层 fixture 基线：**68 个元素、64 条发现、64 WARN、0 HARD**（完整包络 POUR keepout 路径）；POUR 切过焊盘中心仍 HARD；默认 `min_spacing=6.0 mil`、`pour_clearance=6.0 mil` 未按结果调节 | `CHECK3_V2_REPORT.md`、`CHECK3_V21_REPORT.md`、`tests/test_sixlayer_v2.py`、`tests/test_pour_semantics.py` | 已落地；POUR 默认 WARN 是显式假设，非「删除告警」 |
| C4 | 检查④：生产包与源工程一致性 | 基线零差、变异材料族检出、容差口径 | 当前真实重新导出包基线零发现；BOM 行删除/重命名、PnP 位移、Gerber Pad 端点平移三族变异均被检出；默认公差 `0.01 mm`；Pad 区块为开线段，只做焊盘中心点级对账 | `CHECK4_REPORT.md`、`src/geotruth/check4.py`、`tests/test_check4.py` | 已落地；边界见报告与 docstring |

## 2. 目标验收用例（T1–T4）

| ID | 目标 / 判据 | 当前实测值 | 证据文件 | 状态 |
|---|---|---|---|---|
| T1 | SHT40 FPC 事故复现：几何短路 + 引脚对调，另加一次盲测 | 几何口径：事故版在默认阈值下 **2 条 HARD**（1 条 `FOREIGN_NET_SHORT`、1 条 `SPACING_VIOLATION`）；修复版 **0 finding**；铜包络口径下仍 **2 条 HARD**。引脚对调未作为坐标几何结论计入检出；盲测未执行 | `T1_REPORT.md`、`tests/fixtures/kicad/sht40-bare-accident.kicad_pcb`、`tests/fixtures/kicad/sht40-mod-fixed.kicad_pcb`、`tests/test_kicad.py` | **部分达成**：几何短路、修复后零发现；引脚对调不计入该路径，盲测未完成，不宣称全项通过 |
| T2 | 好样本集：目标 ≥10 块（单/双/四/六层、拼板），干净板零误报 | 新增 6 块真实开源板已接入 manifest（覆盖 2/4 层；另有既有 LogicPI 六层）；**6 块扫描合计 11,193 个元素、4,547 条发现、1,452 HARD、3,095 WARN**。公开板无编辑器 DRC/铜皮独立真值，因此不把结果写成「0 误报」 | `corpus/manifest.csv`、`T2_REPORT.md`、第 7 行 11,193 元素口径 | **部分达成**：样本数 6/10（另有既有 1 块六层样本）；未取得独立干净 ground truth |
| T3 | 真实板语料全量扫描（七块 `.epru`，含既有 LogicPI 六层主板）；HARD/WARN 分类并产出逐条台账，不以静默清零为通过条件 | **7 块真实 `.epru` 全部扫描完成**：22,457 个几何元素、9,779 条 finding、**raw HARD = 2,775 / dispositioned HARD = 2,775**；WARN 7,004；HARD 已按互斥证据状态分为 `foreign_net_hard` 189、`multi_label_island_review` 2,088、`multi_label_island__pour_outline_review` 498，三列合计 2,775，无空类别。逐 finding CSV 与 JSON 已提交 | `reports/hard8_analysis.json`、`reports/hard8_findings.csv`、`HARD8_REPORT.md`、`ADJUDICATION.md` | **扫描、分类、台账已完成**；未宣称「无几何候选」。2,775 是原始负载，不是已证实短路数，也不是删除、降 WARN 或调阈值的结果 |
| T4 | 注入故障召回：5 类 × ≥5 例，按预注册阈值判定 | 固定注入集 **25/25 = 100.0%**；五类各 5/5，整体 25/25，单类及整体阈值均通过；2026-12-13 v1（22/25）与 v2 属不同注入协议，旧结果保留未覆盖、不做差值比较。本组为合成注入，不是真实事故召回率 | `reports/t4-20261217.json`、`docs/metrics.md` §4、`T4_REPORT.md` §11、`tools/run_t4.py` | **通过**（固定合成集）；不外推为真实缺陷检出率 |

## 3. 检查点指标（2026-12-29 判据）

| 指标 | 当前值 | 说明 |
|---|---:|---|
| 已裁决确认短路（confirmed short） | **0** | 按 `docs/metrics.md` §7 的逐条条件计数：finding id、物理铜层、两个已声明网络、可复现的 keepout/anti-pad/POUR 解释不成立。当前 CSV 无 `confirmed` 字段、无逐条裁决文件；`multi_label_island_review` 与 POUR 未解析标签**不等于**「已确认短路」，也不等于「已否定短路」 |
| raw HARD | **2,775** | 七块板复扫的原始计数。与 `dispositioned_hard` 相同；`HARD/WARN` 标签未被批量降级 |
| 残留 HARD 三类账（互斥主账） | `foreign_net_hard` 189 / 多标签岛 2,088 / 多标签+POUR 未解析 498 | 三列之和等于 raw HARD；`2,586` 为其中「多标签岛」子集复核列，不是第四类 |
| WARN（非上两项） | 7,004 | 全部为 `pour-clearance-assumed`，不参与 HARD 误报分子，也不进入 confirmed 短路 |
| 未分类 HARD | 0 | 每条 HARD 均可读 `disposition`；`unclassified` / 空标签 / 「其余」均为 0 |

需要强调：**0 条 confirmed short 是「没有任何条目进入 confirmed 状态」**，不是「几何上没有短路」或「2,775 条全部误报」。相反，台账保留全部 2,775 条作为未决候选负载。

## 4. 测试与复现

| 项目 | 当前值 |
|---|---|
| 测试脚本 | **17** 个 `tests/test_*.py`（纯 Python runner） |
| 测试函数 | **130** 个 `def test_*` |
| 最近全量结果（2026-12-18） | **17/17 脚本退出码 0；130/130 通过；0 failures**（逐脚本复跑，非仅 smoke） |
| golden 基线 | `tests/test_golden.py`：Demo PCB 12 元素（7 LINE / 1 VIA / 4 PAD）、0 finding，保持不变 |
| 已知边界 | 本机无 `pytest`；文档中的 `python3 -m pytest` 为环境备用命令，当前验收用 `for t in tests/test_*.py; do PYTHONPATH=src python3 "$t"; done` |

## 5. 不在本版本承诺内的内容

- **未把 `2,775 → 0` 当作验收门槛，也不通过调 `min_spacing`、改 `pour_clearance`、改级别或删除 finding 来清零。**
- `T3` 的「7 块板」是实际 corpus 扫描结果；仍不等同于「7 块板全部无几何候选」。
- `T4` 的 100% 是固定合成注入套件上的结果，不是对生产自然分布的召回率承诺。
- `T2` 的「干净」样本只覆盖 6 块公开开源板 + 既有 LogicPI；没有编辑器 DRC/铜皮回读作为外部真值。
