# Round NE Report — check4 arc I/J 采样进 bbox

Date: 2026-12-26
Baseline HEAD: `3bd0491`
Commit: `63233db` (`fix(check4): sample arc I/J polyline into gerber bbox`)
+ 本报告提交
Scope: ND §4 / NA §4.4。`src/` 改动仅限 `src/geotruth/check4.py`；
no push。既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及
untracked 日志/brief）未触碰、未提交。

## 1. 改了什么

只修 bbox 隆起丢失，不做 arc 几何对账：

- 解析 G02/G03（modal 插补模式，G01 恢复直线）行的 I/J 圆心
  偏移，圆心 = 起点 + (I,J)，G02 顺时针 / G03 逆时针定扫掠，
  按写死常量 5 度角步长采样中间点并补扫掠内基数方向点
  （bbox 极值精确），采样点存 `GerberLayer.arc_bbox_points`，
  只并入 `_top_layer_summary` 的 bbox 计算。
- 端点、counts、findings 口径不变；Pad 区段弧端点行为不变
  （仍只作焊盘中心候选，仅 bbox 含隆起）。半径取圆心到起点
  距离，终点不在同一圆上时终点照常进 bbox。
- 边界退回弦近似、不猜测：缺 I/J 任一、I=J=0、无起点、
  D02 移动、D03 flash、clear 极性、region 内、单行多点。
  起点=终点按整圆扫掠；modal 单轴弧行经坐标补全后正常采样。
- 方向更正：ND §4「半圆弧 bbox ymax 由 0 变 1」是笔误。
  该用例 G03 逆时针自西点 (0,0) 经南侧到东点 (2,0)，
  隆起 y=-1，bbox ymin 0 变 -1、ymax 仍 0；北侧隆起
  ymax=1 对应 G02 顺时针，已由 Pad 区段 G02 用例钉住。

## 2. 测试

- 审计用例翻转：`test_arc_track_bbox_includes_bulge`（半圆弧
  bbox [0,-1,2,0]，弦段计数仍 1）、
  `test_injected_arc_track_produces_no_finding`（注入弧 bbox
  ymin -6.604 扩到 -7.604 含隆起，counts 10、findings 0
  不变）、`test_arc_in_pad_section_endpoints_only`（端点不变，
  bbox ymax=1）。
- 新增 `test_arc_bbox_edge_cases`：整圆 bbox [0,-1,2,1]；
  缺 I/J、只给 I、只给 J、I=J=0 均退回弦 bbox [0,0,2,0]；
  modal 单轴 X/Y 弧行均采样到隆起；modal 插补延续与
  G01 恢复直线不采样。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线
  未改）；覆盖审计逐个调用 `test_*` 18/18 全过。无回归。

## 3. 下一轮 NF 建议（ND §4 item 4）

光圈尺寸与源焊盘尺寸容差比较：解析 `%ADD%` 光圈参数
（R/C 等形状的宽高/直径），按 pad stroke 的 aperture 与
源 `PadSource.width_mm/height_mm` 在容差内比较，超差报
finding 或先计数披露；审计用例 `test_aperture_size_change_
produces_no_finding`（D10 0.8x0.8 改 8x8 仍 0 findings）
翻转为新行为。注意旋转/镜像下宽高轴向、宏光圈 `%AM%`
与异形焊盘先降级披露不猜测。其后 track/via 与源工程对账
需源侧几何加载，工作量大，单独立项。
