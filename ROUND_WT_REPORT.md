# Round WT 报告（queue H step 221）

基线 `7b92db4`。三面实质复核：KiCad
footprint zone_connect/thermal_width/
thermal_gap/net_tie_pad_groups/
duplicate_pad_numbers_are_jumpers/
private_layers/allow_soldermask_
bridges/embedded_fonts 值槽完整性披露 +
板框 Edge.Cuts gr_text/fp_text at/
effects 节点必备性披露 + check3 anchor
rect 与 gr_rect fill none 偏移舌形
gap。追加 WS 交叉验证窄残留四项（§4）。

## 1. footprint zone/thermal/tie/private 值槽

合成证明改前真洞：WQ 只核子节点名，
八节点值槽畸形 `(zone_connect bogus
extra)`、`(thermal_width -1)`、
`(thermal_gap)`、`(net_tie_pad_groups
(bogus))`、`(duplicate_pad_numbers_
are_jumpers maybe)`、`(private_layers
123)`、`(allow_soldermask_bridges
maybe)`、`(embedded_fonts maybe)`
整段静默 footprint_unknown 为零——
覆铜连接/热焊盘/跳线/私有层声明偏差
无从归因。

现逐项计 `footprint_unknown_count` 同
账：zone_connect 只认单 0-3 整数模式，
thermal_width/thermal_gap 只认单非负
有限数，net_tie_pad_groups 只认一至多
非空字符串组，private_layers 只认一至
多非空非数值层名字符串，duplicate_
pad_numbers_are_jumpers/allow_
soldermask_bridges/embedded_fonts 只
认裸声明或单 yes/no（同 locked 口径）；
缺槽/畸形计一、多余逐个计，八节点重
复均计一且内部照核。绑定口径不变
（attr 内 allow_soldermask_bridges 旗
标另账 VR，不双计）。

## 2. gr_text/fp_text at/effects 必备性

合成证明改前真洞：WA/WB/WE 只核在场
at 值槽与 effects 内部，节点整体缺失
整段静默——`(gr_text "hi" (layer
"Edge.Cuts"))` 条数一、unknown 零，
位置/字体声明偏差无从归因（KiCad 写
出形态恒含 at/effects，dimension 嵌
套 gr_text 同口径）。

现缺失逐个计一入
`board_edge_unknown_count` 同账（gr/fp
同口径）：缺两节点计二、只 at 缺
effects 计一；空节点在场不计缺失只计
值槽畸形，重复 at 计一且内部照核；非
Edge.Cuts 不计数。WQ 的 dimension 层
嵌套 effects 必备性循环归并删除防双
计（标注层统一计，显式非板框嵌套整段
不核、gr_text 整体缺失只计缺 gr_text
一，口径不变）。既有 fixture 补合法
effects（WI hide/WI cross/WJ hide）或
计数随必备性更新（WA fp_text 缺
effects +1、WA gr_text 文本缺失案
+1、WA/VZ gr_text 缺 effects +1、WE
嵌套缺 at 0→1、WS 空 gr_text 计二→
计三，注明）。

## 3. anchor rect × gr_rect fill none 偏移

几何 sound pin 锁定（VF 只 pin 居中
面、WS 为 gr_circle 偏移面）：矩锚
30x10（x-15..15/y-5..5）+ SW 斜偏移
空心矩框 (-40,-30)..(-20,-10) 描边宽
2（外廓 -41..-19/-31..-9、内腔
-39..-21/-29..-11，框分解四边
Polygon + 四角 Circle 圆角帽），框左/
框底/锚右/锚顶/锚底舌尖精确 0.5，锚
SW 角对角舌锚角主导精确 0.5，框心腔
舌精确 7.0（腔内无幻影铜），锚角内舌
负 gap；宽描边 4 外扩腔缩框左舌尖仍
0.5、框心腔舌 6.0，零宽 fill none 只
剩矩一 Polygon、零宽 solid 成矩对照，
旋转 90° 矩转竖框随转。元素 type/角
帽圆心半径/外廓极值逐项断言，文件解
析零 unknown 九元素。

## 4. WS 交叉验证窄残留四项

1. path/sheetname/sheetfile 纯数值文本
   合法口径：WS 注释已明示不收紧，本
   轮逐槽 pin（"123"/"456"/"789" 零
   计数）。
2. opacity 负数/多槽补 pin：负一、多
   槽 extra 一，共二（超一与 1 合法已
   WS pin）。
3. property 值槽列表/缺失分账补 pin：
   各计冲突账一，footprint_unknown 不
   双计（名槽列表已 WS pin）。
4. pad shape 缺失与 malformed 账分工
   注释 + pin：头槽不足四整焊盘丢弃计
   malformed_footprint_pad 一不入
   pad_unknown；shape 槽在场畸形（未
   知标量/列表占位）计 pad_unknown 一
   不入 malformed，两账不双计。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无 malformed/
unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先清
`/tmp/gtverify`，TMPDIR 指定）：check1 51
/ check2 69 / check3 144→145 / check4 132
/ kicad 137→140，总函数 745→749，
coverage audit rc=0。结案门：提交版树
`git archive 1fd52aa` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WU 提案

KiCad footprint clearance/margins/
solder_mask_margin/solder_paste_
margin/solder_paste_margin_ratio 值槽
完整性披露（重复/畸形/多余 token 逐
项计数）+ 板框 Edge.Cuts dimension
format/style 内部必备槽完整性披露
（units/thickness 等随节点必备性）+
check3 anchor rect 与 gr_arc fill none
偏移舌形 gap，三面实质复核。
