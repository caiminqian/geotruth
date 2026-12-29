# Round XF 报告（queue H step 233）

基线 `0777b8c`（XE 报告提交）；代码
提交 `ef077c0` 在基线之上，结案门提
交版树为 `git archive ef077c0` 解包
树（52 字符等长路径），本报告提交在
代码提交之上、只含本文件。三面实质
复核：KiCad footprint model offset/
scale/rotate 必备性披露 + 板框
dimension style extension_height/
extension_offset 值域完整性披露 +
check3 anchor oval 与 gr_rect fill
solid 偏移舌形 gap。追加 XE 交叉验
证窄残留（§4）。

## 1. footprint model 必备性

合成证明改前真洞：WR 只核在场附
属，路径合法却缺 offset/scale/
rotate（裸路径、只挂 hide、只挂
offset）与 KiCad 写出全形态同零计数
静默，模型位姿声明无从归因。现路径
合法时缺失逐个计一入
`footprint_unknown_count`（裸路径
三、只挂 offset 二）；路径缺失/畸形
只计路径一不叠加必备性（同 XB
property 名/值在场门控），hide/
opacity 可选不虚构。既有 fixture
（WQ/WR/WS/WT 的裸路径/只挂 opacity
model）补 offset/scale/rotate 全形
态保原计数，注明于 fixture 注释。

## 2. dimension extension 值域

合成证明改前真洞：style 内
`(extension_height 0)`/
`(extension_offset 0)` 零值与合法值
同零计数静默，延伸线高/偏移为零时
标注几何退化无从归因。现零值计一入
`board_edge_unknown_count`（双零值
二、重复零值逐节点计且重复账另计共
三）；负值既有 `_size_mm` 拒计不
变，非 Edge.Cuts dimension 不计数，
thickness/arrow_length 零值口径不在
本轮收紧。

## 3. anchor oval × gr_rect fill solid 偏移

几何 sound pin 锁定（XC 为锚 oval
gr_poly 面、VQ 为同锚 gr_rect fill
none 面）：横胶囊 30x10 + SW 偏移矩
(-26.5,-16.5)..(-16.5,-6.5) 描边宽
2 fill solid（实心外廓
-27.5..-15.5/-17.5..-5.5），块南/西
舌尖精确 0.5、块心负 gap（fill
none 腔心舌 2.0 对照证实心）、胶囊
顶/西端帽舌 0.5；宽描边 4 南舌外
移、零宽 solid 仍成块，旋转 90° 随
转。元素 type/胶囊与块包围盒逐项断
言，文件解析零 unknown，二元素。

## 4. XE 交叉验证窄残留

三项全落地：height 非数值/缺槽与
leader_length 非数值形态 pin 补入
XE 函数；height 与 leader_length 解
析器差异注释明示（height 走
`_signed_mm` 带符号、负值合法仅零退
化，leader_length 走 `_size_mm` 非
负、负值与零同计畸形一）；零值退化
账口径明示（只入
`board_edge_unknown_count` 披露账，
非 finding、段表与几何绑定不变）。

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
check3 156→157 / check4 132 /
kicad 163→165，总函数 783→786，
coverage audit rc=0。结案门：提交版
树 `git archive ef077c0` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XG 提案

KiCad footprint model scale xyz 零/
负值域完整性披露 + 板框 dimension
style thickness/arrow_length 零值域
完整性披露 + check3 anchor oval 与
gr_circle fill solid 偏移舌形 gap，
三面实质复核。
