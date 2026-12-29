# Round WD 报告（queue H step 205）

基线 `69259a0`。三面实质复核：KiCad
footprint layer 声明仲裁（重复节点/畸形
层名/未知层披露）+ 板框 dimension
type/pts/height/orientation/leader_length
值槽畸形完整性披露 + check3 anchor oval
与 gr_rect fill solid 舌形 gap。

## 1. footprint layer 声明仲裁

合成证明改前真洞：只取首个 `(layer ...)`
节点原样 `str()` 绑定——重复节点静默丢
弃，空首节点阻断后续合法致 layer 为空，
空白 `" B.Cu "` 不判镜像（pad/fp 板框变
换错侧），未知/非铜层名照绑，数值 token
强转成 `"31"`，多余 token 与缺节点零信
号。

现按文档序首合法铜层名胜（标准
F.Cu/B.Cu/InN.Cu 形态，板层表未列不阻断
侧别判定），逐项计新键
`footprint_layer_unknown_count` 入披露白
名单动态入 summary/scan：畸形/未知/非铜
不绑定不阻断后续合法（空/未知首节点后
B.Cu 照绑照判镜像），重复节点计一且内
部未知/多余另行逐项计，层名空白去空白
绑定并计数，多余 token 逐个计，缺节点
计一 layer 为空不猜侧。

## 2. 板框 dimension 值槽披露

合成证明改前真洞：WA/WC 只核子节点名
与 format/style 内部，
`(type bogus extra)`、`(pts (bogus 1 2)
stray)`、`(height bogus)`、
`(orientation x y)`、`(leader_length -1)`
整段静默 unknown 为零，标注几何声明偏
差无从归因。

现逐项计 `board_edge_unknown_count` 同
账，条数/段表不变，非 Edge.Cuts
dimension 不计数：type 只认单合法类型名
（aligned/orthogonal/leader/center/
radial/diameter），pts 只认 1-3 个
`(xy x y)` 有限点（畸形子项逐个计、空
计一、超三逐个计），height/orientation
只认单有限带符号数，leader_length 只认
单非负数；缺槽/多余逐槽计，重复节点计
一且内部照核。槽缺失不计
（height/orientation/leader_length 随
type 而定，不虚构必备槽）。

## 3. check3 anchor oval × gr_rect fill solid 舌形 gap

几何 sound pin 锁定（VW pin 横长胶囊居
中矩形；本轮扩竖长胶囊+偏移实心矩间隙
带）：竖长 oval 10x30 胶囊长轴竖直，偏
移矩 (9,-10)-(29,10) 间隙带 x5..9 双相
切 gap 0、矩右/上/角对角舌尖精确 0.5、
胶囊顶尖舌尖 0.5、矩内负 gap（实心不
挖腔）；宽描边 4 外扩舌尖仍 0.5、间隙
带被吞没负 gap；零宽 solid 成矩两元素、
fill none 零宽只剩胶囊；反序角点同矩；
旋转 90° 胶囊转横、矩转上方，间隙带双
相切随转；文件解析竖长 anchor oval +
gr_rect fill solid 零 unknown、锚点+矩两
元素。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，
四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先清
`/tmp/gtverify`，TMPDIR 指定）：check1 51
/ check2 69 / check3 128→129 / check4 132
/ kicad 100→102，总函数 692→695，
coverage audit rc=0。结案门：提交版树
`git archive 3307d22` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 5. WE 提案

KiCad footprint at 声明仲裁（重复节点/
畸形坐标/角度/多余 token 披露）+ 板框
dimension uuid 与嵌套 gr_text at 值槽畸
形完整性披露 + check3 anchor circle 与
gr_circle fill solid 舌形 gap，三面实质
复核。
