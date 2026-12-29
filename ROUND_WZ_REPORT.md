# Round WZ 报告（queue H step 227）

基线 `7e134e4`。三面实质复核：KiCad
footprint pad chamfer_ratio/chamfer/
die_length 值槽完整性披露 + 板框
gr_poly/fp_poly pts 内部 xy 完整性披露
+ check3 anchor rect 与 gr_arc fill
solid 偏移舌形 gap。追加 WY 交叉验
证窄残留（§4）。

## 1. pad chamfer/die_length 值槽

合成证明改前真洞：pad 级
`(chamfer_ratio bogus extra)`、
`(chamfer)`、`(die_length)`、
负数/未知角/重复角、重复声明、列表
槽，全部静默 pad_unknown 为零——三
节点 WQ 只入白名单、值槽从未核查，
倒角与键合长度声明偏差无从归因。

现逐项计 pad_unknown：chamfer_ratio
只认单 [0,0.5] 有限数（倒角占短边
比例上限半边，0.5 合法、0.6 计一），
chamfer 只认一至四个 top_left/
top_right/bottom_left/bottom_right
角 token（空集计一、未知/列表/重复
角逐个计），die_length 只认单非负
有限数；缺槽/畸形计一、多余逐个计，
重复计一且内部照核。绑定口径不变
（不入几何判定），合法形态零计数不
虚构键。

## 2. 板框 gr_poly/fp_poly pts 内部 xy

合成证明：首 pts 畸形 xy/非 xy/arc
缺点此前已在绑定处逐项计（pin 锁
定），但 xy 多余 token、重复 pts 内
部偏差、arc 内未知/重复点/点内多余
整段静默——`(xy 0 0 extra1 extra2)`
零计数照绑，重复 pts 只计重复一，
arc 内 `(bogus 1)`/stray 零信号。

现 `_edge_unknown_subnodes` poly pts
分支逐 pts 节点审计：xy 多余 token
逐个计，重复 pts 内畸形 xy/非 xy 逐
个计（首 pts 绑定账已计不叠加），
arc 内未知子节点/裸标量/空节点逐个
计、重复几何点计一且内部照核、点内
多余逐个计、重复点畸形再计一，重复
pts 内 arc 缺点逐个计；fp_ 同账，非
板框不计数，段表绑定口径不变。

## 3. anchor rect × gr_arc fill solid 偏移

几何 sound pin 锁定（WU 为 fill none
偏移面、VL 为 fill solid 居中扇区
面）：矩锚 30x10（x-15..15/y-5..5）
+ SW 斜偏移四分之一弧 center
(-30,-20) r10 描边宽 2，实心扇区填
腔，弧东/南端帽与矩右/顶/底舌尖精
确 0.5，对角外壁舌精确 0.5，圆心舌
负 gap（WU 腔舌约 6.988 对照证实
心），扇区内舌负 gap；宽描边 4 东舌
外移至 -15.5 处 gap 仍 0.5、圆心负
gap，零宽 solid 仍成扇区（东舌
1.5、圆心负 gap，与 WU 零宽 fill
none 只剩矩对照），旋转 90° 矩转竖
弧圆心转 (20,-30) 同值。元素 type/
端帽/矩外廓极值逐项断言，文件解析
零 unknown、锚点+端帽+扇区多元素，
footprint_unknown 不虚构键。

## 4. WY 交叉验证窄残留

四项全落地：旗标只认 yes/no 注释明
示（remove_unused_layers/keep_end_
layers 值槽在场只认 yes/no，
true/false/1/0 异形态不认）；重复
pts 内部审计与点节点口径差异注释明
示（点节点重复只核坐标畸形+多余，
pts 是容器、重复内部全部偏差逐项审
计不合并）；fp_curve/非板框 pts 零
计数 pin（fp_curve 与 gr_curve 非
Edge.Cuts pts 畸形零计数，板框口径
不外溢）；(xy 0 0 extra) 叠加 pin
（curve 多余一+畸形 xy 一+几何不猜
一共三，poly 多余一+畸形 xy 一+点
不足一共三，不合并）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化
（CLI 直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；
无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0
（TMPDIR 指定、先清 /tmp/gtverify）：
check1 51 / check2 69 / check3 150→151
/ check4 132 / kicad 150→152，总函数
764→767，coverage audit rc=0。结案
门：提交版树 `git archive a14e28b` 解
包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. XA 提案

KiCad footprint pad clearance/margins/
roundrect_rratio/rect_delta 值槽完整
性披露 + 板框 dimension leader_length
与 center/radial 专属槽完整性披露 +
check3 anchor rect 与 gr_poly fill
solid 偏移舌形 gap，三面实质复核。
