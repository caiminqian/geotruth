# Round WU 报告（queue H step 222）

基线 `08f9e6d`。三面实质复核：KiCad
footprint clearance/margins/solder_
mask_margin/solder_paste_margin/
solder_paste_margin_ratio 值槽完整性
披露 + 板框 Edge.Cuts dimension
format/style 内部必备槽完整性披露 +
check3 anchor rect 与 gr_arc fill none
偏移舌形 gap。追加 WT 交叉验证窄残
留三项（§4）。

## 1. footprint clearance/margins/余量值槽

合成证明改前真洞：margins 不在
footprint 白名单，合法 `(margins 0.1
0.2 0.3 0.4)` 反计 footprint_unknown
一、畸形 `(margins bogus)` 同计一无槽
级归因；clearance/三余量多余 token
整项只计一（`(clearance 0.2 0.3 0.4)`
计一），已绑定后重复内部畸形整段跳
过（`(clearance 0.2) (clearance bogus
extra)` 只计重复一）——边距/间距默认
声明偏差无从逐项归因。

现 margins 入白名单逐槽核（同
text_box margins 口径 WM）：四边距只
认有限非负数逐槽计（空节点四槽全缺
计四），多余逐个计，重复计一且内部
照核，缺失不计（可选节点不虚构必
备）。clearance/三余量重复计一且内
部照核：缺槽/畸形首槽计一、多余逐
个计入各自 unknown 账；绑定仍只认
单合法槽首合法胜（多余在场不绑定，
VX/VY 口径不变，畸形首声明不阻断后
续合法）。既有 fixture 计数更新注明：
VX 重复 bogus 余量 1→2（重复一+畸形
一）。

## 2. dimension format/style 内部必备槽

合成证明改前真洞：WC 只核在场槽值，
format 无 units（`(format (prefix
"P"))`）、style 无 thickness
（`(style (arrow_length 1))`）整段静
默 edge_unknown 为零——单位/线宽声明
偏差无从归因。

现非空 format 缺 units 计一、非空
style 缺 thickness 计一入
board_edge_unknown_count 同账（空节
点已计一不叠加，重复节点逐个判）；
其余槽可选不虚构（KiCad 写出形态恒
含 units/thickness，旧版/第三方缺槽
计披露 unknown 非 finding，同 WM 版
本口径），非 Edge.Cuts 不计数。既有
fixture 计数更新注明：WI 串槽两案
2→3（串槽未知一+缺另一节点一+缺必
备槽一）。

## 3. anchor rect × gr_arc fill none 偏移

几何 sound pin 锁定（VL 只 pin 居中
扇区、WN 为 oval 偏移面）：矩锚
30x10（x-15..15/y-5..5）+ SW 斜偏移
四分之一弧带 center (-30,-20) r10
描边宽 2（环带 r9..11，fill none 不
填扇区内腔），弧带东/南端帽与矩锚
右/顶/底舌尖精确 0.5，对角外壁采样
弦面 gap 约 0.502（弦高差约
0.0017），圆心腔舌约 6.988 无幻影填
腔，弧带内舌负 gap；宽描边 4 东舌仍
0.5、圆心腔舌约 5.988，零宽 fill
none 只剩矩一 Polygon、零宽 solid
成扇区对照，旋转 90° 矩转竖弧带随
转。元素 type/端帽圆心半径/锚外廓
逐项断言，文件解析零 unknown。

## 4. WT 交叉验证窄残留三项

1. zone_connect 整值形态口径明示：
   1.0/1e0 同 dimension 整数槽口径合
   法不收紧，注释明示 + pin。
2. net_tie_pad_groups 数值 token 口径
   明示：纯数值 token 为组名文本合法
   （同 descr 纯数值文本口径），注释
   明示 + pin。
3. 旗标首槽畸形+多余组合 pin：
   embedded_fonts/allow_soldermask_
   bridges `(maybe extra)` 各计畸形
   一+多余一。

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
/ check2 69 / check3 145→146 / check4 132
/ kicad 140→142，总函数 749→752，
coverage audit rc=0。结案门：提交版树
`git archive 4eac639` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WV 提案

KiCad footprint pad options/primitives
内部必备槽完整性披露（anchor/primitives
随 custom 必备性）+ 板框 Edge.Cuts
gr_arc/gr_circle stroke/fill 节点必备
性披露 + check3 anchor rect 与 gr_poly
fill none 偏移舌形 gap，三面实质复核。
