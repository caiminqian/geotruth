# GeoTruth 验收表（v4，2026-12-28，15 板铜包络口径；Round MY dedup 数字 + 测试/披露口径同步）

本文是当前提交的验收摘要，不替代各轮技术报告。它把「目标、指标、当前实测、证据文件、状态」放在同一表中，并明确区分：**几何候选数量**（HARD finding）、**已裁决确认短路**（confirmed short）与**测试套件覆盖**。

- 数据基准：2026-12-26 Round MY 去重后十五块真实板全量复跑（见 `ROUND_MY_REPORT.md`；LINE 走线按铜包络判定，`min_spacing=6.0 mil`、`pour_clearance=6.0 mil`）。Round MY dedup 去掉 751 条重复 HARD（gd32e230 记录四倍重复、bk7258 记录双倍重复）与 316 条重复 WARN。`reports/corpus15-20261219-copper-envelope.json` 是 2026-12-20 去重前快照（41,292 finding / 24,100 HARD），保留为历史证据。「铜包络」指 LINE 相对判定使用中心线距离减去其 `LINE.width / 2`；`width` 缺失或为 0 仍按零宽度中心线处理。旧中心线口径 `reports/corpus15-20261219.json`（2026-12-19 全量复跑，10,811 HARD / foreign 501 / foreign SHORT 0）保留为对照；两组数字来自不同几何模型，不做差值或缺陷率比较。
- 软件基线：提交 `6887f21`（2026-12-28，Round QX；census 数字仍为 Round MY 去重口径，语料不在仓内、未重测）；测试执行环境为 CPython 3.12。测试环境本机未安装 `pytest`，按仓库约定逐脚本运行纯 Python runner。
- 口径：HARD 是「可复核的几何/间距断言」，不是已确认缺陷；confirmed short 需要逐条人工/可复核裁决，不由 HARD 或 `FOREIGN_NET_SHORT` 的命名推导。

## 1. 能力验收

| ID | 目标 | 判定指标 | 当前实测值 | 证据文件 | 状态 |
|---|---|---|---|---|---|
| C1 | 检查①：网络名与几何连通一致性 | 干净样本上的误报；变异检出 | 干净样本零发现；删线、克隆标号、平移端点三类真实格式变异均检出（`NET_FLAG_UNATTACHED`、`PIN_UNCONNECTED`、`WIRE_ENDPOINT_NEAR_MISS` 等） | `src/geotruth/check1.py`、`tests/test_check1.py`、`ROADMAP.md` 检查①节 | 已落地（覆盖边界见 docstring） |
| C2 | 检查②：引脚/封装焊盘/参照表三方映射 | 编号集合、功能、极性、不确定性分类 | 基线 R1/D1：0 错误、0 `NO_REFERENCE`；D1 编号与功能互换时 `PIN_FUNCTION_MISMATCH` + `POLARITY_NET_SUSPECT`；焊盘编号集合不一致可检；对称电阻 1↔2 交换不误报 | `CHECK2_REPORT.md`、`src/geotruth/check2.py`、`tests/test_check2.py` | 已落地；策展参照 4 条（仓内证据上限），`NO_REFERENCE` 为 INFO |
| C3 | 检查③：异网间距与短路扫描 | 六层 fixture 的可复核发现、阈值敏感性、变异检出；15 板 HARD/短路分带 | 六层 fixture：68 个元素、64 条发现、64 WARN、0 HARD（完整包络 POUR keepout 路径）；POUR 切过焊盘中心仍 HARD。15 板铜包络复跑：23,349 条 HARD，其中 `foreign_net_hard` 2,333；foreign clearance <4 mil 224 条、4–6 mil 2,109 条；foreign 类 `FOREIGN_NET_SHORT` 0 条。默认 `min_spacing=6.0 mil`、`pour_clearance=6.0 mil` 未按结果调节 | `CHECK3_V2_REPORT.md`、`CHECK3_V21_REPORT.md`、`ENVELOPE_REPORT.md`，以及 `tests/test_sixlayer_v2.py`、`tests/test_pour_semantics.py`、`tests/test_check3.py` | 已落地；POUR 默认 WARN 是显式假设；间距分带为报告层，不改变阈值 |
| C4 | 检查④：生产包与源工程一致性 | 基线零差、变异材料族检出、容差口径 | 当前真实重新导出包基线零发现；BOM 行删除/重命名、PnP 位移、Gerber Pad 端点平移三族变异均被检出；默认公差 `0.01 mm`；Pad 区块为开线段，只做焊盘中心点级对账 | `CHECK4_REPORT.md`、`src/geotruth/check4.py`、`tests/test_check4.py` | 已落地；边界见报告与 docstring |

