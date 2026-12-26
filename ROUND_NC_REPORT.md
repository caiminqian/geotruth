# Round NC Report — check4 region / clear 极性 / step-repeat 显式计数

Date: 2026-12-26
Baseline HEAD: `d82af24` (`docs: add Round NB report`)
Commit: `0717fbc` (`fix(check4): count region/clear/step-repeat coverage explicitly`)
+ 本报告提交
Scope: NA §4.2 / NB §4 建议。`src/` 改动仅限 `src/geotruth/check4.py`；
no push。既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及
untracked 日志）未触碰、未提交。

## 1. 改了什么

目标是「不静默」而非几何对账：pour 几何、SR 展开仍不做，但三类图元
从解析到报告全程有计数、有披露。

- 解析层（`parse_gerber`）：统计 G36 region 数、`%LPC%` clear 图元数、
  带参数 `%SRX..Y..I..J..*%` step-repeat 块数（裸 `%SR*%` 为块结束、
  不计数），存入 `GerberLayer.region_count` /
  `clear_primitive_count` / `step_repeat_block_count`，并提供
  `unreconciled_counts` 属性（只含非零项）。
- clear 图元计数口径：带坐标的 D01/D03 操作行逐行计（D02 移动不算，
  省略 D 码的 modal 操作行同样计）；clear region 按 1 个计，其边界
  D01 不逐段重复计数。
- clear 图元排除（修 NA S1-4）：`%LPC%` 期间的点不进入 pad 端点
  候选集（也不进 via/track、不与后续 dark 点连段），消除假
  `GERBER_PAD_EXTRA`；坐标状态 `last_x/last_y` 仍更新，modal 继承
  不受影响。极性切换时先收尾当前 stroke，clear 图元不与前后 dark
  图元合并成同一 stroke。
- 报告披露：计数非零时，`top_layer` 与每层 `copper_layers` 条目带
  `unreconciled_counts`，`coverage` 增加
  `gerber_unreconciled_primitives`（如 "package contains 1 pour
  region(s), counted but not reconciled"），`not_covered` 增加中文
  动态行（如「本包铜皮层包含 1 个 pour region（G36/G37），已计数、
  未做几何对账」；clear / step-repeat 同理）。计数全零时报告 schema
  与基线逐字不变（真实 fixture 铜层三类计数均为 0，
  `test_check4.py` 的精确基线断言原样通过）。
- 附带同路覆盖：Polygon Model 区段内 region、注入式 pour、Track
  区段内 region 走同一 G36 计数路径，现也都被计数（对应审计用例
  断言未改、仍通过）；但 Track 区段内 region 误读为走线（S1-2）
  本身未修，见 §3。

## 2. 测试

- `tests/test_check4_coverage_audit.py` 三条特征化用例翻转为新行为：
  `test_standalone_pour_region_is_counted_not_silently_dropped`
  （region_count=1、summary 计数、端到端注入后 findings=0 但
  not_covered/coverage 动态披露）、
  `test_clear_polarity_pad_is_excluded_and_counted`
  （pad_endpoints 为空、clear 计数=1、端到端注入 clear flash 无假
  EXTRA 且动态披露）、`test_step_repeat_is_counted_not_expanded`
  （SR 块计数=1、实例仍不展开）。其余 14 条审计用例原样保留。
- 实跑（沙箱无 pytest，用仓库纯 python 跑法）：
  `python3 tests/test_check4.py` 23 条全过；
  覆盖审计逐个调用 `test_*` 函数，17 条全过。无回归。
- 另手工端到端核验 SR 动态文案（注入空 SR 块）：findings=0，
  top_layer / copper_layers 计数与 not_covered / coverage 文案
  均正确出现（该路径未单独固化为用例，region/clear 两条已固化）。

## 3. NA 剩余缺口（未在本轮处理）

- S1-1 闭合异形 pad 轮廓塌缩为一个角点，假 `GERBER_PAD_MISSING`。
- S1-2 Region 出现在 Track 区段内被误读为走线（现已计数，但误读
  仍在，计数与 track_segments 会同时出现）。
- S1-5 `%SR%` 重复实例不展开（现已计数披露，阵列式导出仍可能
  假报 `GERBER_PAD_MISSING`，但报告会明说本包含 SR 块）。
- S2-6 pour/region 几何不对账（静默性已消除：本包含几个 region
  已动态披露；缺失/多余/移位仍不可检）。
- S2-7 arc 弦近似、隆起丢失。
- S2-8 走线/过孔几何从不对账，只计数。
- S2-9 光圈尺寸不与源焊盘尺寸比较。
- S2-10 多点 pad stroke 中间点丢弃。
- S2-11 光圈宏 `%AM%` 定义忽略，只记名字与参数串。
- 已关闭：S1-3 modal 坐标（Round NB）、S1-4 clear 极性误读
  （本轮）。

## 4. 下一轮 ND 建议（NA §4.3）

闭合/多点 pad stroke 降级声明，避免 S1-1 的假 MISSING：

1. Pad 区段内点数 >2 或首尾重合的 stroke 不取端点作焊盘中心
   候选，改为计入 `pad_comparison` 的
   `outline_strokes_uncovered` 计数并在报告披露。
2. 审计用例相应翻转：闭合异形 pad 轮廓、多点 pad stroke、
   异形 pad 端到端假 MISSING 三条改为断言降级计数行为；
   正常两焊脚开放 stroke（当前语料形态）行为不变，
   `test_check4.py` 精确基线须原样通过。
3. 其后（ND 之后）：arc 按 I/J 采样折线进 bbox；光圈尺寸与源
   `width_mm/height_mm` 做容差比较；track/via 与源工程对账需
   源侧 TRACK/VIA 几何加载，工作量大，单独立项。
