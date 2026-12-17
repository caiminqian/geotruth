# GeoTruth pivot to submission materials — report

- 日期：2026-12-17
- 范围：三个小交付，按顺序完成；全部在当前检出中完成，未改动未登记的语料文件，
  也没有执行 push。
- 原始数据口径：七块板的 HARD8 复扫给出 **raw HARD 2,775**；本报告不会把它
  写成「0」或「误报 0」，也不会用后续的工作把它清掉。

## 1. `docs/ROADMAP.md` 与 `docs/metrics.md`：检查点改判

12-29 检查点原先写成「六层板零误报 / HARD 告警 0 条」。该口径把几何候选
数量、已裁决的短路、生硬的阈值调参混在了一起；对 2,775 条 raw HARD 而言，
「0」要么要求删除/降级大量真实几何断言，要么诱导事后调阈值，后者正好违反
`metrics.md` §7。现在的判据拆成三项：

1. **已裁决的确认短路为 0。** 「确认短路」必须带逐条裁决记录（finding id、
   同一物理铜层、两个不同已声明网络、无可复现的 keepout/anti-pad/POUR 解释），
   不能把 `FOREIGN_NET_SHORT` 标签或 HARD finding 总数直接叫做短路数。
2. **残留 HARD 已全部分类。** 除已确认项外，每条 HARD 都必须进入
   `non_contact_spacing`、`pour_intent_unresolved`、`declaration_ambiguity`、
   `representation_limit`、`unadjudicated_contact` 之一；未裁决项单列，不能
   用「空白」或「0」吞掉。纯 WARN 不混入这份 HARD 残留分母。
3. **T4 注入召回 100%。** 固定套件仍按 §4 的逐类、总体比例判；不是把
   `4/5` 四舍五入，也不能用一次更宽松的额外试验补齐。当前 v2 报告为 25/25，
   但这仍只是固定合成注入集的结果，不是真实事故召回率。

同时在 ROADMAP 中补入当前观测：七块板 raw HARD **2,775**，disposition 后
仍为 2,775。明确写出「此数字不是已确认短路数，也不是失败分母」，并且不允许
为达成 checkpoint 去调 `min_spacing`/`pour_clearance`、改 `HARD/WARN`、
删除 finding 或事后挑阈值。检查点当前**尚未被宣称完成**：本轮没有新的逐条
人审台账，也不把 HARD8 的 2,775 条自动改判为非短路。

## 2. `docs/CORPUS_PLAN.md`：7 → ≥15 的扩张计划

文档给出从当前 7 块（2/4/6 层分别为 4/2/1）到首批 15 块的分层配额：双层
4→6、四层 2→5、六层 1→4。目标是 **至少 15 块真实板**，不是把同一工程的导出
版本、同一 finding 或六层 test fixture 重复计数；30 块只作为后续可选阶段的
精度参考，不在本轮承诺。

主来源路线收敛为 **OSHWHub 公开项目页的逐个原始下载**：先在站点确认发布者、
版本、许可和文件清单，再把原始工程下载到仓库外 scratch；按 `corpus/README.md`
守住「先 SHA-256、再分析、原始文件不进 Git」的规则。文档还列出：
候选入库前的去重/版本规则、不以某块板的 HARD 结果好看与否做挑选，以及失败
候选不进入分母。**本任务没有执行下载或克隆，也没有新增 manifest 行。**

Wilson 表只回答「若未来某个检查达到零 HARD 事件，n 块干净板能给出多强的
上界」；单侧 95% 零事件上界为 `z²/(n+z²)`：

| n | Wilson 上界 | `3/n` 便利近似 |
|---:|---:|---:|
| 7 | 27.88% | 42.86% |
| 15 | 15.28% | 20.00% |
| 30 | 8.27% | 10.00% |

这些数字不是当前 `0/7` 的声明。当前 HARD8 的 raw HARD 2,775 必须继续作为
原始候选负载单独列出；在逐条分类之前，表格不能被用来转述为「现有七块已零
误报」。

## 3. `src/geotruth/attribute.py`：受约束归因原型

新增模块把一条 finding 转成有根的 candidate-cause tree，但不修改 `level`，
也不把几何分类写成「已确认根因」：

- **Evidence id 绑定。** `Evidence` 对象记录几何、声明网络、level/tag、铜岛
  与 POUR 外框容纳等可观察字段；每个 candidate 只能引用本次 tree 的 evidence
  id。测试会主动检查非空且不越界。
- **候选原因。** `FOREIGN_NET_SHORT` 分为「几何接触候选」；
  `SPACING_VIOLATION` 明确标为非接触的间距违例；POUR containment margin
  不可用时单独给出 `pour_outline_unresolved`；多标签铜岛给出
  `multi_net_copper_island`，内容写明「不等于同网，也不自动免除发现」。未知
  kind 走 `unmatched_finding_shape` 并升级，不猜一个新类别。
- **Action 枚举。** `inspect_geometry`、`verify_net_declaration`、
  `read_implied_copper`、`escalate_to_human` 四个封闭值；模块不接受自由文本
  动作，也不把模型输出换成 shell 命令。
- **确定性规则先行。** `attribute_finding()` 是纯规则实现；流程本身没有
  网络调用。`AttributionModel` / `AttributionRequest` 仅作为后续可选适配器的
  协议桩，本轮不消费任何生成文本。模型一旦接入，也只能在同一批 evidence
  约束下补充解释，不应作为层级的权威。

`tests/test_attribute.py` 覆盖：异网接触候选、零距离以外的间距分流、POUR +
多标签铜岛的并列证据、evidence id 越界、未知 kind 的升级分支。直接运行：

```sh
PYTHONPATH=src python3 tests/test_attribute.py
```

结果为 **5 passed**。该环境没有安装 `pytest`，因此用测试文件自带的纯 Python
runner 执行；模块与测试均通过 `py_compile`。

## 4. 没有发生的事 / 仍未解决

- 没有下载 OSHWHub 任何文件，没有运行 Git 克隆，没有修改
  `corpus/manifest.csv`。
- 没有重跑全量 boards 或把 2,775 改成别的数字；本轮没有新增人工裁决台账，
  所以 checkpoint 仍是目标而非已通过。
- 没有引入真实在线模型；`attribute.py` 是可测试的规则层骨架，后续模型桩
  尚未绑定厂商或 prompt。
- `attribute.py` 的证据来自现有 finding 字段；对 `none`/缺字段的旧外部调用
  保持宽容，但仍可能缺少几何细节，因此 UI 显示时应保留「证据不足」状态，
  而不是补造原因。

## 5. 交付清单

- 修改 `docs/ROADMAP.md`（检查点、当前 raw HARD 2,775）
- 修改 `docs/metrics.md`（新增 §7；旧的禁止段改为 §8）
- 新增 `docs/CORPUS_PLAN.md`（7→≥15 分层策略、OSHWHub 路线、Wilson 表）
- 新增 `src/geotruth/attribute.py`（evidence 绑定、candidate 树、动作枚举）
- 新增 `tests/test_attribute.py`（5 个测试，全部通过）
- 本报告 `PIVOT_REPORT.md`