## 2. 目标验收用例（T1–T4）

| ID | 目标 / 判据 | 当前实测值 | 证据文件 | 状态 |
|---|---|---|---|---|
| T1 | SHT40 FPC 事故复现：几何短路 + 引脚对调，另加一次盲测 | 几何口径：事故版在默认阈值下 **2 条 HARD**（1 条 `FOREIGN_NET_SHORT`、1 条 `SPACING_VIOLATION`）；修复版 **0 finding**；铜包络口径下仍 **2 条 HARD**。引脚对调未作为坐标几何结论计入检出；盲测未执行 | `T1_REPORT.md`、`tests/fixtures/kicad/sht40-bare-accident.kicad_pcb`、`tests/fixtures/kicad/sht40-mod-fixed.kicad_pcb`、`tests/test_kicad.py` | **部分达成**：几何短路、修复后零发现；引脚对调不计入该路径，盲测未完成，不宣称全项通过 |
| T2 | 好样本集：目标 ≥10 块（单/双/四/六层、拼板），干净板零误报 | **15 块真实开源板已接入 manifest（2L×6 / 4L×5 / 6L×4）**；铜包络口径全量复跑 51,776 个元素（Round MY 复跑口径；Round OA 元素级精确去重后 live 元素数低于此数，语料不在仓内、未重测，不作 live 元素数引用）、40,225 条发现、23,349 HARD、16,876 WARN。公开板无编辑器 DRC/铜皮独立真值，因此不把结果写成「0 误报」 | `corpus/manifest.csv`、`T2_REPORT.md`、`T2B_REPORT.md`、`reports/corpus15-20261219-copper-envelope.json` | **样本数达成（15/10）**；未取得独立干净 ground truth，零误报不宣称 |
| T3 | 真实板语料全量扫描（十五块 `.epru`，含四块六层板）；HARD/WARN 分类并产出逐板台账，不以静默清零为通过条件 | **15 块真实 `.epru` 全部扫描完成**：51,776 个几何元素（Round MY 复跑口径；Round OA 元素级精确去重后 live 元素数低于此数，语料不在仓内、未重测，不作 live 元素数引用）、40,225 条 finding、**raw HARD = dispositioned HARD = 23,349**；WARN 16,876；HARD 三类账互斥且穷尽：`foreign_net_hard` 2,333、`multi_label_island_review` 19,149、`multi_label_island__pour_outline_review` 1,867，合计 23,349；`unclassified` / 空标签 / 「其余」均为 0 | `reports/corpus15-20261219-copper-envelope.json`、`T2B_REPORT.md`、`docs/ADJUDICATION.md` | **扫描、分类、逐板台账已完成**；未宣称「无几何候选」。23,349 是原始负载，不是已证实短路数，也不是删除、降 WARN 或调阈值的结果 |
| T4 | 注入故障召回：5 类 × ≥5 例，按预注册阈值判定 | 固定注入集 **25/25 = 100.0%**；五类各 5/5，整体 25/25，单类及整体阈值均通过；2026-12-13 v1（22/25）与 v2 属不同注入协议，旧结果保留未覆盖、不做差值比较。本组为合成注入，不是真实事故召回率 | `reports/t4-20261217.json`、`docs/metrics.md` §4、`T4_REPORT.md` §11、`tools/run_t4.py` | **通过**（固定合成集）；不外推为真实缺陷检出率 |

## 3. 检查点指标（2026-12-20 判据）

