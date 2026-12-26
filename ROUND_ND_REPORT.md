# Round ND Report — check4 闭合/多点 pad stroke 降级计数

Date: 2026-12-26
Baseline HEAD: `1537fab` (`docs: add Round NC report`)
Commit: `7b07aa9` (`fix(check4): downgrade closed/multi-point pad strokes to uncovered count`)
+ 本报告提交
Scope: NA §4.3 / NC §4 建议。`src/` 改动仅限 `src/geotruth/check4.py`；
no push。既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及
untracked 日志/brief）未触碰、未提交。

## 1. 改了什么

目标是「不误读」而非 outline 几何对账：闭合/多点 pad stroke 的端点
是轮廓角点，不是焊盘中心，不再冒充候选，改为显式计数披露。

- 判定（`GerberLayer._is_outline_stroke`）：Pad 区段 stroke 点数 >2，
  或 2 点首尾重合（闭合/退化轮廓），即 outline stroke。单点 flash
  与正常两点开放 stroke（当前语料形态）行为与基线逐字一致。
- 排除：outline stroke 不进 `pad_endpoints` 候选集（也不进
  `counts.pad_endpoints` 与 bbox，与 NC clear 图元口径一致）。
- 计数披露（沿 NC 动态披露模式）：`pad_comparison` 新增
  `outline_strokes_uncovered`（含未映射铜层条目）；`top_layer` 与
  每层 `copper_layers` 的 `unreconciled_counts` 新增
  `outline_strokes`；`coverage.gerber_unreconciled_primitives` 增加
  "N closed/multi-point pad outline stroke(s)"；`not_covered` 增加
  中文动态行「本包铜皮层包含 N 条闭合/多点 pad outline stroke，
  已计数、未做几何对账（端点不作焊盘中心候选）」。
- 零计数时以上字段/文案全部不出现，报告 schema 与基线逐字不变
  （真实 fixture 无 outline stroke，`test_check4.py` 精确基线
  断言原样通过）。

## 2. 测试

- `tests/test_check4_coverage_audit.py` 三条特征化用例翻转为新行为
  并改名：`test_closed_irregular_pad_outline_is_counted_uncovered`
  （五边形轮廓 pad_endpoints 为空、计数 1、bbox None，另加 2 点
  首尾重合降级与单点/两点正常形态不变的边界断言）、
  `test_multi_point_pad_stroke_is_counted_uncovered`（3 点开放
  stroke 整条计数、端点不作候选）、
  `test_irregular_closed_pad_is_disclosed_uncovered`（端到端见下）。
- 附带一处必要调整：modal 用例的 Pad 子断言原为 3 点 stroke 端点
  `[(0,0),(2,1)]`，与本轮多点降级直接冲突；改为断言 3 点完整
  解析（modal 补全仍成立）且降级计数 1。其余 13 条审计用例原样。
- 端到端数字：D1 两 flash 换闭合三角轮廓后，角点不再偶然命中
  pad2 中心，`GERBER_PAD_MISSING` 由 1 条变 2 条、EXTRA 0 条，
  `pad_comparison.outline_strokes_uncovered=1`、
  `pad_endpoint_count=2`、`candidate_count=2`，coverage/not_covered
  动态披露均出现。注意：MISSING 未被抑制——outline 可能覆盖哪些
  源焊盘无法判定，披露的作用是让 MISSING 结合「本包含 outline
  stroke 未对账」解读，而非无痕迹假阳性。
- 实跑（沙箱无 pytest，逐个调用 `test_*` 函数）：
  `python3 tests/test_check4.py` 23 条全过；覆盖审计 17 条全过。
  无回归。

## 3. NA 剩余缺口（未在本轮处理）

- S1-1/S2-10 已降级披露（本轮）；outline 几何本身仍不对账，
  MISSING 不抑制（见 §2）。
- S1-2 Region 出现在 Track 区段内被误读为走线（已计数，误读仍在）。
- S1-5 `%SR%` 重复实例不展开（已计数披露）。
- S2-6 pour/region 几何不对账（静默性已消除）。
- S2-7 arc 弦近似、隆起丢失。
- S2-8 走线/过孔几何从不对账，只计数。
- S2-9 光圈尺寸不与源焊盘尺寸比较。
- S2-11 光圈宏 `%AM%` 定义忽略，只记名字与参数串。
- 已关闭：S1-3 modal 坐标（NB）、S1-4 clear 极性误读（NC）。

## 4. 下一轮 NE 建议（NA §4.4，arc I/J 采样进 bbox）

小步范围，只修 bbox 隆起丢失，不做 arc 几何对账：

1. 解析 G02/G03 行的 I/J 圆心偏移（圆心 = 起点 + (I,J)），按
   G02 顺时针 / G03 逆时针定扫掠方向，采样中间点（固定角步长或
   弦高容差二选一，写死常量）并入 bbox 计算；端点、counts、
   findings 口径不变，Pad 区段弧端点行为不变。
2. 审计用例翻转：半圆弧 track 的 bbox ymax 由 0 变 1（弧顶）；
   注入弧走线 bbox 含隆起；其余用例原样，`test_check4.py`
   精确基线须原样通过（真实语料无弧时 schema 不变）。
3. 边界先钉住：起点=终点整圆、缺 I/J、modal 单轴弧行——无法
   采样时退回弦近似并保持现状，不猜测。
4. 其后：光圈尺寸与源 `width_mm/height_mm` 容差比较；track/via
   与源工程对账需源侧几何加载，工作量大，单独立项。
