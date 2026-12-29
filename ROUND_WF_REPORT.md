# Round WF 报告（queue H step 207）

基线 `c77ab35`。三面实质复核：KiCad
pad at 声明仲裁（重复节点/畸形坐标/角
度/多余 token 披露）+ 板框 dimension
render_cache 内部畸形完整性披露 +
check3 anchor circle 与 gr_poly fill
solid 舌形 gap。

## 1. pad at 声明仲裁

合成证明改前真洞：只取首个 `(at ...)`
节点——重复节点静默丢弃，畸形首节点
`(at bogus 10)` 阻断后续合法致整焊盘铜
消失（malformed pad 只计一、位置声明偏
差不可归因），畸形角度静默回 0，多余
token、缺节点、缺分量、超界坐标全零信
号。

现按文档序首合法坐标胜，逐项计新键
`pad_at_unknown_count` 入披露白名单动态
入 summary/scan：坐标分量缺失/畸形/超
界逐槽计且不绑定不阻断后续合法（畸形
首节点后合法照绑），角度畸形计一回 0
坐标照绑，多余 token 逐个计，重复节点
计一且内部逐项照核，空节点双分量计
二，缺节点计一；无合法坐标时整焊盘仍
按 malformed 丢弃不猜位置。

## 2. 板框 dimension render_cache 内部披露

合成证明改前真洞：WA/WE 只核子节点名
与 uuid/at 值槽，dimension 嵌套 gr_text
（及顶层 gr_text/fp_text）的
`(render_cache "text" angle (polygon
(pts (xy x y) ...)))` 文本/角度槽与
polygon/pts/xy 畸形整段静默 unknown 为
零；重复 render_cache 只计重复一、内部
畸形整段跳过。

现逐项计 `board_edge_unknown_count` 同
账，条数/段表不变，非 Edge.Cuts
dimension 不计数：文本槽只认单标量
token（数值形文本/空串合法），角度只认
有限带符号数，其余只认 polygon 节点；
polygon 内只认 pts（缺 pts 计一，重复
pts 计一且内部照核），pts 空计一、点只
认 `(xy x y)` 有限坐标逐个计；重复
render_cache 计一且内部照核。无
polygon 不计（空格等无字形文本合法形
态），dimension 直挂 render_cache 非合
法附属计一（字形缓存只在嵌套 gr_text
内）。

## 3. check3 anchor circle × gr_poly fill solid 舌形 gap

几何 sound pin 锁定（VI 只 pin 凹 L 缺
口、VZ 锚点 rect）：锚点圆短边半径 5、
实心凸矩形舌 x9..25、y-4..4，间隙带
x5..9 舌心 (7,0) 半径 2 双相切 gap 0、
舌右/上/角对角舌尖精确 0.5、锚点圆
顶/对角舌尖 0.5、舌内负 gap（实心不
挖腔）；反序点同面；宽描边 4 外扩 2
舌右舌尖仍 0.5、间隙带被吞没负 gap；
零宽 solid 成面两元素、fill none 零宽
只剩锚点；旋转 90° 舌转上方顶舌 0.5、
间隙带双相切随转；文件解析 anchor
circle + gr_poly fill solid 零 unknown、
锚点+多边形两元素。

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
/ check2 69 / check3 130→131 / check4 132
/ kicad 104→106，总函数 698→701，
coverage audit rc=0。结案门：提交版树
`git archive cf88402` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 5. WG 提案

KiCad pad size 声明仲裁（重复节点/畸形
尺寸/缺分量/多余 token 披露）+ 板框
Edge.Cuts gr_text_box 标注未知子节点与
内部畸形完整性披露 + check3 anchor
circle 与 gr_poly fill none 舌形 gap，
三面实质复核。
