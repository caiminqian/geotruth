# Round NB Report — check4 Gerber modal 坐标补全

Date: 2026-12-26
Baseline HEAD: `8d6eb59` (`docs: add Round NA report`)
Commit: `4a857f4` (`fix(check4): inherit modal coordinates in gerber parser`)
+ 本报告提交
Scope: NA §4.1 最小修复。`src/` 改动仅限 `parse_gerber`
（`src/geotruth/check4.py`）；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. 改了什么

NA 缺口 S1-3：Gerber 允许省略未变轴（modal 坐标），但 `parse_gerber`
只认同行同时带 X 与 Y 的坐标，只带单轴的行被整行丢弃，折线
`(0,0)->(1,0)->(1,1)->(2,1)` 被记成一条 `(0,0)->(2,1)` 斜线，
几何被静默改写。

修复（解析层，`parse_gerber` 内）：

- 新增 `last_x` / `last_y`，记录最近一次解析到的各轴坐标值。
- 单轴坐标行用另一轴的上一值补全后再记点；双轴行行为不变。
- 尚无上一值可继承的单轴行（文件首个坐标即单轴）仍丢弃，
  不猜测原点。
- 点的记录逻辑抽为内部 `record_point`，track 区段连段与
  `current_points` 追加口径与修复前一致；区段划分、光圈、
  D02 处理均未改。

收益：其他导出器以 modal 写法写出的 arc/track/pour/pad 坐标
端点不再丢失或塌缩为斜线；NA 其余缺口的几何口径不变。

## 2. 测试

- `tests/test_check4_coverage_audit.py` 中钉住 modal 丢弃行为的
  特征化用例改名为 `test_modal_coordinate_lines_inherit_unchanged_axis`，
  改为断言修正后行为：modal 折线解析为全部 3 段
  （`(0,0)->(1,0)`、`(1,0)->(1,1)`、`(1,1)->(2,1)`），
  并新增 Pad 区段单轴行补全断言（端点 `(0,0)`、`(2,1)`）。
  其余 16 条审计用例原样保留，仍断言各自缺口的当前行为。
- 实跑（沙箱无 pytest，用仓库纯 python 跑法）：
  `python3 tests/test_check4.py` 23 条全过；
  覆盖审计 17 条逐个调用 `test_*` 函数，17 条全过。无回归。

## 3. NA 剩余缺口（未在本轮处理）

- S1-1 闭合异形 pad 轮廓塌缩为一个角点，假 `GERBER_PAD_MISSING`。
- S1-2 Region 出现在 Track 区段内被误读为走线。
- S1-4 Clear 极性 `%LPC*%` 被忽略，clear flash 记为 pad 候选。
- S1-5 `%SR%` 步进重复不展开，阵列实例不可见。
- S2-6 pour/region 整段静默丢弃，报告无痕迹。
- S2-7 arc 弦近似、隆起丢失（modal 修复后 arc 单轴端点至少正确）。
- S2-8 走线/过孔几何从不对账，只计数。
- S2-9 光圈尺寸不与源焊盘尺寸比较。
- S2-10 多点 pad stroke 中间点丢弃。
- S2-11 光圈宏 `%AM%` 定义忽略，只记名字与参数串。

## 4. 下一轮 NC 建议（NA §4.2）

Region / 极性 / SR 显式计数进报告（不做几何对账，先做到不静默）：

1. 解析时统计 G36/G37 region 数、`%LPC*%` clear 图元数、
   `%SR%` 块数，写进 `coverage` / `not_covered` 动态文案
   （如「本包含 2 个 pour region，未对账」）。
2. clear 图元不进 pad 候选集，消除 S1-4 的假
   `GERBER_PAD_EXTRA`；region 计数消除 S2-6 的静默性。
3. 审计用例相应翻转：standalone pour、clear polarity、
   step-repeat 三条改为断言计数/排除行为，其余缺口用例保留。
