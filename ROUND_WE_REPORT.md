# Round WE 报告（queue H step 206）

基线 `b708302`。三面实质复核：KiCad
footprint at 声明仲裁（重复节点/畸形坐
标/角度/多余 token 披露）+ 板框
dimension uuid 与嵌套 gr_text at 值槽畸
形完整性披露 + check3 anchor circle 与
gr_circle fill solid 舌形 gap。

## 1. footprint at 声明仲裁

合成证明改前真洞：只取首个 `(at ...)`
节点——重复节点静默丢弃，畸形首节点
`(at bogus 10)` 阻断后续合法致原点回退
(0,0) 整封装错位，畸形角度静默回 0，
多余 token、缺节点、缺分量、超界坐标
全零信号。

现按文档序首合法坐标胜，逐项计新键
`footprint_at_unknown_count` 入披露白名
单动态入 summary/scan：坐标分量缺失/
畸形/超界逐槽计且不绑定不阻断后续合
法（畸形首节点后合法照绑），角度畸形
计一回 0 坐标照绑，多余 token 逐个
计，重复节点计一且内部逐项照核，空节
点双分量计二，缺节点计一原点 (0,0)
角度 0 不猜。

## 2. 板框 dimension uuid 与嵌套 gr_text at 值槽披露

合成证明改前真洞：WA/WC/WD 只核子节
点名与 format/style/五值槽内部，
`(uuid)`、`(uuid 12345)`、`(uuid "x"
extra)` 与嵌套 gr_text `(at bogus 2)`、
`(at 1 2 90 extra)` 整段静默 unknown
为零；重复 uuid/at/嵌套 gr_text 只计重
复一、内部畸形整段跳过。

现逐项计 `board_edge_unknown_count` 同
账，条数/段表不变，非 Edge.Cuts
dimension 不计数：uuid 只认单非空非数
值字符串 token（缺值/空/纯数值计一、
多余逐个计，同口径覆盖 gr_text/fp_text
uuid），标注 at（嵌套 gr_text 及顶层
gr_text/fp_text）x/y 只认有限带符号数
逐槽计、角度可选只认有限带符号数、多
余逐个计；重复 uuid/at/gr_text 计一且
内部照核。at 节点缺失不计，不虚构必备
槽（同 WD dimension 值槽口径）。

## 3. check3 anchor circle × gr_circle fill solid 舌形 gap

几何 sound pin 锁定（VD pin fill none
描边、WA 锚点 rect）：锚点圆短边半径
5、实心盘心 (19,0) r10，间隙带 x5..9
舌心 (7,0) 半径 2 双相切 gap 0、盘
右/上/对角舌尖精确 0.5、锚点圆顶/对
角舌尖 0.5、盘内负 gap（实心不挖
腔）；宽描边 4 外扩 r12 舌尖仍 0.5、
间隙带被吞没负 gap；零宽 solid 成盘两
元素、fill none 零宽只剩锚点；旋转
90° 盘转上方顶舌 0.5、间隙带双相切随
转；文件解析 anchor circle + gr_circle
fill solid 零 unknown、锚点+盘两元素。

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
/ check2 69 / check3 129→130 / check4 132
/ kicad 102→104，总函数 695→698，
coverage audit rc=0。结案门：提交版树
`git archive 3d6e497` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 5. WF 提案

KiCad pad at 声明仲裁（重复节点/畸形坐
标/角度/多余 token 披露）+ 板框
dimension render_cache 内部畸形完整性披
露 + check3 anchor circle 与 gr_poly
fill solid 舌形 gap，三面实质复核。
