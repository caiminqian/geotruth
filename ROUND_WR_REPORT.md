# Round WR 报告（queue H step 219）

基线 `b98060a`。三面实质复核：KiCad
footprint descr/tags/model 值槽完整性
披露 + 板框 Edge.Cuts dimension
height/orientation 随 type 必备性披露
+ check3 anchor oval 与 gr_line 偏移舌
形 gap。追加 WQ 交叉验证窄残留四项
（§4）与 Discovery DeepSeek 席 WM–WQ
评审真 bug 四条（§5）。

## 1. footprint descr/tags/model 值槽

合成证明改前真洞：WQ 只核子节点名，
三节点值槽畸形 `(descr 123 extra)`、
`(tags)`、`(model 42 (bogus 1)
(offset (xyz 1 x)) stray)` 整段静默
footprint_unknown 为零——封装说明/标
签/3D 模型声明偏差无从归因。

现逐项计 `footprint_unknown_count` 同
账：descr/tags 只认单字符串槽（空串
合法、纯数值文本合法不误判，缺槽/列
表槽计一、多余逐个计，重复计一且内
部照核）；model 可多节点合法（多 3D
模型）不计重复，路径只认单非空非纯
数值字符串，附属 offset/scale/rotate
只认单 `(xyz x y z)` 有限带符号三槽、
hide 只认裸声明或 yes/no、opacity 只
认单非负数，未知附属/裸标量/空节点/
重复附属逐项计、重复内部照核。绑定
口径不变。

## 2. dimension height/orientation 必备性

合成证明改前真洞：WL 只判 leader/
center/radial 专属集，aligned 缺
height、orthogonal 缺 height/
orientation、aligned/diameter 错挂专
属槽整段静默 unknown 为零——延伸线
高/方向声明偏差无从归因（KiCad 写出
形态：aligned 恒写 height，orthogonal
恒写 height+orientation，diameter 三
槽皆不写）。

现缺必备槽逐个计一、错挂槽逐个计一
入 `board_edge_unknown_count` 同账：
aligned 缺 height 一、错挂 orientation/
leader_length 逐个计，orthogonal 缺
height/orientation 逐个计、错挂
leader_length 计一，diameter 错挂三
槽逐个计；空必备槽节点存在不计缺失、
只计值槽空一，无合法 type 不猜必备
集，非 Edge.Cuts 不计数。既有
dimension fixture 补合法 height（WA/
WB/WC/WE/WF/WI/WK/WL/WM/WN/WO/WP/
WQ helper 与内联例，注明），WD 合法
aligned 去错挂两槽，WP 三类型计数随
新必备槽更新，WN 全缺四计五。

## 3. anchor oval × gr_line 偏移舌形 gap

几何 sound pin 锁定（VT 只 pin 居中宽
描边面）：横长胶囊 30x10（段 x-10..10
半径 5）+ SW 偏移水平描边线段
(-25,-12.5)-(-5,-12.5) 宽 2（矩
x-25..-5/y-13.5..-11.5、两端帽 r1），
线顶/线底/左端帽/右端帽/对角舌尖与
胶囊右端帽/顶/左端帽舌尖精确 0.5，
线心交叠舌负 gap；宽描边 4 外扩舌尖
仍精确 0.5、零宽只剩胶囊一 Polygon
（元素类型断言）、旋转 90° 线转竖随
转。元素 type/端帽心半径/矩外廓/胶
囊外廓极值逐项断言，文件解析零
unknown 四元素。

## 4. WQ 交叉验证窄残留四项

1. 数值/空 layer token 与继承分账：
   嵌套 gr_text `(layer 123)`/
   `(layer "")` 无合法层名继承
   Edge.Cuts 照核、layer 畸形计一；
   显式非板框层 + 数值/空多余 token
   整段跳过但 token 逐个计一、内部
   bogus 不计（空 token 此前跳过分支
   静默，现补计，pin）。
2. property 容器内部未知披露：合法附
   属 at/layer/effects/hide/uuid/
   show_name 逐槽核，未知附属/空节
   点/重复附属逐项计入
   footprint_unknown；额外裸标量只
   入 property 冲突账不双计（pin）。
3. reference/value/component_classes
   白名单口径核对：reference/value
   是 fp_text 类型槽与 property 名
   槽、非 footprint 子节点名，直挂
   计未知一；component_classes 为
   KiCad 新版组件类声明（一至多字
   符串类名），入白名单逐 token 核，
   缺槽/空串/列表槽逐个计、重复计
   一内部照核（pin）。
4. 未知节点整体只计一注释明示：内部
   嵌套/多余 token 不逐项展开，一节
   点一计数（代码注释 + pin）。

## 5. DeepSeek 席 WM–WQ 真 bug 四条

1. B1 margins 共享白名单过宽：重复内
   部照核共享项删 margins，改 per-
   kind 判定（只限 gr_text_box/
   fp_text_box）；非 text_box margins
   逐个计未知一，text_box 重复
   margins 计一且内部照核（pin）。
2. B2 `_trace_point` 重复计数门控于
   合法点：改重复按 N-1 独立计、内部
   畸形逐槽照计——双畸形 start 三、
   畸形+合法二、三畸形五（pin）；WM
   既有计数 9 随新口径更新为 13。
3. B3 无体节点零披露：`(segment)`/
   `(arc)`/`(via)`/`(footprint)` 此
   前被 len>=2 门整段跳过，现逐个计
   入各自 unknown 账一、不绑定（pin）。
4. B4 pad/footprint 头移位吞节点：pad
   头三槽（编号/type/shape）列表元素
   逐个计 pad_unknown、footprint 名
   槽列表计 footprint_unknown 一，移
   位标量照计不合并，焊盘照绑（pin）。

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
/ check2 69 / check3 142→143 / check4 132
/ kicad 131→134，总函数 737→741，
coverage audit rc=0。结案门：提交版树
`git archive 1273f8a` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 7. WS 提案

KiCad footprint path/sheetname/
sheetfile/autoplace_cost90/180 值槽完
整性披露（重复/畸形/多余 token 逐项
计数）+ 板框 Edge.Cuts text_box
start/end/effects 节点必备性完整性披
露 + check3 anchor rect 与 gr_circle
fill none 偏移舌形 gap，三面实质复核。
