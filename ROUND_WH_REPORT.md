# Round WH 报告（queue H step 209）

基线 `c9d67ff`。三面实质复核：KiCad
pad net 声明仲裁（重复节点/畸形 net id/
网名披露）+ 板框 Edge.Cuts fp_text_box
标注未知子节点与内部畸形完整性披露 +
check3 anchor circle 与 gr_rect fill
none 舌形 gap。

## 1. pad net 声明仲裁

合成证明改前真洞：只取首个 `(net ...)`
节点——重复节点静默丢弃，畸形首节点
`(net bogus) (net 1 "GND")` 阻断后续合
法致网名成 None（异网短路/间距判定按
无网铜处理假绿），小数 id 1.9 经 float
截断静默绑 net 1、负 id -1 照绑声明名
（网归属被改写零信号），未知 id 99 绑
幻影网名或无名成 None 全零信号。

现按文档序首合法 id 胜，逐项计新键
`pad_net_unknown_count` 入披露白名单动
态入 summary/scan：id 只认非负整数值
（1.0/1e2 整数值形态无歧义照绑），畸
形 id 计一不绑定不阻断后续合法（多余
token 逐个同计），重复节点计一且内部
照核（未知 id 另计一，多余/内联名冲突/
空白形态经 `_net_name` 计 netclass
unknown 同账不叠加），未知 id 计一、内
联名照绑保守入判定；缺节点为未连接焊
盘合法形态不计数（同 net 0 空名口径），
无名 `(net 1)` 回退网表声明名照常。

## 2. 板框 fp_text_box 标注披露

合成证明改前真洞：footprint 内
Edge.Cuts 上 `(fp_text_box ...)` 整段
静默，标注条数与未知子节点均零信号
（合法形态与 `(bogus 1)` 畸形形态同为
零，WG 只扩顶层 gr_text_box），与板框
段混写时完整性无从归因。

现逐条计 `board_edge_text_count` 披露
（同 fp_text 口径，不入段表），未知逐
项计 `board_edge_unknown_count` 同账：
合法附属 start/end/layer/uuid/effects/
render_cache/hide，首裸标量为文本（缺
失计一、多余逐个计），角点 x/y 只认有
限带符号数逐槽计、重复计一且内部照
核，effects/uuid/layer 内部同既有标注
口径；非 Edge.Cuts 文本框不计数。

## 3. check3 anchor circle × gr_rect fill none 舌形 gap

几何 sound pin 锁定（WG 只 pin gr_poly
fill none、WC gr_rect fill solid）：锚
点圆短边半径 5、矩形舌 x9..25、y-4..4
描边宽 4 环带外扩 2（外 x7..27/
y-6..6、腔 x11..23/y-2..2，锚点+四边
胶囊共九元素），腔心 (17,0) 半径 2 与
腔内壁双相切 gap 0（fill none 腔内无
幻影铜）、舌右/上外壁舌尖精确 0.5、锚
点圆顶舌尖 0.5、环带内负 gap、舌角胶
囊对角重叠 gap -1.5（圆角不外扩成方
角幻影铜）；反序角点同环；零宽 fill
none 只剩锚点、零宽 solid 成面两元素
对照；旋转 90° 环转上方腔心双相切随
转、顶舌精确 0.5；文件解析 anchor
circle + gr_rect fill none 零 unknown、
九元素。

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
/ check2 69 / check3 132→133 / check4 132
/ kicad 108→110，总函数 704→707，
coverage audit rc=0。结案门：提交版树
`git archive 461e89d` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 5. WI 提案

KiCad via net 声明仲裁（重复节点/畸形
net id/网名披露）+ 板框 Edge.Cuts
gr_text/fp_text hide 值槽畸形完整性披露
+ check3 anchor oval 与 gr_rect fill
none 舌形 gap，三面实质复核。
