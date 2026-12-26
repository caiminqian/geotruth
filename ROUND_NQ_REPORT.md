# Round NQ Report — check4 step-repeat via/track 展开与走线抑制收窄

Date: 2026-12-27
Baseline HEAD: `c458e6b`
Commit: `0cb6df4` (`fix(check4): expand step-repeat via/track into reconciliation, narrow track suppression`)
+ 本报告提交
Scope: 队列 C（NP 报告 NQ 提案）；`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志）
未触碰、未提交。

## 1. 钉住的口径（特征化，展开前实测）

- via：2x2 SR 块内 1 个 via 点未展开时，网格源过孔假报
  3 条 `GERBER_VIA_MISSING`、extra 0；源只有原点时无差。
  `GERBER_VIA_MISSING` 从不因 SR 抑制（与 pad 同口径）。
- track：2x1 SR 块内绘制段未展开时，实例源段 missing 被
  任一 SR 块 `suppress_missing` 抑制（matched 1、
  suppressed 1、extra 0）；网格外源段同样抑制、块内段
  extra 照报。畸形/未闭合块抑制相同；孤立 `%SR*%`
  从不抑制（missing 照报）；弧段另有弧抑制。
- 裁决：via 与 track 均可安全展开。via 点、绘制段均可按
  开块下标干净切分（SR 边界 flush、drawn_previous 重置，
  无跨边界段被记录）；弧/region 段复制后保留标记、仍按
  既有降级口径（弧抑制、region 不抑制，与无 SR 时一致）。
  唯一不可证明形态是跨 SR 边界 D01 续画（起点在块外、
  该腿未记录），单独保留抑制。

## 2. 改了什么

- `parse_gerber`：SR 栈另记开块时 via_points /
  drawn_track_segments 下标；闭合、格式良好、非嵌套块把
  块内 via 点与 track 绘制段（保光圈/弧/region/圆心/
  象限标记）按 X/Y/I/J 网格展开，非原点实例并入
  `via_points` / `drawn_track_segments` 参与对账、计数
  与 bbox（legacy `track_segments` 计数口径不变）。
- 展开上限统一整块判定：单块实例数 >256、或块内基础
  图元总数（pad 端点+via 点+绘制段）x 实例数 >8192 时
  整块降级只披露（NP pad-only 公式在纯 pad 块上不变）。
- 走线 `suppress_missing` 收窄：仅未展开块（畸形/嵌套/
  未闭合/超上限降级）或跨边界续画时抑制
  （`step_repeat_track_suppression_required`）；格式良好
  已展开块不再抑制，网格外源段 missing 照常报；孤立
  `%SR*%` 不抑制口径不变。region 环集与 clear 图元仍
  不展开、只计基础数（not_covered 明示）。
- 动态键 `step_repeat_expanded_via_points` /
  `step_repeat_expanded_track_segments` 非零才出现，
  coverage/not_covered 同步动态文案。
- 零差 schema 逐字一致：相对路径基线全量 JSON
  （sort_keys、ensure_ascii=False）sha256
  `2e6a60f3364aa92315d9892ab55aea4cf276fde0e409c3dcc51cc0e5ab3e69a4`
  （前缀 `2e6a60f3364aa923`，与 NP 相同）。

## 3. 测试

- `tests/test_check4.py` 未改：`python3 tests/test_check4.py` ->
  23 check4 tests passed。
- `tests/test_check4_coverage_audit.py` 翻转 1 条（NP
  网格用例的走线抑制改置 suppression_required 模拟
  畸形块）、零差用例增 via/track 展开与抑制零断言，
  并新增 3 条（via 网格命中+extra+网格外 missing 不
  抑制；track 网格命中+extra+抑制收窄后 missing 照报
  +bbox/legacy 计数；畸形/未闭合/嵌套/降级不展开且
  抑制保留、孤立 %SR*% 不抑制、跨边界续画保留抑制、
  弧段复制仍抑制、畸形 via 不展开）。逐个直接调用
  `test_*` -> 67 coverage audit tests passed（原 64 + 3）。

## 4. 下一轮提案

NR proposal（队列 C 收尾）：step-repeat 块内 region 环集
与 clear 图元展开评估——先特征化块内 region/clear 的
pour 匹配与计数披露交互，再决定是否按同上限展开环集
进 pour 对账（畸形块维持只计数不展开）。
