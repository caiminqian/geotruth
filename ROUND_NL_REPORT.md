# Round NL Report — 弧边环精确质心与浇铜披露匹配

Date: 2026-12-26
Baseline HEAD: `4972d5d`
Commit: `b7d61f6` (`fix(check4): exact arc-edge centroid and pour disclosure matching`)
+ 本报告提交
Scope: NK §4 NL 建议主分支。`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. 钉住的口径

- 精确质心（双侧同公式 `_arc_segment_correction`）：弦多边形
  shoelace/一阶矩加每弧边圆弧段修正。圆弧段有符号面积
  `(r²/2)(θ−sinθ)`；一阶矩 = 扇形矩 `(r²/3)(dy,−dx)` 减圆心
  三角形矩 `(r²/2)sinθ·(u0+u1)/3`，再加面积乘圆心平移项
  （θ 有符号扫掠，逆时针为正；CW 环面积/矩同翻号、质心不
  变）。源侧圆心由弦+扫掠导出：弦中点沿弦左法向偏移
  `(chord/2)cot(θ/2)`；Gerber 侧圆心 = 起点 + I/J，G03 扫掠
  为正、G02 为负，起点=终点按整圆 `θ=±2π`、质心即圆心
  （G74/G75 未解析，同 NK/bbox 口径）。
- 解析钉住：半圆质心距圆心 `4r/(3π)`（CCW/CW、G03/G02 符号
  翻转）、四分之一圆盘 `(4r/(3π), 4r/(3π))`、整圆质心即圆
  心、直边+弧边混合（方块+半圆帽一阶矩合成）。
- 降级不猜：零弦、扫掠为 0、`|扫掠|>=360°`、缺 I/J、半径
  为零、端点不在圆上（超容差）、扫掠为零歧义、多环、未闭
  合、其他曲线、退化面积、未映射层，一律保留降级计数
  （`source_pour_uncovered_count` / `arc_or_unclosed_region_count`
  / `source_pours_without_mapped_layer_count`），不进匹配。

## 2. 改了什么

- `ArcPourProbe` 与 `_gerber_arc_region_metrics` 新增精确质心
  与边数；可判单环弧边源浇铜不再计 `pour_uncovered_count`，
  可判弧边 Gerber region 不再计 `arc_or_unclosed_region_count`
  （`source_arc_segment_count` 弧段级计数口径不变）。
- 逐层浇铜披露匹配纳入单环弧边源浇铜与弧边 Gerber region
  （含与多边形条目跨型匹配），同既有口径：质心容差 + 面积/
  周长边界带容差（弧边条目周长容差顶点数取边数）最大二分
  匹配；残余同质心配对为 mismatch，配不上为单侧 unmatched。
  仍只披露、不报 finding（意图 vs 最终铜皮口径不变）。
- 动态披露（NG–NK 同口径，零时不加键）：探针列表新增
  `centroid_x_mm`/`centroid_y_mm`；新增 `arc_pour_matching`
  （弧参与的 matched/mismatch/unmatched 双侧计数 +
  `mismatch_deltas`：面积/周长差 Gerber−源、质心距、双侧
  arc 标记），弧边参与匹配时出现（含精确匹配）；coverage/
  not_covered 同步动态文案。
- 零差 schema 逐字一致：基线全量 JSON（sort_keys、
  ensure_ascii=False）sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  与改动前快照相同（基线无弧边浇铜/region，
  `pour_comparison` 不出现）。

## 3. 测试

- 翻转/扩展 4 条：NJ 源弧段披露（uncovered→without_mapped
  降级、质心断言）、NJ 端到端（unmatched + arc_pour_matching
  + 文案）、NK 披露专用→披露匹配计数、Gerber 降级补多环
  弧边 region；NK 精确面积/周长用例适配新返回值。
- 新增 3 条钉住：源质心（半圆 CW/CCW、四分之一、整圆、混
  合直边+弧边）；Gerber 质心（G02/G03 半圆、四分之一、偏
  移圆心整圆、混合）；同几何弧边双侧精确匹配 + 同质心超差
  mismatch 差值披露。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线
  未改）；覆盖审计逐个调用 `test_*` 50/50 全过（NK 时 47
  条，本轮新增 3 条）。无回归。

## 4. Caveat 与下一轮 NM 建议

- Caveat：G74 单象限弧起点=终点仍按整圆计（与 bbox 同口
  径，待 G74/G75 解析后区分）；多环弧边 region 净面积/质心
  语义未定、仍降级；clear 极性弧边 region 不入列（只计
  clear 计数）；弧边精确匹配也强制披露 `arc_pour_matching`
  （与多边形精确匹配静默不同，为暴露 matched 计数）。
- NM 建议：解析 G74/G75 象限模式并区分单象限弧（起点=终点
  不再按整圆、扫掠限单象限），同时钉多环弧边 region 的净
  面积/质心口径（环向符号合成、挖空/孤岛不可判时仍降级），
  只披露不报 finding；无把握则退而披露 clear 极性弧边
  region 的精确面积/质心（挖空量级披露、不进浇铜匹配）。