| 指标 | 当前值 | 说明 |
|---|---:|---|
| 已裁决确认短路（confirmed short） | **0** | 按 `docs/metrics.md` §7 的逐条条件计数；当前台账无逐条 `confirmed` 记录。`multi_label_island_review` 与 POUR 未解析标签**不等于**「已确认短路」，也不等于「已否定短路」 |
| raw HARD | **23,349** | 十五块板铜包络口径全量复跑（Round MY 去重后）的原始计数；与 `dispositioned_hard` 相同；HARD/WARN 标签未被批量降级 |
| 残留 HARD 三类账（互斥主账） | `foreign_net_hard` 2,333 / 多标签岛 19,149 / 多标签+POUR 未解析 1,867 | 三列之和等于 raw HARD 23,349；异网类占 10.0% |
| foreign clearance 分带（报告层） | **<4 mil 224 / 4–6 mil 2,109** | 按 `foreign_net_hard` 的 clearance 分布：4–6 档含 2,013 条 [4.0, 6.0) 与 96 条存 3 位小数恰为 6.0 的记录；分带不进入任何 threshold 判定 |
| `FOREIGN_NET_SHORT`（HARD） | **8,170** | 不是 foreign 类：全部来自多标签岛/POUR 未解析类；异网类 `foreign_net_hard` 自身为 0。全 finding 的 `FOREIGN_NET_SHORT` 合计 25,046（另有 16,876 条 WARN 属 POUR keepout 假设），不能只写「SHORT=0」或只写「8,170」而不交代口径 |
| WARN（非上两项） | 16,876 | 全部为 `pour-clearance-assumed`，不参与 HARD 误报分子，也不进入 confirmed 短路 |
| 未分类 HARD | 0 | 每条 HARD 均可读 `disposition`；`unclassified` / `None` / 空标签 / 「其余」均为 0 |
| 阈值 | `min_spacing=6.0 mil`、`pour_clearance=6.0 mil` | 本轮未按 clearance 分布重新调阈值；两者用于各自职责，不互相替代 |

需要强调：**`foreign_net_hard` 内的 `FOREIGN_NET_SHORT = 0` 只表示异网类（已排除同岛/POUR 归因）没有铜包络接触；不表示整张板没有几何层面的重叠候选。** 全 finding 的 HARD `FOREIGN_NET_SHORT` 8,170 条和 WARN 16,876 条都由 POUR/多标签岛或 keepout 假设解释，不属于 foreign 类；不能用不同分类的计数相减，也不能把它们改写成已确认或已否定短路。

## 4. 测试与复现

| 项目 | 当前值 |
|---|---|
| 测试脚本 | **20** 个 `tests/test_*.py`（纯 Python runner） |
| 测试函数 | **372** 个 `def test_*`（check1 22 / check2 49 / check3 51 / check4 43） |
| 最近结果（2026-12-28，Round QX） | check1 22 / check2 49 / check3 51 / check4 43 逐脚本全绿，coverage audit exit 0；零案例四输出哈希逐字不变 |
| 畸形输入披露 | 四项检查与 placements/report 层逐站点严格校验+计数披露（动态 `malformed_*` 键，非零才出现）；空 body 删除墓碑跳过不计数 |
| golden 基线 | `tests/test_golden.py`：Demo PCB 12 元素（7 LINE / 1 VIA / 4 PAD）、0 finding，保持不变 |
| 已知边界 | 本机无 `pytest`；文档中的 `python3 -m pytest` 为环境备用命令，当前验收用 `for t in tests/test_*.py; do PYTHONPATH=src python3 "$t"; done` |

## 5. 不在本版本承诺内的内容

- **未把「23,349 → 0」当作验收门槛，也不通过调 `min_spacing`、改 `pour_clearance`、改级别或删除 finding 来清零。** 本轮只在报告层新增 clearance 分带；判定阈值仍为 `min_spacing=6.0 mil`。
- `T3` 的「15 块板」是实际 corpus 扫描结果；仍不等同于「15 块板全部无几何候选」。
- `T4` 的 100% 是固定合成注入套件上的结果，不是对生产自然分布的召回率承诺。
- 23,349 与旧口径 10,811 的差额来自 LINE 几何模型变化（去重前为 24,100），不等于新增制造缺陷；本表不把它写成缺陷率增长或下降。
