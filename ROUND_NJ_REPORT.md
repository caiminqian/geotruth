# Round NJ Report — 源 ARC 形态探查与动态披露

Date: 2026-12-26
Baseline HEAD: `e06bc1c`
Commit: `38c30f3` (`fix(check4): scope source arc disclosure and pin gerber arc geometry`)
+ 本报告提交
Scope: NI §4 NJ 建议 fallback 分支。`src/` 改动仅限
`src/geotruth/check4.py`；no push。既有未提交改动
（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked 日志/brief）
未触碰、未提交。opencode 静默死亡、无编辑，本轮手工完成。

## 1. 先钉映射（有界检索实测，不猜）

- 配对语料检索（`tests/fixtures` + `corpus`，只报计数）：
  fixtures 共 13 文件，`.epcb2` 2 个（demo/pcb_wired）均无
  `POUR`；`.epru` 1 个（sixlayer）PCB 文档含 `POUR` 4 条，
  但同目录只有 README、无 Gerber/生产包；production Gerber
  zip（14 条目）配对的 pcb_wired 无 `POUR`。`corpus/` 只有
  manifest.csv + README，板文件 0。结论：含 POUR 的源工程与
  其 Gerber 导出的配对语料仓库内不存在，NI 的面积差分布问题
  仍无语料可测。
- 源 ARC 形态：上述 3 个源文件独立 `ARC` 记录 0 条、body 内
  `ARC` token 0 处。已钉的只有 check3 真实语料（skystar
  e1995 AGND pour，`tests/test_arc_polyline.py`）的 path 内
  `ARC`/`CARC` 段：前一点为起点，`ARC 有符号扫掠角 端点`，
  角度单位度、逆时针为正，坐标随宿主 path 为 mil；无圆心/
  半径字段（check3 由弦+扫掠角导出圆心采样）；层/网络/线宽
  随宿主 POUR/FILL/POLY 记录，弧段自身无 layerId。
- Gerber 侧：G02 顺时针/G03 逆时针，I/J 为相对起点的圆心
  偏移，端点为 X/Y。NH 前 `DrawnTrackSegment` 只记 `arc`
  布尔、圆心偏移被丢弃（仅 bbox 采样用）；弧段计数披露并
  抑制整层 MISSING，不参与段匹配。
- 未钉：独立弧走线记录（若存在）的字段/层/线宽形态、源弧
  走线导出为 G02/G03 的端点/圆心对应、弧边 region 与源弧边
  pour 的面积口径。无配对语料前不猜对应关系，本轮为
  scoping/disclosure 实现，commit 动词已按此调整为 scope。

## 2. 改了什么

- `load_pcb` 新增 `PcbModel.source_arc_segment_count`（浇铜
  候选 path 内 ARC/CARC 段数，铜层过滤后计；宿主记录仍计入
  `pour_uncovered_count`）与 `arc_record_uncovered_count`
  （PCB 文档独立 ARC/CARC 记录数，只计数、不解析几何，
  消除静默丢弃）。
- 动态披露（NG/NH/NI 同口径，零时不加键）：前者进
  `pour_comparison`，后者进 `track_comparison`（含无已映射
  层、直走线精确匹配两种情形）；coverage/not_covered 同步
  动态文案。弧本身不产生 finding、不抑制/不触发 MISSING。
- `DrawnTrackSegment` 钉住弧几何：`clockwise`（G02/G03）与
  `center_offset`（I/J，缺一为 None 不按 0 猜）；非弧段均
  None。本轮不参与匹配判定，供后续对账。
- 零差 schema 逐字一致：基线全量 JSON sha256 前缀
  `2e6a60f3364aa923` 与改动前快照相同（基线源弧两计数均为
  0、Gerber 无弧段）。

## 3. 测试

- 翻转/扩展 1 条：注入弧走线补 `arc_track_segment_count=1`、
  EXTRA=0 与 not_covered 披露断言。
- 新增 4 条钉住：源 ARC path 段披露（宿主 uncovered + 弧段
  计数，基线两计数为 0）、独立 ARC/CARC 记录只计数不解析
  （精确匹配与无映射层均披露）、Gerber 弧方向/圆心偏移
  钉住与缺 I/J 降级、端到端四处披露（pour/track comparison
  + not_covered + coverage）。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线
  未改）；覆盖审计逐个调用 `test_*` 42/42 全过（NI 时 38
  条，本轮扩展 1 条、新增 4 条）。无回归。

## 4. Caveat 与下一轮 NK 建议

- Caveat：弧走线仍不对账——注入任意弧段只披露不报
  EXTRA，层内有弧段仍抑制整层 MISSING；独立 ARC 记录的
  计数无法区分真弧走线与未知形态记录。源弧边 pour 与
  Gerber 弧边 region 两侧都只计数，面积口径未立。
- NK 建议：找或构造含弧走线的真实配对语料（EasyEDA 弧线
  布线工程 + 同工程 Gerber 导出），钉独立弧走线记录形态
  （字段/layerId/width/端点/扫掠角）与 G02/G03 的端点+
  圆心+方向对应，再把弧段纳入段级对账（端点+圆心容差、
  方向一致，歧义/缺 I/J 降级计数）；无语料则退而做弧边
  pour 的精确面积/周长口径探查（圆弧段面积修正公式 vs
  Gerber 弧边 region，质心口径未定前只披露不匹配）。
