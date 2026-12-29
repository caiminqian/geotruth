# Round WS 报告（queue H step 220）

基线 `3fc91e9`。三面实质复核：KiCad
footprint path/sheetname/sheetfile/
autoplace_cost90/180 值槽完整性披露 +
板框 Edge.Cuts text_box start/end/
effects 节点必备性披露 + check3 anchor
rect 与 gr_circle fill none 偏移舌形
gap。追加 WR 交叉验证窄残留三项（§4）
与 Discovery Kimi 席空节点崩溃指控
处置（§5）。

## 1. footprint path/sheet/autoplace 值槽

合成证明改前真洞：WQ 只核子节点名，
五节点值槽畸形 `(path 123 extra)`、
`(sheetname)`、`(sheetfile (bogus))`、
`(autoplace_cost90 bogus extra)`、
`(autoplace_cost180 -5)` 整段静默
footprint_unknown 为零——原理图层级
归属/自动布局代价声明偏差无从归因。

现逐项计 `footprint_unknown_count` 同
账：path/sheetname/sheetfile 只认单字
符串槽（空串/纯数值文本合法不误判，
同 descr 口径，缺槽/列表槽计一、多余
逐个计），autoplace_cost90/180 只认单
非负有限数（缺槽/畸形/负数计一、多
余逐个计）；五节点重复均计一且内部
照核。绑定口径不变。

## 2. text_box start/end/effects 必备性

合成证明改前真洞：WG/WH 只核在场角
点值槽与 effects 内部，节点整体缺失
整段静默——`(gr_text_box "hi" (layer
"Edge.Cuts"))` 条数一、unknown 零，
外廓/字体声明偏差无从归因（KiCad 写
出形态恒含 start/end/effects）。

现缺失逐个计一入
`board_edge_unknown_count` 同账（gr/fp
同口径）：缺三节点计三、只 start 缺
end/effects 计二；空节点在场不计缺失
只计值槽畸形，重复 start 计一且内部
照核；margins 可选不虚构（WM 明示），
非 Edge.Cuts 不计数。既有 text_box
fixture 补合法 effects（WI/WN/WM 合法
形态）或计数随缺 effects 更新（WG/WH
未知/角点/文本缺失案各 +1，注明）。

## 3. anchor rect × gr_circle fill none 偏移

几何 sound pin 锁定（WA 只 pin fill
solid 居中面、WQ 为 anchor oval 偏移
面）：矩锚 30x10（x-15..15/y-5..5）+
SW 斜偏移空心圆环 center (-20,-10)
r10 描边宽 2（外缘 r11、内缘 r9），
环左/环底/对角舌尖与矩右/顶/底舌尖
精确 0.5，环心孔舌精确 sqrt(50)-2
（矩 SW 角距环心 sqrt(50) 主导、非
oval 面 7.0，孔内无幻影铜），矩角内
舌负 gap；宽描边 4 外扩环左舌尖仍
0.5、环心孔舌仍矩角主导，零宽 fill
none 只剩矩一 Polygon（元素类型断
言）、零宽 solid 成盘对照，旋转 90°
矩转竖环随转。元素 type/环心/外缘半
径/矩外廓极值逐项断言，文件解析零
unknown 两元素。

## 4. WR 交叉验证窄残留三项

1. pad 头三槽畸形标量取值：shape 未知
   标量整焊盘无铜此前静默，现计
   pad_unknown 一（大小写不敏感同绑定
   口径，列表槽已计不叠加）；编号纯空
   白计一、空串无名焊盘合法零计；type
   未知只入 VR type 账不双计（pin）。
2. opacity 上限收紧：只认单 [0,1] 数，
   超一与负数/畸形同计一，1 合法零计
   （pin）。
3. property 头槽列表占位分账注释：名/
   值槽列表或缺失计冲突账一（VL），容
   器内部核只查 sub[3:] 不双计，移位
   附属占名槽整节点只计冲突一内部不深
   核（注释 + pin）。

## 5. Kimi 席空节点崩溃指控处置

指控 dimension 空 `(type)` 节点
IndexError（sub[1] 无 len 守卫）。现行
树实测不崩：首合法 type 扫描自 WL 起
带 `len(sub) > 1` 守卫，指控对现行树
不成立。空必备节点全形态 pin 锁定：
合法 dimension 逐一换空节点，type/
height/layer/uuid/pts/format/style 与
嵌套 gr_text 内 effects 各计一，gr_text
空计二，不崩不静默。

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
/ check2 69 / check3 143→144 / check4 132
/ kicad 134→137，总函数 741→745，
coverage audit rc=0。结案门：提交版树
`git archive 5c3ea22` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 7. WT 提案

KiCad footprint zone_connect/thermal_
width/thermal_gap/net_tie_pad_groups/
duplicate_pad_numbers_are_jumpers/
private_layers/allow_soldermask_
bridges/embedded_fonts 值槽完整性披露
（重复/畸形/多余 token 逐项计数）+
板框 Edge.Cuts gr_text/fp_text at/
effects 节点必备性完整性披露 + check3
anchor rect 与 gr_rect fill none 偏移舌
形 gap，三面实质复核。
