# Round WG 报告（queue H step 208）

基线 `5ebbd36`。三面实质复核：KiCad
pad size 声明仲裁（重复节点/畸形尺寸/缺
分量/多余 token 披露）+ 板框 Edge.Cuts
gr_text_box 标注未知子节点与内部畸形完整
性披露 + check3 anchor circle 与
gr_poly fill none 舌形 gap。

## 1. pad size 声明仲裁

合成证明改前真洞：只取首个 `(size ...)`
节点——重复节点静默丢弃，畸形首节点
`(size bogus 2)` 阻断后续合法致整焊盘铜
消失（malformed pad 只计一、尺寸声明偏
差不可归因），多余 token、缺节点、缺分
量、负值全零信号。

现按文档序首合法双分量胜，逐项计新键
`pad_size_unknown_count` 入披露白名单动态
入 summary/scan：分量缺失/畸形/负值/超
界逐槽计且不绑定不阻断后续合法（畸形
首节点后合法照绑），多余 token 逐个计，
重复节点计一且内部逐项照核，空节点双
分量计二，缺节点计一；无合法尺寸时整
焊盘仍按 malformed 丢弃不猜尺寸。零尺
寸同既有 `_size_mm` 非负口径合法绑定。

## 2. 板框 gr_text_box 标注披露

合成证明改前真洞：Edge.Cuts 上
`(gr_text_box ...)` 整段静默，标注条数
与未知子节点均零信号（合法形态与
`(bogus 1)` 畸形形态同为零），与板框段
混写时完整性无从归因。

现逐条计 `board_edge_text_count` 披露
（同 gr_text 口径，不入段表），未知逐项
计 `board_edge_unknown_count` 同账：合法
附属 start/end/layer/uuid/effects/
render_cache，首裸标量为文本（缺失计
一、多余逐个计），角点 x/y 只认有限带
符号数逐槽计、重复计一且内部照核，
effects/uuid/layer 内部同既有标注口径；
非 Edge.Cuts 文本框不计数。

## 3. check3 anchor circle × gr_poly fill none 舌形 gap

几何 sound pin 锁定（WF 只 pin fill
solid、VR 锚点 oval）：锚点圆短边半径
5、矩形舌 x9..25、y-4..4 描边宽 4 环
带外扩 2（外 x7..27/y-6..6、腔
x11..23/y-2..2，锚点+四边胶囊共九元
素），腔心 (17,0) 半径 2 与腔内壁双相
切 gap 0（fill none 腔内无幻影铜）、舌
右/上外壁舌尖精确 0.5、锚点圆顶舌尖
0.5、环带内负 gap、舌角胶囊对角重叠
gap -1.5（圆角不外扩成方角幻影铜）；反
序点同环；零宽 fill none 只剩锚点、零
宽 solid 成面两元素对照；旋转 90° 环转
上方腔心双相切随转、顶舌精确 0.5；文
件解析 anchor circle + gr_poly fill
none 零 unknown、九元素。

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
/ check2 69 / check3 131→132 / check4 132
/ kicad 106→108，总函数 701→704，
coverage audit rc=0。结案门：提交版树
`git archive 548652b` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 5. WH 提案

KiCad pad net 声明仲裁（重复节点/畸形
net id/网名披露）+ 板框 Edge.Cuts
fp_text_box 标注未知子节点与内部畸形完
整性披露 + check3 anchor circle 与
gr_rect fill none 舌形 gap，三面实质复
核。
