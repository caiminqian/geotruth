# Round NI Report — check4 pour region 面积对账立项探查

Date: 2026-12-26
Baseline HEAD: `e37e0f3`
Commit: `23cbadc` (`fix(check4): scope gerber pour region area reconciliation`)
+ 本报告提交
Scope: NH §4 NI 建议。`src/` 改动仅限 `src/geotruth/check4.py`；no push。
既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked
日志/brief）未触碰、未提交。opencode 首试静默死亡、无编辑，本轮手工完成。

## 1. 先钉映射（fixture 实测 + check3 语料，不猜）

- 基线 fixture：PCB 文档无 `POUR` 记录；`FILL`/`POLY` 只出现在
  FOOTPRINT/SYMBOL 文档（封装/符号描画，layerId 为非铜层、netName
  空），不是板级浇铜。基线 Gerber 无 G36 region。源浇铜数与
  region 数均为 0，零差 schema 逐字一致的前提成立（实测全量 JSON
  与改动前快照逐字相同，sha256 前缀 `2e6a60f3364aa923`）。
- 源侧形态（check3 真实语料钉住）：`POUR` body 含
  netName/layerId/width/path/pourType，path 为多边形列表嵌套格式
  `[[x, y, "L", ..., x, y]]`、单环闭合、单位 mil；无 POURED
  结果层——`POUR` 是铺铜**意图**外框，不是最终铜皮。
- Gerber 侧：G36/G37 region 是导出后的**最终**铜皮。避让挖空、
  热焊盘、孤岛删除都会 legitimately 改变面积/环数，故面积/周长
  差**不可证明生产包错误，不报 finding**——本轮为 scoping/
  disclosure 实现，commit 动词已按此调整为 scope。
- 未钉：真实「含 POUR 的 epcb2 + 其 Gerber 导出」配对语料不存在，
  意图外框与最终 region 的面积差分布、多环频率、Polygon Model
  区段与源 POUR 的逐条对应均未实测；多环挖空/孤岛语义、弧边
  region 面积口径未钉，一律降级计数。

## 2. 改了什么

- `parse_gerber` 捕获 dark region 环集（`GerberRegion`：rings/
  section/arc；D02 起新环、D01/modal 续点）；clear 极性 region
  不入环集、另计 `clear_region_count`（挖空不算浇铜）；
  `region_count` legacy 口径（含 clear）不变，counts/bbox 不变。
  G36 无 G37 收尾标记不可判。
- `load_pcb` 新增 `PcbModel.pours`（`PourSource`）与
  `pour_uncovered_count`：只收 PCB 文档的 POUR，及落在已知铜层
  （或层未知）的 FILL/POLY；只认单环闭合 `L` 多边形（mil→mm），
  多环/CIRCLE/ARC/C 曲线/未闭合计数披露、不猜。
- 逐已映射铜皮层对账（`_match_pour_regions`，只披露不报
  finding）：单环按质心容差 + 面积边界带容差（周长×容差）+
  周长容差（2×顶点数×容差）最大二分匹配，环序/方向无关；
  残余同质心配对记 `area_perimeter_mismatch_count`，其余记单侧
  未匹配；多环、弧边/未闭合、退化、clear region、源 path 不可判、
  未映射层 region、源浇铜层无已映射 Gerber 一律动态计数，
  `pour_comparison` 带 reason 说明意图 vs 最终铜皮口径。
- 零差且零披露时输出 schema 与基线逐字一致：`pour_comparison`、
  coverage/not_covered 动态文案均只在非零时出现。

## 3. 测试

- 翻转 3 条：standalone region（补环集与未匹配披露断言）、
  Polygon Model（改名 counted_and_captured）、注入 90x90 region
  （改名 disclosed_unmatched_no_finding）；Track 区段内 region
  保留 legacy 误读计数并补环集捕获断言。
- 新增 4 条钉住：精确匹配（环向相反）零披露且基线源浇铜为 0、
  同质心面积 25→30mm² 记 mismatch 披露不报 finding、clear
  region 不算浇铜（gerber_region_count=0）、多环 region 降级
  uncovered。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线未改）；
  覆盖审计逐个调用 `test_*` 38/38 全过（NH 时 34 条，本轮翻转
  3 条、新增 4 条）。无回归。

## 4. Caveat 与下一轮 NJ 建议

- Caveat：本轮不产生任何 pour finding——注入任意大 region 只
  披露未匹配。精确匹配静默意味着「意图外框恰等于最终铜皮」与
  「无浇铜」在报告上不可区分（matched_count 只在有披露时出现）。
  FILL/POLY 铜层候选口径未经真实语料验证；源浇铜同层多块同
  质心同面积时身份不可判（面积口径固有盲区，如实保留）。
- NJ 建议：找或构造真实配对语料（含 POUR 的 epcb2 + 同工程
  Gerber 导出，Polygon Model 区段），实测意图外框 vs 最终
  region 的面积差分布与多环/孤岛频率，再定是否以及如何把
  「源有浇铜而 Gerber 整层无 region」这类可证明缺失升级为
  finding；无语料则退而做源 ARC 记录形态探查（NH 遗留）。
