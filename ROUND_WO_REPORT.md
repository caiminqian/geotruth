# Round WO 报告（queue H step 216）

基线 `52f7ecd`。三面实质复核：KiCad
via 未知子节点完整性披露 + 板框
Edge.Cuts dimension layer/uuid 必备性披
露 + check3 anchor oval 与 gr_circle
fill solid 偏移舌形 gap。追加 WN 交叉验
证窄残留四项（§4）。

## 1. via 未知子节点完整性披露

合成证明改前真洞：drill/layers/net/at/
size 仲裁只核已知节点，未知附属子节点
`(bogus 1)` 与空节点 `()` 整段静默，
uuid/locked 值槽畸形零信号（WN 只扩
segment/arc）；整 via 丢弃（at 畸形/net
空名）时未知类型 token 亦静默——via 声
明与实际绑定偏差无从归因。

现逐项计新键 `via_unknown_count` 入披露
白名单动态入 summary/scan：合法附属
at/size/drill/layers/net/uuid/locked/
tstamp/free，未知子节点/空节点逐个计，
uuid 只认单非空非数值字符串、locked 只
认裸声明或 yes/no、tstamp 只认单
token、free 只认裸声明，值槽畸形计一、
多余 token 逐个计，重复 uuid/locked/
tstamp/free 计一且内部照核。已知节点重
复/畸形已在各自仲裁账计不叠加；裸标量
仍计 via_unknown_type 账，类型仲裁提前
至丢弃之前（首合法胜口径不变），绑定
口径不变。

## 2. dimension layer/uuid 必备性

合成证明改前真洞：uuid 节点整体缺失整
段静默 unknown 为零；缺 layer、空
`(layer)`、数值 `(layer 44)` 的
dimension 整条不可见，与合法非
Edge.Cuts 层不可区分——标注所属层与身
份声明偏差无从归因（KiCad 规范
dimension 恒写 layer 与 uuid）。

现 Edge.Cuts dimension 缺 uuid 计一入
`board_edge_unknown_count` 同账（同
WM/WN format/style/gr_text 口径，空/
畸形 uuid 已计一不叠加、重复内部照
核）；缺 layer 或 layer 无合法层名 token
（空/纯数值/列表）在分发处计一、缺
uuid 另计一，不计 dimension 条数、不核
内部（层归属不明不猜）；合法非
Edge.Cuts 层口径不变整段不计数（缺
uuid 亦然）。既有 dimension fixture 补合
法 uuid 或断言随新口径更新（WA/WB/WC/
WD/WE/WF/WI/WK/WL/WM/WN 各处注明；
WN 四节点全缺计四含 uuid）。

## 3. check3 anchor oval × gr_circle fill solid 偏移舌形 gap

几何 sound pin 锁定（WJ 只 pin 竖长胶囊
+NE 偏移盘）：横长胶囊 30x10（段
x-10..10 半径 5）+ SW 斜偏移实心盘
center (-20,-10) r10，盘左/盘底/对角舌
尖与胶囊右端帽/顶/底侧边舌尖精确
0.5，盘心与胶囊左端帽舌负 gap（盘铜
伸入左端帽舌域无幻影间隙）；宽描边外
扩、零宽 solid 成盘（fill none 零宽只
剩胶囊对照）、旋转 90° 胶囊转竖盘随
转。元素 type/盘心/半径/胶囊外廓极值
逐项断言，文件解析零 unknown 两元素。

## 4. WN 交叉验证窄残留四项

1. tstamp 空字符串 token 计畸形：此前
   `(tstamp "")` 空串照单 token 放行零
   计数；现 via/segment/arc 同口径空/纯
   空白串同缺值计一，数值/非空串合法不
   变，各补 pin。
2. called==defined 改 AST 解析：check1/
   check2/check3 尾行文本行解析会被注释/
   字符串里的 test_ 行误计、带参调用漏
   计；现 ast 解析 __main__ 块顶层 Call
   节点逐名核定义集，漏跑/重复/幻影仍
   失败。
3. uuid 数值串口径注释明示：sexpr 原子
   皆字符串、引号不可区分，纯数值串（含
   带引号形态）计畸形，真实 uuid 含连字
   符/字母不误伤，全数字 uuid 形态只计
   披露不改绑定；via/segment 补 pin。
4. net 尾随垃圾用例补 scan 键断言：
   12abc/1e2x 计数动态入 scan
   trace_net_unknown_count 断言在位，
   trace_unknown_count 零值不虚构键。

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
/ check2 69 / check3 139→140 / check4 132
/ kicad 125→127，总函数 728→731，
coverage audit rc=0。结案门：提交版树
`git archive f615c24` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WP 提案

KiCad pad 未知子节点完整性披露（裸标量/
未知附属逐项计数）+ 板框 Edge.Cuts
dimension type/pts 必备性完整性披露 +
check3 anchor oval 与 gr_poly fill none
偏移舌形 gap，三面实质复核。
