# Round NG Report — check4 Gerber 过孔点与源过孔中心对账

Date: 2026-12-26
Baseline HEAD: `7511695`
Commit: `0782ee5` (`fix(check4): reconcile gerber via points with source vias`)
+ 本报告提交
Scope: NF §3。`src/` 改动仅限 `src/geotruth/check4.py`；no push。
既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked
日志/brief）未触碰、未提交。

## 1. 改了什么

先核实层归属再定映射（不猜）：源 `VIA` 记录无 layerId
（`viaType=NORMAL` 通孔，fixture 中同一过孔在顶/底层 Gerber 的
Via 区块各 flash 一次），故不按层对账，而是把全部已映射铜皮层
的 `via_points` 层内去重后取并集，与源 VIA 中心（`load_pcb`
新增 `PcbModel.vias`，holes 口径不变）在现有容差内双向最近匹配
（与 pad/钻孔同口径）：

- 源过孔无对应点报 `GERBER_VIA_MISSING`（detail 含源中心、孔径、
  最近 Gerber 点与距离、容差）；Gerber 点无对应源过孔报
  `GERBER_VIA_EXTRA`（detail 含点坐标、出现层、最近源距离）。
- 降级计数动态披露、不猜测：层内重复点（跨层同点是通孔正常
  flash、不计重复）、容差内多对一/一对多歧义、未映射铜皮层的
  via 点（有点时抑制 MISSING——缺失不可证明——并计
  `missing_suppressed_count`）、已映射层无 Via 区块（不对账）。
  计数进 `via_comparison` 并动态进 `not_covered`/`coverage`。
- 零差且零披露时输出 schema 与基线逐字一致：summary 的
  `gerber_via_missing`/`gerber_via_extra` 键、`via_comparison`、
  coverage/not_covered 动态文案均只在非零时出现。实测基线包
  `check_production` 全量 JSON 与改动前快照逐字相同。

## 2. 测试

- 审计用例拆分翻转：原 `test_deleted_tracks_and_moved_via_
  produce_no_finding` 拆为 `test_deleted_tracks_produce_no_finding`
  （走线一半原口径保留）与 `test_moved_via_produces_finding`
  （顶层过孔挪 4mm 报 1 条 EXTRA，底层同点仍命中、不报 MISSING）。
- 新增钉住：精确匹配零 finding 且不加键、容差内挪 0.005mm 不报
  （歧义计数披露）、顶+底层全删报 MISSING 且只删顶层不报（并集
  盲区如实钉住）、多点报 EXTRA、层内重复点去重计数披露、歧义与
  未映射抑制的单元用例（fixture 只有 1 个源过孔，端到端构造不出）。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线未改）；
  覆盖审计逐个调用 `test_*` 28/28 全过（NF 时 21 条，本轮拆分
  +1、新增 6）；golden check4 用例单独复跑通过。无回归。

## 3. Caveat 与下一轮 NH 建议

- Caveat：单层删/挪过孔而另一层同点仍在时，只报 EXTRA（挪）或
  不报（删）——源 VIA 无 layerId、层归属不可判定，这是并集口径
  的已知盲区，已钉住测试。带孔焊盘中心不在本轮范围（仍走钻孔
  对账）；若某导出器把通孔焊盘 flash 进 Via 区块，会以 EXTRA
  形式暴露，届时再定映射、不预先猜测。fixture 端到端 finding
  数无变化（基线仍 0）。
- NH 建议：走线段对账立项探查。源侧已有 `LINE` 记录（fixture
  顶层 7 条，含 layerId/netName/start/end/width），Gerber
  `track_segments` 顶层 9 段——段数不一致说明导出器有拆分/合并，
  须先核清拆分规则（共线拆分、弧线弦化、teardrop 等）再定段级
  或端点多重集匹配口径，不直接按段数判缺失。pour region 面积
  对账排其后。
