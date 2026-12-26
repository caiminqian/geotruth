# Round NM Report — G74/G75 象限模式与多环弧边 region 净面积披露

Date: 2026-12-27
Baseline HEAD: `fe9a1f1`
Commit: `c2dc412` (`fix(check4): G74/G75 quadrant mode and
multi-ring arc region net disclosure`) + 本报告提交
Scope: NL §4 NM 建议主分支（opencode 本轮静默死亡、无改动，
由协调方手写完成）。`src/` 改动仅限 `src/geotruth/check4.py`；
no push。既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md
及 untracked 日志）未触碰、未提交。

## 1. 钉住的口径

- 象限模式：G74/G75 modal 解析，逐弧边钉住（region
  `arc_edges` 新增第 5 元 `single_quadrant`，绘制段新增
  `DrawnTrackSegment.single_quadrant`，非弧段为 None；同行
  G74/G75 对本行弧边生效，一行多码以最后出现者为准）。
  未声明象限模式时保留既有 G75 口径（起点=终点整圆），
  零差基线不变。
- G74 单象限：弧边起点=终点不再按整圆，扫掠超 90° 亦与
  单象限语义矛盾，两者一律不可判降级——region 计
  `arc_or_unclosed_region_count`、bbox 不采样退回弦近似，
  不猜零扫掠几何。G74 扫掠恰 90° 仍可判。G75 起点=终点
  整圆、半圆等既有口径不变。I/J 仍按 NJ 钉住的有符号
  圆心偏移解读；若旧式单象限文件以无符号 I/J 编码，
  端点不在圆上/扫掠超限会使其降级而非误算（安全方向），
  其语料形态未钉、留待后续。
- 走线弧段只钉住象限标记，仍不参与段匹配（源弧走线形态
  未钉，口径不变）；bbox 采样与 region 判定同象限口径。
- 多环弧边 region 净面积/质心（只披露、不进浇铜匹配、
  不报 finding）：仅在可安全判定子集内成立——至少两环
  且含弧边；各环显式闭合、带符号面积/一阶矩可判；环界
  互不接触/相交（间隔须超容差门）、单环不自交/不回折；
  嵌套深度由环界折线近似判定（弧边细分弦高为容差门
  1/20 量级，远小于间隔门，判定不受近似影响，细分超
  上限降级）；环向须与深度奇偶一致（深度偶数环同向、
  奇数环反向），使带符号合成与外减挖空两种解读一致。
  净面积 = Σ (-1)^深度 × |环面积|，一阶矩同号合成，
  质心 = 净一阶矩/净面积，周长为各环周长和。
- 降级不猜：环向与嵌套不一致（嵌套同向、孤岛反向）、
  环界相交/相切、缺 I/J、端点不在圆上、G74 整圆环、
  环未闭合、G36 无 G37、未映射层（只计
  `unmapped_region_count`，不披露净值），一律保留既有
  降级计数。非弧多环 region 口径不变（仍计
  `multi_ring_region_count`）。

## 2. 改了什么

- `parse_gerber` 跟踪 modal G74/G75，穿到 region 弧边、
  绘制段与 bbox 采样三处 NL 曾假设 G75 的弧处理。
- 弧边判定抽出 `_gerber_arc_sweep`（圆心/半径/有符号
  扫掠，含 G74 规则）与 `_gerber_ring_signed_metrics`
  （单环带符号面积/周长/一阶矩），单环
  `_gerber_arc_region_metrics` 改走同一路径、返回值不变。
- 新增 `_gerber_multi_ring_arc_region_metrics`（嵌套深度
  + 环向一致性判定，见 §1）；`_match_pour_regions` 对
  可判多环弧边 region 动态披露
  `multi_ring_arc_region_count`、
  `gerber_multi_ring_arc_region_area_perimeter`（净面积/
  周长和/弧边数/质心/环数）与
  `multi_ring_arc_region_note`，不进匹配、不计 unmatched、
  不加 `arc_pour_matching`；coverage/not_covered 同步
  动态文案。零时不加键（NG–NL 动态披露口径）。
- 零差 schema 逐字一致：基线全量 JSON（sort_keys、
  ensure_ascii=False）sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  与 NL 报告相同（前缀 `2e6a60f3364aa923`），基线无
  region，`pour_comparison` 不出现。

## 3. 测试

- 新增 4 条钉住：G74/G75 region+bbox（G74 起终重合降级
  计数、G75/未声明整圆不变、G74 四分之一可判、半圆
  降级、bbox 与绘制段标记）；模式文件内切换（整圆几何
  G74→G75→G74、region 内逐边切换四段四分之一拼整圆）；
  多环净面积/质心（外圆减偏心挖空净 3π、质心 -1/6，
  环向整体翻转不变，两孤岛、三环嵌套净 6π、直边外框
  减弧边挖空，及披露不进匹配断言）；多环歧义降级
  （嵌套同向、孤岛反向、相交、相切、缺 I/J、环未闭合、
  端点不在圆上、G74 整圆环、G36 无 G37）。
- 既有降级用例注释更新（单环函数不判多环，断言不变）。
- 实跑：`python3 tests/test_check4.py` 23/23 全过（精确
  基线未改）；覆盖审计逐个调用 `test_*` 54/54 全过
  （NL 时 50 条，本轮新增 4 条）。无回归。

## 4. Caveat 与下一轮 NN 建议

- Caveat：多环可判子集要求环向与嵌套深度奇偶一致，
  环向任意的合法多环 region 仍降级（安全优先）；净
  周长为各环周长和（含挖空环界），与单环周长口径
  不同、已在披露文案注明；多环净值不进匹配，源多环
  浇铜 path 仍不可判、无法与之对账；G74 无符号 I/J
  旧式编码形态未钉（只会降级、不会误算）。
- NN 建议：clear 极性弧边 region 精确面积/质心披露
  （复用 NM 环判定与多环子集，挖空量级披露、不进
  浇铜匹配、不报 finding；clear region 目前只计数、
  不入环集，需在解析层保留其环集但与 dark 分开）；
  无把握则退而钉 G74 旧式 I/J 编码的语料形态，或评
  估多环净值进披露匹配的安全性（须先有源多环口径）。
