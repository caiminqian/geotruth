# Round WQ 报告（queue H step 218）

基线 `5d29e99`。三面实质复核：KiCad
footprint 未知子节点完整性披露 + 板框
Edge.Cuts dimension effects 节点必备性
披露 + check3 anchor oval 与 gr_circle
fill none 偏移舌形 gap。追加 WP 交叉验
证窄残留四项（§4）与 Discovery Qwen
席 WI–WL 评审驳回注明（§5）。

## 1. footprint 未知子节点完整性披露

合成证明改前真洞：at/layer/property/
attr/pad/margins/clearance/fp_* 仲裁只
核已知节点，未知附属子节点 `(bogus 1)`、
裸标量 stray、空节点 `()` 整段静默，
uuid/locked/tstamp 值槽畸形零信号
（WN/WO/WP 只扩 segment/arc/via/
pad）——封装声明与实际绑定偏差无从归
因。

现逐项计新键 `footprint_unknown_count`
入披露白名单动态入 summary/scan：合法
附属 layer/at/descr/tags/property/
fp_text/fp_text_box/fp_line/fp_arc/
fp_rect/fp_circle/fp_poly/fp_curve/
pad/model/attr/uuid/locked/tstamp/
path/sheetname/sheetfile/autoplace_
cost90/autoplace_cost180/solder_mask_
margin/solder_paste_margin/solder_
paste_margin_ratio/clearance/zone_
connect/thermal_width/thermal_gap/
net_tie_pad_groups/duplicate_pad_
numbers_are_jumpers/private_layers/
allow_soldermask_bridges/embedded_
fonts，未知子节点/裸标量/空节点逐个
计，uuid 只认单非空非数值字符串、
locked 只认裸声明或 yes/no、tstamp
只认单 token，值槽畸形计一、多余
token 逐个计，重复 uuid/locked/
tstamp 计一且内部照核。已知节点重复/
畸形已在各自仲裁账计不叠加；头槽封装
名不在此核（空白/非字符串另账 VK）；
绑定口径不变。

## 2. dimension effects 节点必备性

合成证明改前真洞：嵌套 gr_text 的
effects 只核在场时内部偏差，节点整体
缺失整段静默 unknown 为零——无字体/对
齐声明的尺寸标注文本偏差无从归因
（KiCad 规范 dimension 嵌套 gr_text 恒
写 effects，同 WM/WN/WO/WP format/
style/gr_text/layer/uuid/type/pts 必备
性口径）。

现受核嵌套 gr_text（无 layer 继承
dimension 的 Edge.Cuts，或任一 layer
token 为 Edge.Cuts）缺 effects 逐个计
一入 `board_edge_unknown_count` 同账；
显式非 Edge.Cuts 层整段不核口径不变，
gr_text 整体缺失只计缺 gr_text 一不叠
加 effects，空 effects 在场只计内部空
一，重复 gr_text 各自判（重复计一在
位），非 Edge.Cuts dimension 不计数，
条数/段表不变。既有 dimension fixture
嵌套 gr_text 补合法 effects（WA/WB/WC/
WE/WF/WK/WL/WM/WN/WO/WP helper 与内
联例，注明），断言口径不变。

## 3. check3 anchor oval × gr_circle fill none 偏移舌形 gap

几何 sound pin 锁定（WO 只 pin fill
solid 偏移面）：横长胶囊 30x10（段
x-10..10 半径 5）+ SW 斜偏移空心圆环
center (-20,-10) r10 描边宽 2（外缘
r11、内缘 r9），环左/环底/对角舌尖与
胶囊右端帽/顶/底舌尖精确 0.5，环心
孔舌精确 7.0（fill none 不成面、无幻
影铜），胶囊左端帽与环交叠舌负 gap；
宽描边 4 外扩孔缩（环心孔舌精确
6.0）、零宽 fill none 只剩胶囊一
Polygon（元素类型断言）、零宽 solid
成盘对照、旋转 90° 胶囊转竖环随转。
元素 type/环心/外缘半径/胶囊外廓极值
逐项断言，文件解析零 unknown 两元素。

## 4. WP 交叉验证窄残留四项

1. pad allowed 补 chamfer_ratio/chamfer
   并核 offset/die_length 合法性：
   chamfer_ratio/chamfer（倒角矩形焊
   盘恒写）与 die_length（键合焊盘）合
   法入白名单零计数 pin；offset 只在
   drill 内合法，pad 直挂 `(offset ...)`
   计 pad_unknown 一 pin。
2. 短 pad pin：`(pad "1")`/`(pad)` 不
   崩、整焊盘丢弃 malformed 各计一、
   无绑定、footprint_unknown 零计数。
3. 裸标量 type 双计口径注释：头槽 type
   裸标量只入 VR type 账、头后裸标量
   只入 pad_unknown 账，同一 token 不
   双计；头后裸标量形如 type 名亦只计
   pad_unknown 一（pin）。
4. 「全类型 pts」注释收紧：有合法 type
   时各类型 pts 缺失计一，无合法 type
   不判 pts 必备性，「全类型」不含无合
   法 type 情形（代码注释落位）。

## 5. Discovery Qwen 席 WI–WL 评审驳回注明

Qwen3.8-Flash 席 WI–WL 评审
NEEDS_WORK，但附件截断（80K/102K）
且文件名幻觉（kicad_pcb.py，仓内无此
文件）。其 R1/R3 与现行计数核对驳回：
pad_size_unknown_count 自 WG 起在位
逐项计数、layer 全 token 遍历自 WI 起
在位（标注 layer 全 token 判定与多余
token 同账），指控与现行代码不符，系
截断附件所致；不新增代码。

## 6. 零案例对账与测试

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
/ check2 69 / check3 141→142 / check4 132
/ kicad 129→131，总函数 734→737，
coverage audit rc=0。结案门：提交版树
`git archive 66cf459` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 7. WR 提案

KiCad footprint descr/tags/model 值槽
完整性披露（重复/畸形/多余 token 逐项
计数）+ 板框 Edge.Cuts dimension
height/orientation 随 type 必备性完整
性披露 + check3 anchor oval 与 gr_line
偏移舌形 gap，三面实质复核。
