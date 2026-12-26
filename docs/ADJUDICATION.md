# HARD8 残留 HARD 分类台账

> **2026-12-26 更新（Round MY 去重后 15 板铜包络口径；替代 2026-12-20 旧总口径）**：check3 在发射阶段对同一几何 pair 去重（`ea9c803`）后，同一 15 板语料在 LINE 半宽口径下全量复跑：51,776 元素（Round MY 复跑口径；Round OA 元素级精确去重后 live 元素数低于此数，语料不在仓内、未重测，不作 live 元素数引用）、40,225 finding、raw HARD = dispositioned HARD = **23,349**，三类账 `foreign_net_hard` 2,333（10.0%）+ `multi_label_island_review` 19,149 + `multi_label_island__pour_outline_review` 1,867 = 23,349，WARN 16,876（未降级）；异网 clearance 分布 **<4 mil 224 / 4–6 mil 2,109**（4–6 档含 96 条存 3 位小数为 6.0 的记录），阈值仍为 `min_spacing=6.0 mil`，未做分布调参。`foreign_net_hard` 类内 `FOREIGN_NET_SHORT` = **0**（最小 clearance 0.001 mil）；全 finding 的 `FOREIGN_NET_SHORT` 合计为 25,046（HARD 8,170 + WARN 16,876），这 8,170 条 HARD 全部来自多标签岛/POUR 未解析类，不属于 foreign 类。Round MY dedup 合计去掉 751 条重复 HARD（gd32e230 记录四倍重复、bk7258 记录双倍重复）与 316 条重复 WARN。2026-12-20 去重前快照（`reports/corpus15-20261219-copper-envelope.json`：51,776 元素、41,292 finding、raw HARD 24,100、`foreign_net_hard` 2,377、<4 mil 250 / 4–6 mil 2,127、WARN 17,192）保留为历史证据。旧中心线口径（`reports/corpus15-20261219.json`）为 51,776 元素、28,003 finding、raw HARD 10,811，`foreign_net_hard` 501（4.6%）、`FOREIGN_NET_SHORT` 0；两组数字的差来自 LINE 铜包络建模，不是阈值调整，不能当作同一分母下的增减。下文逐条台账为 2026-12-17 七板快照（2,775），保留为历史证据，不再是当前总口径；当前总口径以本更新与 `docs/ACCEPTANCE.md` v3 为准。

