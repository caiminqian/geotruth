# Round WP 报告（queue H step 217）

基线 `0d4d2ef`。三面实质复核：KiCad
pad 未知子节点完整性披露 + 板框
Edge.Cuts dimension type/pts 必备性披
露 + check3 anchor oval 与 gr_poly
fill none 偏移舌形 gap。追加 WO 交叉验
证窄残留四项（§4）。

## 1. pad 未知子节点完整性披露

合成证明改前真洞：layers/net/at/size/
drill/clearance/margins/options/
primitives/padstack 仲裁只核已知节点，
未知附属子节点 `(bogus 1)`、裸标量
stray、空节点 `()` 整段静默，uuid/
locked/tstamp 值槽畸形零信号（WN/WO
只扩 segment/arc/via）；整焊盘丢弃（at
畸形）时未知附属亦静默——焊盘声明与实
际绑定偏差无从归因。

现逐项计新键 `pad_unknown_count` 入披露
白名单动态入 summary/scan：合法附属
at/size/layers/net/drill/clearance/
roundrect_rratio/rect_delta/options/
primitives/padstack/solder_mask_margin/
solder_paste_margin/solder_paste_
margin_ratio/uuid/locked/tstamp/
pinfunction/pintype/property/zone_
connect/thermal_width/thermal_gap/
remove_unused_layers/keep_end_layers，
未知子节点/裸标量/空节点逐个计，uuid
只认单非空非数值字符串、locked 只认裸
声明或 yes/no、tstamp 只认单 token，
值槽畸形计一、多余 token 逐个计，重复
uuid/locked/tstamp 计一且内部照核。已
知节点重复/畸形已在各自仲裁账计不叠
加；头三槽 id/type/shape 不在此核（type
未知另账 VR）；绑定口径不变。计数先于
整焊盘丢弃，丢弃时偏差仍有信号。

## 2. dimension type/pts 必备性

合成证明改前真洞：type 节点整体缺失整
段静默（bogus type 计一、缺 type 零计
数），aligned/orthogonal/diameter 的
pts 缺失或合法点不足亦静默（WL 只扩
leader/center/radial）——标注类型与锚
点声明偏差无从归因（KiCad 规范
dimension 恒写 type 与 pts，center 须
一中心点、余须起终两点）。

现缺 type 计一入 `board_edge_unknown_
count` 同账（空/畸形 type 已计一不叠
加，seen 在位；无合法 type 不猜 pts 必
备集）；全类型 pts 缺失计一、首合法 pts
合法点不足计一（pts 首合法胜仲裁 WN、
全畸形/空 pts 分账 WL/WN 不叠加口径不
变）；非 Edge.Cuts 不计数，条数/段表不
变。既有 dimension fixture 补合法 pts 或
断言随新口径更新（WA/WD 点不足各加一，
WE/WF/WI/WK helper 补两点 pts，注明）。

## 3. check3 anchor oval × gr_poly fill none 偏移舌形 gap

几何 sound pin 锁定（WL 只 pin fill
solid 偏移面）：横长胶囊 30x10（段
x-10..10 半径 5）+ 斜偏移空心矩环
x10..20/y5..15 描边宽 2，环右/顶/对
角舌尖与胶囊右端帽/顶/底舌尖精确
0.5，环心孔舌精确 2.0（fill none 不成
面、无幻影铜），胶囊与环左缘交叠舌负
gap；宽描边 4 外扩孔缩（环心孔舌精确
1.0）、零宽 fill none 只剩胶囊一
Polygon（元素类型断言）、零宽 solid 成
面两 Polygon 对照、旋转 90° 胶囊转竖环
随转。元素 type/胶囊外廓极值逐项断
言，文件解析零 unknown 九元素。

## 4. WO 交叉验证窄残留四项

1. 缺/畸形 layer 分支 uuid 深核：此前该
   分支只判 uuid 节点缺失，`(uuid)`/
   `(uuid 42)`/多余 token/重复 uuid 整
   段静默，与 Edge.Cuts 分支 WE 深核不
   一致；现同口径逐项计（缺一、空/数值
   一、多余逐个、重复一且内部照核），
   各补 pin。
2. AST 收集限定 `__name__=="__main__"`
   守卫：check1/check2/check3 调用表此前
   任一顶层 If 块内 test_ 调用皆入表，非
   __main__ 条件块调用会误计为已跑；现
   只认 Compare 左 Name __name__、单 Eq、
   右 Constant "__main__" 的守卫块。
3. locked/free 裸声明合法口径注释明示：
   `(locked)`/`(free)` 无值槽为旧式裸声
   明合法不计数，locked yes/no 同合法，
   其余首值/任一 token 逐个计畸形；
   trace/via/pad 三处 locked 与 via free
   注释落位。
4. fill none 零宽对照补元素类型断言：WP
   舌形测试零宽 fill none 断言只剩一
   Polygon、零宽 solid 两 Polygon，不止
   计数，防零宽环误成面/误成盘。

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
/ check2 69 / check3 140→141 / check4 132
/ kicad 127→129，总函数 731→734，
coverage audit rc=0。结案门：提交版树
`git archive 4667e04` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WQ 提案

KiCad footprint 未知子节点完整性披露
（裸标量/未知附属逐项计数）+ 板框
Edge.Cuts dimension effects 节点必备性
完整性披露 + check3 anchor oval 与
gr_circle fill none 偏移舌形 gap，三面
实质复核。
