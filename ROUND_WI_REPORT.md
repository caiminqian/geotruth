# Round WI 报告（queue H step 210）

基线 `360b312`。三面实质复核：KiCad
via net 声明仲裁（重复节点/畸形 net id/
网名披露）+ 板框 Edge.Cuts gr_text/
fp_text hide 值槽畸形完整性披露 +
check3 anchor oval 与 gr_rect fill
none 舌形 gap。追加 WC-WH 合并交叉验证
窄残留五项（§4）。

## 1. via net 声明仲裁

合成证明改前真洞：只取首个 `(net ...)`
节点——重复节点静默丢弃，畸形首节点
`(net bogus) (net 1 "GND")` 阻断后续合
法整 via 消失（铜元素/孔距/环宽判定假
绿），小数 id 1.9 经 float 截断静默绑
net 1、负 id -1 照绑声明名（网归属被改
写零信号），未知 id 99 绑幻影网名或无
名整条消失全零信号，缺 net 节点整条消
失零信号。

现按文档序首合法 id 胜，逐项计新键
`via_net_unknown_count` 入披露白名单动
态入 summary/scan（同 WH pad net 口
径）：id 只认非负整数值，畸形 id 计一不
绑定不阻断后续合法（多余 token 逐个同
计），重复节点计一且内部照核（未知 id
另计一，多余/内联名冲突/空白形态经
`_net_name` 计 netclass unknown 同账不
叠加），未知 id 计一、内联名照绑保守入
判定；缺节点计一（via 须连网，不同
pad 未连接合法形态），net 0 空名合法绑
定后按空名口径丢弃不计数，无名
`(net 2)` 回退网表声明名照常。仲裁先于
center/size 畸形跳过，整 via 丢弃时
net 声明偏差仍有信号（同 WA/WB）。

## 2. 板框标注 hide 值槽披露

合成证明改前真洞：fp_text/fp_text_box
直挂 `(hide bogus extra)` 只核子节点
名、值槽整段静默零计数；gr_text/
gr_text_box 直挂合法 `(hide yes)` 反被
当未知子节点误计一。

现四标注 kind 直挂 hide 同口径逐项计
`board_edge_unknown_count` 同账：只认裸
声明或单 yes/no，畸形值计一、多余
token 逐个计，重复 hide 计一且内部照
核；effects 内 hide 同 WB 口径不变，非
Edge.Cuts 标注不计数，条数/段表不变。

## 3. check3 anchor oval × gr_rect fill none 舌形 gap

几何 sound pin 锁定（VQ 只 pin 居中矩
形、WH anchor circle 偏移舌）：锚点胶
囊 20x10（段 x-5..5 半径 5）、矩形舌
x9..25、y-4..4 描边宽 4 环带外扩 2
（外 x7..27/y-6..6、腔 x11..23/
y-2..2，锚点+四边四角共九元素），腔心
(17,0) 半径 2 与腔内壁双相切 gap 0
（fill none 腔内无幻影铜）、舌右/上外
壁舌尖精确 0.5、胶囊顶边/左端帽舌尖
0.5、胶囊对角采样口径 0.5-0.52、环带
内负 gap、舌角胶囊对角重叠 gap -1.5；
反序角点同环；零宽 fill none 只剩锚
点、零宽 solid 成面两元素对照；旋转
90° 胶囊长轴转竖、环转上方腔心双相切
随转、顶舌/侧边/下端帽舌尖精确 0.5；
文件解析 anchor oval + gr_rect fill
none 零 unknown、九元素。

## 4. WC-WH 合并交叉验证窄残留五项

1. format/style int_slots 分开定义：
   此前共用，style 内 `(units 1)`、
   format 内 `(text_position_mode 1)`
   串槽合法化零计数；现 format 整数槽
   units/units_format/precision、style
   整数槽仅 text_position_mode，串槽按
   未知子节点计一，合法槽零计数 pin。
2. 重复 format/style/effects 内部照核：
   此前重复只计一、内部畸形整段跳过；
   现重复计一且内部逐项核（重复一+内
   部一 pin）。
3. 重复判定口径明示「绑定后重复才
   计」：畸形首节点不使后续首合法成重
   复（畸形一），绑定后再来合法节点才
   计重复一，via net pin 锁定（pad net/
   drill/layers 同口径）。
4. text_box layer 全 token 判定：此前筛
   层只看每 layer 节点首 token，
   `(layer "F.SilkS" "Edge.Cuts")` 多余
   token 里的板框层漏判、标注整条静默
   不计数；现 gr_text/gr_text_box/
   fp_text/fp_text_box/dimension 全部
   token 参与判定，任一为 Edge.Cuts 即
   计条数，多余 token 本身计 unknown
   一 pin。
5. `_strict_net_id` 先 int 精确解析：
   float 对 >2^53 的 id 舍入，
   9007199254740993 此前静默绑
   9007199254740992 幻影网；现整数形态
   先 int 精确绑定，浮点形态回退 float
   且 ≥2^53/下划线形态不猜计畸形，
   1.0 整数值照绑 pin（pad/via 同账）。

## 5. 零案例对账与测试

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
/ check2 69 / check3 133→134 / check4 132
/ kicad 110→113，总函数 707→711，
coverage audit rc=0。结案门：提交版树
`git archive edc3815` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WJ 提案

KiCad segment/arc net 声明仲裁（重复节
点/畸形 net id/网名披露）+ 板框
Edge.Cuts 图形图元 hide 值槽畸形完整性
披露 + check3 anchor oval 与 gr_circle
fill solid 偏移舌形 gap，三面实质复核。
