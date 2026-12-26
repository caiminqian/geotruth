# Round NP Report — check4 step-repeat 实例展开进 pad 对账

Date: 2026-12-27
Baseline HEAD: `58b4805`
Commit: `6d906f4` (`fix(check4): expand step-repeat pad endpoints into reconciliation`)
+ 本报告提交
Scope: 队列 C（NO 报告 §4 提案）；`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. 钉住的口径

- suppress_missing 特征化（展开前实测）：`GERBER_PAD_MISSING`
  从不因 step-repeat 抑制——2x2 阵列展开前假报 3 条 missing；
  只有走线 `GERBER_TRACK_MISSING` 按任一 SR 块（含畸形）
  `suppress_missing` 抑制。本轮只翻转展开合法改变的部分：
  真实例端点命中使 missing 归零，网格外源焊盘仍照常报；
  走线抑制口径原样保留，畸形块不弱化。
- 仅闭合、格式良好、非嵌套 SR 块展开：块内 pad flash/stroke
  端点（outline stroke 仍排除）按 X/Y/I/J 网格生成实例端点，
  非原点实例并入 `pad_endpoints` 参与 pad 双向匹配
  （missing 与 extra 均判定）。SR 开/闭为图元边界（flush
  当前 stroke、光圈 modal 状态跨边界保留），块外端点不展开。
- 畸形/未闭合/嵌套块不展开、只计数降级（口径同 NO），
  块内 flash 保持基础端点当前行为，missing 照常报。
- 展开上限：单块实例数 >256 或基础端点数 x 实例数 >8192
  时整块降级为只披露（实例数/pitch 照常披露），动态计
  `step_repeat_expansion_downgraded_blocks`；展开数动态计
  `step_repeat_expanded_endpoints`。两键均非零才出现。
- 零差 schema 逐字一致：相对路径基线全量 JSON（sort_keys、
  ensure_ascii=False）sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  （前缀 `2e6a60f3364aa923`，与 NO 相同）。

## 2. 改了什么

- `parse_gerber`：`_parse_step_repeat_params` 改返回
  (X, Y, I_mm, J_mm)；SR 栈记录开块时 pad_strokes 下标，
  闭合时按下标切分块内 stroke 并展开/降级。
- `GerberLayer` 新增 `step_repeat_expanded_endpoints` 与
  `step_repeat_expansion_downgraded_block_count`；
  `pad_endpoints` = 基础端点 + 展开端点（无展开时不变）；
  `unreconciled_counts` 新增两动态键，coverage/not_covered
  同步动态文案（展开数、超限降级块数）。
- 光圈尺寸对账仍只查基础 stroke 端点，展开实例不重复计
  尺寸（同光圈同尺寸，口径不变）。

## 3. 测试

- `tests/test_check4.py` 未改：`python3 tests/test_check4.py` ->
  23 check4 tests passed。
- `tests/test_check4_coverage_audit.py` 翻转 2 条
  （`test_step_repeat_is_counted_not_expanded` 改名
  `test_step_repeat_expanded_into_pad_endpoints`；
  多块端到端整段 pad 被 SR 包住时 extra 0 -> 20、
  missing 仍 0、展开 20）并新增 3 条（网格源焊盘全命中 +
  网格外 missing 不抑制 + 走线抑制特征化；畸形/未闭合/嵌套
  不展开且 missing 照报；展开上限 256/8192 双边界与超限
  降级）；零差用例增展开/降级零断言。逐个直接调用
  `test_*` -> 64 coverage audit tests passed（原 61 + 3）。

## 4. 下一轮提案

NQ proposal（队列 C）：step-repeat 块内 via 点与 track 段
展开评估——先特征化 via/track 实例未展开时的
missing/extra 与走线 `suppress_missing` 交互，再决定是否
按同上限展开 via 点、以及走线抑制能否在展开后收窄
（畸形块维持抑制不弱化）。
