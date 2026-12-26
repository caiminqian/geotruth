# Round NK Report — 弧边浇铜精确面积/周长探针（只披露）

Date: 2026-12-26
Baseline HEAD: `def83e2`
Commit: `4ccbe92` (`fix(check4): scope exact arc-edge pour area/perimeter disclosure`)
+ 本报告提交
Scope: NJ §4 NK 建议 fallback 分支。`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志/brief）
未触碰、未提交。opencode 静默死亡、无编辑，本轮手工完成。

## 1. 钉住的口径

- 源侧：单环显式闭合轮廓，边仅直线点对/`L` 点对与
  `ARC`/`CARC 有符号扫掠角(度, 逆时针为正) endX endY`
  （前一点为起点，mil，NJ 钉住形态）。半径由弦+扫掠导出
  `r = chord/(2 sin(|θ|/2))`；面积 = 弦多边形 shoelace 加
  每弧段圆弧段修正 `(r²/2)(θ−sinθ)`（θ 有符号弧度）；
  周长弧边取 `r|θ|`。整圆须两段半圆等形式给出。
- Gerber 侧：单环 dark region 的 G02/G03 弧边在解析层钉住
  (环序号, 边序号, I/J 圆心偏移, 方向)，圆心 = 起点 + I/J；
  同一圆弧段修正公式，G03 扫掠为正、G02 为负。弧边
  起点=终点按整圆 `θ=±2π`（与 NE bbox 采样同口径，
  G74/G75 未解析）。G36 无 G37 收尾另加 `unclosed` 显式
  标记（原借 `arc=True` 降级口径保留）。
- 降级不猜：零弦、扫掠为 0、`|扫掠|>=360°`、缺 I/J、
  半径为零、端点不在圆上（超容差）、扫掠为零歧义、多环、
  未闭合、其他曲线、退化面积，一律保留既有计数。

## 2. 改了什么

- `load_pcb` 新增 `PcbModel.arc_pour_probes`（`ArcPourProbe`）：
  可精确计算的单环弧边源浇铜面积/周长/弧段数。宿主仍计入
  `pour_uncovered_count` 与 `source_arc_segment_count`、
  不进 `pours` 匹配，计数口径逐字不变。
- `GerberRegion` 新增 `arc_edges` 与 `unclosed`；
  `_gerber_arc_region_metrics` 计算单环弧边 region 精确
  面积/周长。`arc_or_unclosed_region_count` 口径不变。
- 动态披露（NG/NH/NI/NJ 同口径，零时不加键）：
  `pour_comparison` 新增 `source_arc_pour_area_perimeter` /
  `gerber_arc_region_area_perimeter`（逐块 area_mm2/
  perimeter_mm/arc_segment_count，6 位小数）与
  `arc_area_perimeter_note`；coverage/not_covered 同步动态
  文案。只披露：不产生 finding、不参与匹配判定。
- 零差 schema 逐字一致：基线全量 JSON sha256
  `2e6a60f3364aa923…` 与改动前快照相同（基线无弧边浇铜/
  region，`pour_comparison` 不出现）。

## 3. 测试

- 扩展 2 条：NJ 源弧段披露补精确面积/周长断言（四分之一
  圆盘解析值）；NJ 端到端补 pour_comparison 探针与
  coverage/not_covered 动态文案断言。
- 新增 5 条钉住：源半圆 CW/CCW 同值、四分之一圆盘、双半圆
  整圆解析值；源退化降级（360°/零弦/零扫掠/多环/未闭合/
  C 曲线）；Gerber G02/G03 半圆、四分之一、整圆解析值；
  Gerber 降级（缺 I/J、端点不在圆上、无 G37）；同层双侧
  探针只披露、matched=0、既有计数不变、无弧边 notes 为 None。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线
  未改）；覆盖审计逐个调用 `test_*` 47/47 全过（NJ 时 42
  条，本轮扩展 2 条、新增 5 条）。无回归。

## 4. Caveat 与下一轮 NL 建议

- Caveat：弧边浇铜/region 仍不对账——精确面积/周长只披露，
  同层同面积弧边块与源块不判匹配，注入任意弧边 region 只
  披露不报 finding。原因是弧边环质心口径未定：现有匹配以
  质心容差为身份键，弦多边形质心对弧边环系统性偏移，
  未定口径前纳入匹配会误判身份。未映射层弧边 region 不计
  探针（只计 unmapped 计数）；G74 单象限弧起点=终点会被
  按整圆计（与 bbox 同口径，待 G74/G75 解析后区分）。
- NL 建议：定弧边环精确质心口径（圆弧段质心修正公式：
  弦多边形一阶矩加每弧段扇形/弓形一阶矩，解析案例钉住
  半圆/四分之一/整圆/CW 符号），质心与本轮面积/周长齐备
  后把单环弧边源浇铜与弧边 region 纳入既有逐层匹配
  （仍只披露 mismatch、不报 finding，意图 vs 最终铜皮
  口径不变）；无把握则退而解析 G74/G75 并钉多环弧边
  region 的净面积口径。
