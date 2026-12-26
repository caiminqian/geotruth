# Round NN Report — clear 极性弧边 region 精确面积/质心披露

Date: 2026-12-26
Baseline HEAD: `d191e15`
Commit: `4cc02a4` (`fix(check4): clear-polarity arc-region exact area/centroid disclosure`)
+ 本报告提交
Scope: NM §4 NN 建议主分支；`src/` 改动仅限 `src/geotruth/check4.py`；
no push。既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md
及 untracked 日志）未触碰、未提交。

## 1. 钉住的口径

- 解析层：clear 极性（`%LPC%`）G36/G37 region 环集与 dark 分开保留在
  `GerberLayer.clear_regions`；dark `regions`、clear_region_count、
  clear_primitive_count 口径不变。
- 可判 clear 弧边 region（复用 NM 单环与多环安全子集）：单环精确
  面积/周长/质心；多环仅在嵌套深度与环向奇偶一致、环界不相交/相切、
  不含退化、闭合且弧边可判时给净面积/质心/周长和。
- 只披露：仅进 `pour_comparison` 动态披露，新键只在非零时出现
  （`clear_arc_region_count`、`clear_multi_ring_arc_region_count`、
  `gerber_clear_arc_region_area_perimeter`、
  `gerber_clear_multi_ring_arc_region_area_perimeter`、
  `clear_arc_region_note`）；不进浇铜匹配、不计 unmatched、不报 finding。
  coverage/not_covered 仅在非零时同步动态文案。
- 降级不猜：缺 I/J、端点不在圆上、G74 整圆环、未闭合（G36 无 G37）、
  未映射层、嵌套/环向不可判、退化面积一律不披露，保留既有
  `clear_region_count` 降级计数。
- dark region 行为、计数与匹配口径不变。

## 2. 改了什么

- `parse_gerber`：新增 clear region 环/弧边捕获（独立变量与
  `clear_regions` 字段，含 EOF 未闭合标记）。
- `_match_pour_regions`：对已映射层 `layers` 的 `clear_regions` 计算
  单环/可判多环精确指标并仅动态披露；不进入 gerber_metrics 匹配。
- 零差 schema 逐字一致：基线全量 JSON（sort_keys、ensure_ascii=False）
  sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  （前缀 `2e6a60f3364aa923`，与 NM 相同）。

## 3. 测试

- `tests/test_check4.py` 未改：`python3 tests/test_check4.py` ->
  23 check4 tests passed。
- `tests/test_check4_coverage_audit.py` 新增 4 条（clear 单环披露且
  不进匹配/unmatched；clear 多环净面积披露；clear 歧义/未闭合/未映射
  降级不披露；mixed dark+clear 下 dark 匹配与计数不变）；逐个直接调用
  `test_*` -> 58 coverage audit tests passed（原 54 + 4）。

## 4. 下一轮提案

NO proposal（无）。
