# Round NR Report — check4 step-repeat region 环集展开与 clear 图元披露评估

Date: 2026-12-27
Baseline HEAD: `99f3573`
Commit: `8d124ea` (`fix(check4): expand step-repeat region ring sets into pour reconciliation, clear disclosure-only`)
+ 本报告提交
Scope: 队列 C 收尾（NQ 报告 NR 提案）；`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. 钉住的口径（特征化，展开前实测）

- dark region：2x2 SR 块（pitch 10mm）内 5x5 环集未展开
  时只有原点 1 个 region，网格 4 个源浇铜 matched 1、
  unmatched_source 3（实例浇铜假报未匹配）；源只有原点时
  实例 region 不可见、静默。环点平移面积/周长不变、质心
  精确平移；弧边 I/J 为相对圆心、平移不变（弧边探针面积
  9.817477mm²、质心 (2.5, 1.061033)，复制后逐实例精确
  平移）；多环环集复制后仍按多环降级计数。裁决：可安全
  展开，含弧边/多环。
- clear 图元：非 region clear D01/D03 几何未保留、只计数，
  无对账目标；clear region 只做面积/质心披露、不进 pour
  匹配。只复制 clear 环集会使 clear 计数口径自相矛盾
  （clear_region_count/clear_primitive_count 与探针数
  不一致）。裁决：clear 一律不展开，披露-only。
- 跨边界 region：G36/G37 分居 SR 块内外时环集照常入列
  （含块外点），region 状态机不随 SR 边界 flush；按下标
  切分会误展开含块外点的环集，须显式标记排除。region-only
  超上限块展开前基础图元数为 0、不降级（region/clear
  实际未计入上限公式，与任务书前提不符，本轮纠正 region
  部分；clear 不复制、不计入上限）。

## 2. 改了什么

- `parse_gerber`：SR 栈另记开块时 regions 下标、
  clear_primitive_count 与 clear region 未收尾标记；开块时
  dark region 未收尾置跨边界 pending，入列时标记下标。
  闭合、格式良好、非嵌套块把完全位于块内的 dark region
  环集按 X/Y/I/J 网格平移复制并入 `regions` 参与 pour
  对账（`region_count` 同步含实例数，counts/bbox 口径
  不变），弧边/多环/unclosed 标记保留、仍按既有降级口径。
- 展开上限基础图元数加入 region 环集（pad 端点+via 点+
  绘制段+region 环集）；超限整块降级只披露、走线抑制
  保留（region-only 超上限块现亦降级）。畸形/嵌套/未闭合
  块不展开，抑制不弱化。
- 未展开动态披露：已展开块（实例数 >1）内跨边界 region
  与 clear 图元计 `step_repeat_unexpanded_regions` /
  `step_repeat_unexpanded_clear_primitives`；畸形/降级块
  由块级计数披露、不重复计；单实例块不计。动态键
  `step_repeat_expanded_regions` 非零才出现，
  coverage/not_covered 同步动态文案（旧「region/clear
  图元未展开」泛称改为按实计数）。
- 零差 schema 逐字一致：相对路径基线全量 JSON
  （sort_keys、ensure_ascii=False）sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  （前缀 `2e6a60f3364aa923`，与 NP/NQ 相同）。

## 3. 测试

- `tests/test_check4.py` 未改：`python3 tests/test_check4.py` ->
  23 check4 tests passed。
- `tests/test_check4_coverage_audit.py` 零差用例增 region
  展开/未展开零断言，并新增 3 条（region 网格命中静默+
  原点源实例未匹配+弧边探针质心精确平移+多环逐实例降级
  +端到端动态文案；clear 环集/弧边/跨边界只披露不展开、
  畸形/单实例不加未展开键；跨边界 region 双向不展开+
  与块内 region 并存只展开后者、畸形/嵌套/未闭合不展开、
  region-only 超上限降级+抑制保留、上限边界 31 flash+
  1 环集展开/32 flash+1 环集降级）。逐个直接调用
  `test_*` -> 70 coverage audit tests passed（原 67 + 3）。

## 4. 下一轮提案

NS proposal（队列 D）：pin_refs 扩 12+——先特征化 check2
现行 pin_refs 覆盖面与未覆盖引脚形态，再小步扩充钉住
用例（畸形/缺失形态维持只计数不猜）。
