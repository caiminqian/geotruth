# Round RI 报告（队列 H step 80）

基线 HEAD 17772a3（Round RH 报告）。代码提交 60f49a0
（本报告单独提交，no push）。范围：RH §4 候选 (a)——
step-repeat 展开的 drawn 段 / region 环同款溢出 inf 审计；
(b)(c)(d) 留后续轮，RH 已提交代码未改。

## 1. 逐站点审计（修复前行号，实测 pin）

- L2640 起 drawn 段展开：**真洞**。RH 只过滤了 pad 端点/
  via 点，drawn 段 start/end 加偏移后无有限守卫。有限基段
  (0,0)-(2,0) + 步距 1e308、X 重复 3 时偏移本身溢出
  （2*1e308=inf），第 3 实例段 (inf,0)-(inf,0) 进
  `drawn_track_segments`，`bbox_mm` 带 inf；基段一端 1e308
  时展开段 (inf,1)-(1e308,1) 进 track 匹配并产出
  `GERBER_TRACK_EXTRA` finding（x=inf、detail 带 inf）。
  弧段同路（center_offset 为相对圆心、不随平移溢出，
  本身安全）。
- L2675 起 dark region 环展开：**真洞**。环点加偏移无
  有限守卫，同款构造下 inf 环进 `regions`，
  `region_count` 与 `step_repeat_expanded_region_count`
  把 inf 实例计入，pour 对账 `gerber_region_count` 含
  inf 环（按 degenerate 披露，无 finding，但计数污染）。
  环点部分溢出（部分 inf、部分有限）同样整环入账。
- 已守卫 pin：pad 端点/via 点的 RH 过滤对偏移本身溢出
  同样有效（X 重复 3、步距 1e308 时只入账有限实例）；
  clear region 不展开（溢出步距下无 inf clear 环、
  未展开计数不变）；实例数/pitch 入账与展开几何无关、
  口径不变。当前路径溢出实测为 inf（基点/步距经
  `_decode_axis` 与参数解析有限守卫，nan 不可达），
  守卫用 `math.isfinite` 同拒 nan。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py` step-repeat 展开两处：
- drawn 段：任一端点展开非有限时整段不记录（不猜坐标，
  同 RH 口径），同实例有限段照常保留、逐段判；
  `step_repeat_expanded_track_segment_count` 随实际入账。
- dark region：任一环点展开非有限时整 region 不记录
  （不保留残环猜几何），同实例有限 region 照常保留、
  逐个判；`region_count` 与展开计数随实际入账。
- 实例数入账不变；弧边/段 center_offset 相对量原样保留。

`tests/test_check4.py`：新增
`test_step_repeat_drawn_region_expansion_reject_non_finite`
（drawn 偏移溢出整段丢弃 + bbox/finding 无 inf、单端点
溢出整段丢弃、同实例混合逐段判、弧段同口径 +
center_offset pin、正常展开回归；region 偏移溢出整环
丢弃 + region_count/pour 计数随实际入账、环点部分溢出
整环丢弃、同实例混合逐个判、正常展开回归、clear
不展开 pin；pad/via 偏移溢出 RH 守卫 pin）。
plain runner 计数自动汇总，48→49。

## 3. 测试（plain runner，TMPDIR=/tmp/gtverify PYTHONPATH=src）

全绿（均 rc=0）：check1 22、check2 49、check3 54、
check4 49、kicad 13、report_html 21 PASS、inject 15 PASS、
attribute 17 PASS、check4 coverage audit 72 全过 rc=0
（该文件无 plain runner 入口，逐个调用 test_* 核验）。
与基线计数对账：仅 check4 +1（本轮新增 pin 测试），余不变。

## 4. 下轮提案（step 81 候选方向）

step-repeat 展开四路（pad/via/drawn/region）溢出审计
至此收官；自 RH §4 余项选 (b)：parse_gerber D 码
`int(match.group(1))` 超长编号未捕获 ValueError
（同 RG/RH 的 int 上限类，站点未扫完）。其后 (c) CLI
`_parse_tolerance` 放行 inf/nan 后 `check_production`
的 ValueError 裸抛 traceback，应归 rc=2 用法错误；
(d) 转 check1/2/3 或源 PCB token float 站点
（check4 L1671/L1781 等）同款审计。
两提交，no push。
