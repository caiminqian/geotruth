# Round XE 报告（queue H step 232）

基线 `9ca4dbd`（XD 报告提交）；代码
提交 `808d543` 在基线之上，结案门提
交版树为 `git archive 808d543` 解包
树（52 字符等长路径），本报告提交在
代码提交之上、只含本文件。三面实质
复核：KiCad footprint pad drill
offset 值槽完整性披露 + 板框
dimension height/leader_length 值域
完整性披露 + check3 anchor oval 与
gr_arc fill solid 偏移舌形 gap。追加
XD 交叉验证窄残留（§4）。

## 1. pad drill offset 值槽

合成证明改前真洞：offset 整项只计
一，`(offset)` 缺双槽、`(offset 0.1
0 extra more)` 多余二、`(offset
bogus also)` 双畸形、重复 offset 内
部畸形全同计一无槽级归因；drill 仲
裁在 at/size 丢弃判定之后，丢弃焊盘
offset 偏差整段静默。现逐槽审计入
`pad_drill_unknown_count`：缺槽逐槽
计、畸形坐标逐槽计、多余 token 逐
个计，重复计一且内部照核（首畸形后
重复照计），未知子节点整项计一不
变；drill 仲裁前移至丢弃判定之前，
oval 有效计数只计入模焊盘，绑定首合
法胜与畸形 offset 连坐不绑口径不变。

## 2. dimension height/leader_length 值域

合成证明改前真洞：`(height 0)`/
`(leader_length 0)` 零值与合法值同
零计数静默，延伸线高/引线长为零时
标注几何退化无从归因。现零值计一入
`board_edge_unknown_count`（重复零
值逐节点计、重复账另计）；height 负
值方向合法不收紧，leader_length 负
值既有 `_size_mm` 拒计不变，非
Edge.Cuts dimension 不计数。

## 3. anchor oval × gr_arc fill solid 偏移

几何 sound pin 锁定（XD 为锚 circle
偏移面、XC 为锚 oval gr_poly 面）：
横胶囊 30x10 + SW 斜偏移四分之一弧
center (-30,-20) r10 描边宽 2，实
心扇区填腔，弧东/南端帽与胶囊顶/西
端帽舌尖精确 0.5，对角外壁舌精确
0.5，圆心负 gap（fill none 腔舌约
6.988 对照证实心）；宽描边 4 东舌外
移，零宽 solid 仍成扇区（东舌
1.5、圆心负 gap），旋转 90° 弧随
转。元素 type/端帽/胶囊包围盒逐项
断言，文件解析零 unknown。

## 4. XD 交叉验证窄残留

三项全落地：tedit 长度上限收紧
1-8 位十六进制（32 位时间戳，前导
零省略形态合法，超 8 位计一，pin 锁
定）；placed 跨形态组合注释明示（裸
placed 与节点形态共用 seen 账、任一
形态首声明合法其后逐个计重复，locked
同）；新增测试函数间两空行。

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
（先 `rm -rf /tmp/gtverify`，TMPDIR
指定）：check1 51 / check2 69 /
check3 155→156 / check4 132 /
kicad 161→163，总函数 780→783，
coverage audit rc=0。结案门：提交版
树 `git archive 808d543` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XF 提案

KiCad footprint model offset/scale/
rotate 必备性披露 + 板框 dimension
style extension_height/extension_
offset 值域完整性披露 + check3
anchor oval 与 gr_rect fill solid 偏
移舌形 gap，三面实质复核。
