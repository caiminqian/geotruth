# Round WK 报告（queue H step 212）

基线 `151922b`。三面实质复核：KiCad
segment/arc width/layer 声明仲裁（重复节
点/畸形宽度/层名披露）+ 板框 Edge.Cuts
dimension hide 值槽畸形完整性披露 +
check3 anchor oval 与 gr_arc fill solid
偏移舌形 gap。追加 WJ 交叉验证窄残留三
项（§4）。

## 1. segment/arc width/layer 声明仲裁

合成证明改前真洞：只取首个 `(width ..)`/
`(layer ..)` 节点——重复节点静默首胜，畸
形首节点 `(width bogus) (width 0.25)`、
`(layer "X.Cu") (layer "F.Cu")` 阻断后续
合法整条走线消失（铜判定假绿），多余
token/缺节点零信号；layer 经 `str()` 强
转，空白层名 `" F.Cu "` 不绑、未知层整条
消失、非铜层 `(layer "Edge.Cuts")` 反照
绑成走线入判定（arc 同）。

现按文档序首合法胜，逐项计新键
`trace_width_unknown_count` /
`trace_layer_unknown_count` 入披露白名单
动态入 summary/scan（同 WJ trace net 口
径）：width 只认有限非负界内数（零宽合法
同 `_size_mm` 口径），layer 只认板层表内
铜层名（空白去空白绑定计一，未知/非铜/
纯数值计一不绑不猜）；畸形计一不绑定不
阻断后续合法（多余 token 逐个同计），重
复计一且内部照核，缺节点计一。仲裁先于
几何畸形跳过，整条丢弃时声明偏差仍有信
号。

## 2. 板框 dimension hide 值槽披露

合成证明改前真洞：dimension 直挂
`(hide ...)` 不在合法集——合法
`(hide yes)` 反被当未知子节点误计一，
`(hide bogus extra)` 只计一、畸形值与多
余 token 不逐项计（WI 扩标注、WJ 扩图形
图元，dimension 漏扩）。

现 dimension 直挂 hide 同 WI/WJ 口径逐项
计 `board_edge_unknown_count` 同账：只认
裸声明或单 yes/no，畸形值计一、多余
token 逐个计，重复计一且内部照核；标注
条数不变（hide 不猜可见性），非
Edge.Cuts dimension 不计数。

## 3. check3 anchor oval × gr_arc fill solid 偏移舌形 gap

几何 sound pin 锁定（VO 只 pin 同心扇
区）：竖长胶囊 10x30（段 y-10..10 半径
5）+ 斜偏移四分之一扇区 center(20,10)
r10，扇区右/顶/对角舌尖与胶囊顶/底端
帽/侧边舌尖精确 0.5，扇区内/圆心舌负
gap，缺失象限舌对平边 gap 精确 3 无幻
影铜；宽描边 4 外扩 r12 后右/顶舌尖
0.5，零宽 solid 仍成扇区两元素、fill
none 零宽只剩胶囊一元素对照；旋转 90°
胶囊转横、扇区随转，顶/侧/扇区顶/左舌
精确 0.5；文件解析 anchor oval + 偏移
gr_arc fill solid 零 unknown、锚点+扇区
两元素。

## 4. WJ 交叉验证窄残留三项

1. 重复计数不对称口径注释明示 + pin：
   「重复」只在已绑定后又来合法节点时计
   一；畸形节点只计畸形本身（+多余
   token 逐个），不另计重复；首畸形后合
   法照绑不计重复（net/width/layer 同
   口径，注释落 `_trace_net` 与
   `_trace_width_layer`）。
2. 畸形节点内联名不入 netclass 账明示 +
   pin：id 不可解析时无声明名可比对冲
   突/空白，内联名不经 `_net_name` 核，
   偏差只计 trace_net 账（畸形一+多余逐
   个）；合法重复节点内联名冲突照计
   netclass。
3. `_strict_net_id` 形态判定改显式正则消
   异常兜底：只认整数形态（可选负号+
   ASCII 数字，逐位精确解析超 2^53 不舍
   入）与整数值浮点形态（须含小数点或指
   数，值非负整数且 <2^53）；正号/空白/
   全角/下划线/十六进制/inf/nan 不匹配
   畸形，前导零/-0/1./1e+2 照绑 pin。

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
/ check2 69 / check3 135→136 / check4 132
/ kicad 116→119，总函数 715→719，
coverage audit rc=0。结案门：提交版树
`git archive 8e28748` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WL 提案

KiCad via at/size 声明仲裁（重复节点/畸
形坐标/直径披露）+ 板框 Edge.Cuts
dimension leader/center/radial 专属值槽
随 type 必备性完整性披露 + check3 anchor
oval 与 gr_poly fill solid 偏移舌形 gap，
三面实质复核。