- 台账日期：2026-12-18。
- 数据快照：`reports/hard8_analysis.json` 与 `reports/hard8_findings.csv`（2026-12-17 复扫生成，七块真实板，同一份 `min_spacing=6.0 mil` / `pour_clearance=6.0 mil` 口径）。
- 台账用途：把 raw HARD **2,775** 逐条分配到可复核的证据类别；**不新增 HARD→WARN 规则，也不把几何候选升级成「已确认短路」**。
- 与检查点指标的关系：本表的三列是互斥且穷尽的 primary ledger；「确认短路」是另一条必须单独记录的状态，见 [§4](#4-已确认短路0)。

## 1. 计数口径

1. `raw_hard` 来自 `scan_elements(elements, attach_dispositions=False)`；`dispositioned_hard` 是同一 finding 集合经 `annotate_dispositions()` 打标签后的 HARD 计数。`reports/hard8_analysis.json` 中七块板的 `raw_hard == dispositioned_hard`，总计 **2,775**。`tools/hard8_analysis.py` 的 `measure_board()`（L76-L125）先做无标签 pass，再用 `CopperIslandIndex` + `annotate_dispositions()` 跑同一 finding 集合。
2. 行分类沿用 `check3.annotate_dispositions()` 已有的稳定 disposition 词表（`check3.py` L443-L448、L513-L565），不另造第二套标签，也不会把某一类自动改成 WARN：
   - `foreign_net_hard`：没有多标签岛、没有未解析 POUR 外框的 else 分支；名字保持中性，表示“几何/间距上未在别处给出额外允许解释”，不表示已确认短路。
   - `multi_label_island_review`：接触两端属于同一物理铜岛，且岛上至少有两条不同已声明 net。
   - `multi_label_island__pour_outline_review`：同时满足上一条，并有 POUR 外框 containment margin 为 `None` 的零距离接触。
   - `pour_clearance_assumed_warn` 是既有的 POUR 完整包络 keepout WARN 路径；全部 WARN，**不进入本组 2,775 的 HARD 分母**。
3. 统计规则：一条 CSV 行的 `level` 为 `HARD` 时计入对应板行；同一 finding 只计一次，不因 `evidence_tags` 或 `disposition_tag` 的附加字段重复计数。
4. 三列之和与 `raw_hard`、`dispositioned_hard` 均相等；没有 `unclassified`、空标签或「其余」项。校验可用 `reports/hard8_analysis.json` 的 `boards[].dispositioned.dispositions` 与 CSV 的 `level == "HARD"` 过滤逐板复算。

## 2. 分板台账

| board | 元素数 | findings | HARD（raw / dispositioned） | `foreign_net_hard` | `multi_label_island_review` | `multi_label__pour_outline_review` | 三列合计 | 其中 multi-label HARD（复核列） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `cooleasy-pico2.epru` | 1,207 | 421 | 182 / 182 | 43 | 72 | 67 | 182 | 139 |
| `esp32-s3.epru` | 2,325 | 1,401 | 483 / 483 | 34 | 348 | 101 | 483 | 449 |
| `gd32e230.epru` | 1,062 | 788 | 404 / 404 | 40 | 312 | 52 | 404 | 364 |
| `liangshanpai-skystar.epru` | 2,818 | 793 | 131 / 131 | 12 | 82 | 37 | 131 | 119 |
| `liangshanpai.epru` | 3,093 | 969 | 191 / 191 | 13 | 106 | 72 | 191 | 178 |
| `logicpi-fpga-g1.epru` | 11,285 | 5,224 | 1,315 / 1,315 | 41 | 1,126 | 148 | 1,315 | 1,274 |
| `stm32f103c8t6.epru` | 667 | 183 | 69 / 69 | 6 | 42 | 21 | 69 | 63 |
| **合计** | **22,457** | **9,779** | **2,775 / 2,775** | **189** | **2,088** | **498** | **2,775** | **2,586** |

三列合计逐行等于 `raw_hard`；`multi-label HARD` 列是复核辅助列（B+C），不是额外的类别，不能加到三列上。`reports/hard8_analysis.json` 中的 `multi_label_hard` 与本列一致（2,586）；HARD8_REPORT §4 的 `2,586` 多标签 HARD 与此同样。

三列是证据状态，不是级别或「已确认」标记。为不让 `foreign_net_hard` 被误读成“几何接触”，按 `clearance` 再看一刀（不改变上面的互斥分类；以下 189 条是 2026-12-17 七板快照的数，不是 15 板当前总量）：其中 189 条 `foreign_net_hard` 全部为 `clearance > 0`；`multi_label_island_review` 内有 1,333 条零距离接触和 755 条正间距；`multi_label_island__pour_outline_review` 的 498 条均为零距离接触。

对照：同批 WARN 为 **`7,004`**（`pour_clearance_assumed_warn`，即原有的完整包络 POUR keepout 假设路径），不是本残留分母的成员，也没有被降级成 HARD 的记录。

## 3. 列的判定含义

| 列 | 判定条件 | 证据字段 | 它证明什么 / 不证明什么 |
|---|---|---|---|
| `foreign_net_hard` | 未命中多标签岛分支，也没有未解析 POUR 标记 | CSV：`co_island=True` 但 `island_n_labels<2`，或 `co_island=False`；该类的 189 条同时有 `clearance > 0` | 只说明当前 finding 没有拿到「多标签岛」或「POUR 外框未解析」这两项额外证据；**不**表示已确认短路。 |
| `multi_label_island_review` | 同一物理铜岛的两个端点位于岛上至少两条已声明 net | CSV：`co_island=True`、`island_n_labels>=2`、`multi_label_island=True` | 证明的是标签/声明歧义。一个网多标签可能同时含真短路和合法异网铜皮；这份台账不据此合并网，也不据此豁免几何发现。 |
| `multi_label_island__pour_outline_review` | 同时满足上一条，且 `containment_margin is None` 的 POUR/PAD·VIA·LINE 零距离接触 | CSV：三个布尔字段同时为 `True`；`disposition_rule = MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE` | 表示 POUR 的最终 anti-pad / keepout 未被几何模型建模；`None` 是外包络边界结果，不是负间距，更不是「已挖空」。不能据此自动降 WARN。 |
| (WARN，不计) | 完整包络 + keepout 余量 ≥ `pour_clearance` | CSV：`level=WARN`、`tag=pour-clearance-assumed`、`disposition=pour_clearance_assumed_warn` | 这是唯一保留的既有 POUR anti-pad 假设路径；属于 WARN，不进入本 HARD ledger。 |

补充边界：`representation_limit`（采样弧、多边形近似等）不是一个可从 CSV 独立计数的 disposition 字段；它服务的是几何证据质量说明，见 `HARD8_REPORT.md` §7。把某条 finding 因此标为 `representation_limit` 不会把它转出上表，也不会把几何判定翻成 WARN。

### 3.1 与 `metrics.md` §7 残留类别的对照

下面只作交叉核对，不是另一套可相加的分类。两组行重叠且不允许混加；权威的逐条互斥划分仍是 §2 的三列。

| §7 残留类别 | 数量 | 在本台账中的对应与边界 |
|---|---:|---|
| `non_contact_spacing` | 944 | `level == HARD` 且 `clearance > 0`：`foreign_net_hard` 189 + `multi_label_island_review` 中的正间距 755；`multi_label__pour_outline_review` 无正间距样本。 |
| `declaration_ambiguity` | 2,586 | 多标签岛 HARD（`multi_label_island_review` 2,088 + `multi_label__pour_outline_review` 498）。其中 1,333 条仍是零距离接触、755 条为正间距。标签歧义不是同网证明，也不是短路确认。 |
| `pour_intent_unresolved` | 498 | 即 `multi_label__pour_outline_review`：POUR 外框 `containment_margin is None`；全部为零距离、多标签岛 finding。 |
| `unadjudicated_contact` | 1,831 | 所有零距离 HARD（`clearance <= 0`），共 1,831 条：其中 1,333 条只有多标签岛信息、498 条同时有 POUR 未解析。它们都没有达到 confirmed 状态；不能因此把 `unadjudicated_contact` 改成数值 0。 |
| `representation_limit` | 不另设一列 | 本轮 finding CSV 不记录逐条的“采样/近似影响”标记；相关说明见 `HARD8_REPORT.md` §7（采样 ARC、多边形近似等）。这是几何证据能力的边界说明，不把既有 HARD 改写成 WARN，也不把这些行移出 §2 的三列。 |

相互关系：contact/spacing 两刀的分母合计为 2,775；`declaration_ambiguity` 是其上的覆盖，`pour_intent_unresolved` 又是 `declaration_ambiguity` 的子集；`unadjudicated_contact` 与 spacing 刀互斥，不是新增的若干。表中数字只能按各自口径读，不做纵向求和。

## 4. 已确认短路：0

**结论：本轮七块板的 confirmed short（确认短路）数量为 0。** 这不是「没有短路」「HARD 全部误报」或「长时间后可以忽略」的断言，而是「当前没有任何一条 finding 被逐条提升到 confirmed 状态」。

计数方法严格采用 `docs/metrics.md` §7 第 1 条：

1. 先确定候选集：2,775 为 HARD finding 的原始几何/间距负载，不以 `FOREIGN_NET_SHORT` 的命名直接计数。
2. 再检查是否存在逐条裁决记录，要求同时具备：finding id、物理铜层、同一物理位置上两个不同**已声明**网络、以及可复现的 keepout/anti-pad/POUR 解释为何不成立。当前仓库没有这类逐条确认文件；HARD8 CSV 只记录几何与声明证据，没有 `confirmed` 字段。也就是说，`multi_label_island_review` 不是「已确认」，`pour_outline_unresolved_review` 也不是「已确认」；它们描述的是不确定性，不是短路的否定。
3. 在 2,775 条 HARD 中没有 `tag` 值（`reports/hard8_findings.csv` 中 HARD 行 `tag` 全部为空）；只有 7,004 条 WARN 带有 `pour-clearance-assumed`。文件里不存在把某条 HARD 标为 `confirmed-short` 的标签或 note。
4. 唯一的 WARN 路径是完整包络 + keepout 余量门（含六层 fixture 的 64 条）；它是显式 anti-pad 假设，既不是短路确认，也不是对几何候选的删除。
5. 本轮没有编辑器铜皮回读、DRC 结果或人工逐条裁决文件；按上述字段要求，没有任何一条达到 confirmed 状态。台账保留 0 这个计数，同时保留全部 2,775 条作为尚未裁决的候选负载。

如果后续要增加 confirmed short，需要为每条 finding 追加逐条裁决记录，而不是在统计表里按 disposition 类别替换数字。当前的 `0` 不能被解释为「几何短路不存在」；它只表示「没有进入 confirmed 状态的记录」。

## 5. 复核入口 / 证据指针

| 内容 | 位置 |
|---|---|
| 七板 raw/dispositioned 对照（历史） | `reports/hard8_analysis.json`：`boards[].raw_hard`、`boards[].dispositioned_hard`、`boards[].dispositioned.dispositions` |
| 十五板铜包络当前总表 | `reports/corpus15-20261219-copper-envelope.json`：`totals` 与 15 个 `boards[]` 的逐板计数 |
| 逐 finding 分类与判定字段 | `reports/hard8_findings.csv`：`level`、`disposition`、`disposition_rule`、`co_island`、`island_n_labels`、`island_size`、`multi_label_island`、`pour_outline_unresolved`、`containment_margin` |
| 汇总脚本口径 | `tools/hard8_analysis.py`：`measure_board()` L76-L125；`_counts()` L42-L72；CSV 字段定义 L135-L152；`totals` L163-L169 |
| 分类实现 | `src/geotruth/check3.py`：`DISPOSITION_*` 常量 L443-L448；`annotate_dispositions()` L471-L574；`summarize_dispositions()` L577-L621 |
| 物理岛 / evidence tags | `HARD8_REPORT.md` §3.1；`check3.py` 的 `CopperIslandIndex` L332-L407 |
| ARC 几何与样本说明 | `HARD8_REPORT.md` §2（`e1995`、53 点折线） |
| 基线口径 | `docs/metrics.md` §6、§7（HARD=2,775 原始负载，不改写成 0 失败率） |

复核口径（只读）：逐板读取 CSV 后按 `level == "HARD"` 过滤，再按 disposition 分组；七行合计为 189 / 2,088 / 498。不要用带 WARN 的 `dispositions` 计数（它会把 `pour_clearance_assumed_warn` 混进去）。
