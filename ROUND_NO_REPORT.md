# Round NO Report — check4 step-repeat 参数解析与实例计数披露

Date: 2026-12-27
Baseline HEAD: `2c59aed`
Commit: `0bb2b6a` (`fix(check4): step-repeat parameter parsing and instance accounting disclosure`)
+ 本报告提交
Scope: 队列 C/H 自由挖掘（NN 无提案）；`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. 钉住的口径

- I/J 编码与坐标同口径：无小数点时按当前 FS 小数位解码
  （语料 `%SRX2Y2I100000J100000*%` 在 5 位小数下 I=J=1.0mm），
  带小数点时按当前单位（MO）十进制读；inch 换算 mm。
- 仅闭合（`%SR*%` 收尾）且格式良好的块入账披露：实例总数
  sum(X*Y) 进 `unreconciled_counts.step_repeat_instances`，
  pitch 范围进层摘要动态键 `step_repeat_pitch_mm`
  （min/max I/J，mm，6 位小数）；coverage/not_covered 仅在
  参数已解析时同步动态文案。实例不展开进几何对账、不报 finding，
  既有 `step_repeat_blocks` 计数口径不变。
- 降级不猜：缺字段、X/Y<1、重复数>1 的轴步距非正、非有限值、
  EOF 未闭合、嵌套（内外层一并）、孤立 `%SR*%` 只计
  `step_repeat_malformed_blocks`（非零才出现），参数不披露。
  单重复轴步距不校验正负（可为 0）。

## 2. 改了什么

- `parse_gerber`：新增 `_parse_step_repeat_params` 与 SR 开/闭
  栈状态机；`GerberLayer` 新增实例数、malformed 数、pitch
  列表字段与 `step_repeat_pitch_summary_mm` 属性。
- 披露面：层摘要/铜皮层 `unreconciled_counts` 动态键 +
  `step_repeat_pitch_mm`；`_coverage` 与 `not_covered` 动态文案
  （实例数、pitch 范围、malformed 数）。
- 零差 schema 逐字一致：基线全量 JSON（sort_keys、
  ensure_ascii=False）sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  （前缀 `2e6a60f3364aa923`，与 NN 相同）。

## 3. 测试

- `tests/test_check4.py` 未改：`python3 tests/test_check4.py` ->
  23 check4 tests passed。
- `tests/test_check4_coverage_audit.py` 翻转 1 条
  （`test_step_repeat_is_counted_not_expanded` 增实例/pitch 断言）
  并新增 3 条（多块实例求和+pitch 范围+inch/小数点编码+端到端
  披露；畸形/未闭合/嵌套/孤立/混合降级；零差无动态键）；
  逐个直接调用 `test_*` -> 61 coverage audit tests passed
  （原 58 + 3）。

## 4. 下一轮提案

NP proposal（队列 C）：step-repeat 实例展开进 pad 对账——仅对
闭合、格式良好、非嵌套块，把块内 pad flash 端点按 X/Y/I/J
展开为实例端点候选参与匹配（畸形块维持只计数降级，
`suppress_missing` 交互须先特征化钉住再翻转）。
