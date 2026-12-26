# Round NH Report — check4 Gerber 走线段与源 LINE 对账

Date: 2026-12-26
Baseline HEAD: `90f07df`
Commit: `77bf112` (`fix(check4): reconcile gerber track segments with source lines`)
+ 本报告提交
Scope: NG §3。`src/` 改动仅限 `src/geotruth/check4.py`；no push。
既有未提交改动（ROUND_EQ/ES/EX/FL/HS/IA/JE_REPORT.md 及 untracked
日志/brief）未触碰、未提交。

## 1. 先钉映射（fixture 实测，不猜）

- 源侧：PCB 文档 7 条 `LINE`（另 11 条空 body 墓碑记录，无几何，
  跳过），全部 layerId=1、width=10 mil=0.254 mm，含 netName 与
  起终点。底层无 LINE。
- Gerber 侧：顶层 Track 区块 7 条 D01 绘制段与 7 条源 LINE 逐条
  端点精确对应（方向一致）；共线相邻 LINE（过孔两侧
  87.2→200→250 mil）不合并、拐点/过孔处不拆分、一条折线
  stroke 含多条 LINE 逐 D01 对应。绘制光圈 G54D13 = C 0.254，
  与线宽逐字一致。底层无 Track 区块、0 段。
- 段数差 9 vs 7 已定性：legacy `track_segments` 另含 2 条 D02
  跳转幻影段——坐标粘连的 `D02` 未被 `\bD02\b` 识别，跳转被记
  成段。counts/bbox 口径被精确基线钉住、本轮不改；对账改用
  新增 `drawn_track_segments`（仅 D01/modal 操作成段，带光圈与
  弧/region 标记，D02/D03 只更新当前点，clear 段不入列）。
- 源 `ARC` 记录 fixture 无、形态未钉，不解析；弧走线只计数披露。

## 2. 改了什么

- `load_pcb` 新增 `PcbModel.lines`（`TrackSource`：layerId/net/
  起终点 mm/线宽 mm，holes/pads/vias 口径不变）。
- 逐已映射铜皮层段集对账（`_match_track_segments`）：端点容差内
  方向无关最大二分匹配；源段无对应报 `GERBER_TRACK_MISSING`
  （detail 含层/网络/起终点/线宽），绘制段无对应报
  `GERBER_TRACK_EXTRA`（detail 含层/起终点/光圈）。
- 降级计数动态披露、不猜测：残余段被对方共线段并集覆盖
  （拆分/合并形态，含重复段）、弧段、Track 区块内 region 边段、
  已匹配段线宽超差（C 光圈直径 vs 源宽）或线宽不可判（非 C/
  未知光圈/源宽未知）、容差内多对一歧义、退化段、源 LINE 所在
  层无已映射 Gerber。未映射铜皮层有绘制段、该层有弧段或
  step-repeat 时 MISSING 不可证明、抑制并计数（EXTRA 照报）；
  无 Track 区块只披露 unavailable、不报。顶层回退路径无层归属，
  其绘制段按未映射计。
- 零差且零披露时输出 schema 与基线逐字一致：summary 的
  `gerber_track_missing`/`gerber_track_extra` 键、
  `track_comparison`、coverage/not_covered 动态文案均只在非零时
  出现。实测基线包 `check_production` 全量 JSON 与改动前快照
  逐字相同（sha256 前缀 `2e6a60f3364aa923`）。

## 3. 测试

- 审计用例翻转：原 `test_deleted_tracks_produce_no_finding` 改为
  `test_deleted_track_section_unavailable_disclosed`（删整个
  Track 区块不报 MISSING、动态披露 unavailable 与 7 条源线）。
- 新增 6 条钉住：精确匹配零 finding 且不加键（含 7=7 映射与
  幻影段定性）、删单段报 MISSING、终点横移 4mm 报
  MISSING+EXTRA、共线拆分两子段零 finding 并计数披露、光圈
  改 C0.508 后 7 条线宽超差计数披露、弧段/未映射抑制 MISSING
  的单元用例（fixture 端到端构造不出该组合）。
- 实跑：`python3 tests/test_check4.py` 23 条全过（精确基线未改）；
  覆盖审计逐个调用 `test_*` 34/34 全过（NG 时 28 条，本轮翻转
  1 条、新增 6 条）。无回归。

## 4. Caveat 与下一轮 NI 建议

- Caveat：legacy `track_segments` 计数仍含 D02 幻影段（fixture
  9 而非 7），counts/bbox 语义未修——修它须先改精确基线，留待
  单独拍板。共线覆盖降级意味着同线重复段、被合并段吞没的
  局部缺失不报 finding，只计数；线宽超差只披露不报 finding
  （finding 词表本轮只加 MISSING/EXTRA）。弧走线与源 ARC 均未
  对账，层内有弧段时整层 MISSING 被抑制。fixture 端到端
  finding 数无变化（基线仍 0）。
- NI 建议：pour region 面积对账立项探查。先钉源侧浇铜记录
  （POUR/FILL/Polygon Model 形态、层归属、轮廓点序）与 Gerber
  G36/G37 region 的对应（fixture 基线包无 region，须先找含
  浇铜的语料或构造探针包），再定面积/周长容差与多环/挖空
  （clear 极性）口径；不可判部分照 NG/NH 动态披露模式降级
  计数，不直接按面积差报 finding。
