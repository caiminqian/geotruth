# Round XD 报告（queue H step 231）

基线 `cc5024f`（XC 报告提交）；代码
提交 `e147ac5` 在基线之上，结案门提
交版树为 `git archive e147ac5` 解包
树（52 字符等长路径），本报告提交在
代码提交之上、只含本文件。三面实质
复核：KiCad footprint locked/placed/
tedit/uuid 值槽完整性披露 + 板框
dimension style text_position_mode/
arrow_direction 枚举范围完整性披露 +
check3 anchor circle 与 gr_arc fill
solid 偏移舌形 gap。追加 XC 交叉验
证窄残留（§4）。

## 1. footprint locked/placed/tedit/uuid 值槽

合成证明改前真洞：KiCad 官方形态
locked/placed 为裸 token（非节点），
此前裸标量一律计未知，合法 `locked
placed` 反计二、重复同计无归因；
placed/tedit 不在白名单，合法
`(placed yes)`/`(tedit 5F3A2B1C)` 与
畸形 `(placed maybe)`/`(tedit)` 同计
未知一无槽级归因。现裸 locked/
placed 首声明合法零计数、重复逐个计
一（与节点形态共用 seen 账，跨形态
重复同计、内部照核）；placed 节点同
locked 口径（裸声明或单 yes/no）；
tedit 只认单十六进制时间戳 token，
缺槽/列表/非十六进制计一、多余逐个
计、重复计一且内部照核，入
`footprint_unknown_count`；uuid 既有
单非空非数值字符串口径 pin 锁定，
绑定不变，scan 动态键非零才入。

## 2. dimension style 枚举范围

合成证明改前真洞：text_position_
mode 只认非负整数，`(text_position_
mode 3)`/`(text_position_mode 99)`
越界枚举与合法值同零计数静默。现按
KiCad 枚举集核 0..2（outside/
inline/manual），越界计一入
`board_edge_unknown_count`；边界/整
值小数形态合法、重复越界逐节点计、
非 Edge.Cuts dimension 不计数。
arrow_direction 只认 inward/outward
既有口径（WC）pin 锁定不收紧。

## 3. anchor circle × gr_arc fill solid 偏移

几何 sound pin 锁定（WZ 为锚 rect 偏
移面、XB 为锚 circle gr_poly 面）：
锚圆短边半径 5 + SW 斜偏移四分之一
弧 center (-30,-20) r10 描边宽 2，
实心扇区填腔，弧东/南端帽与锚圆顶/
侧舌尖精确 0.5，对角外壁舌精确
0.5，圆心负 gap（fill none 腔舌约
6.988 对照证实心）；宽描边 4 东舌外
移，零宽 solid 仍成扇区（东舌
1.5、圆心负 gap），旋转 90° 弧随
转。元素 type/端帽/锚圆半径圆心逐
项断言，文件解析零 unknown。

## 4. XC 交叉验证窄残留

四项全落地：format 三枚举负值 pin
（units/units_format/precision 负值
各计一，与越界上界分账；text_
position_mode 负值同 pin）；空 attr
节点计数后显式 continue 跳过 token
循环（注释明示，语义不变）；XC
attr 测试函数改名
`test_xc_footprint_attr_value_slots_
and_xb_residuals` 明示含 XB 残留段；
报告基线与提交版树关系明示（见文
首：基线 `cc5024f`、代码提交
`e147ac5`、结案门树为该代码提交的
archive 解包、报告提交在其上）。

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
check3 154→155 / check4 132 /
kicad 159→161，总函数 777→780，
coverage audit rc=0。结案门：提交版
树 `git archive e147ac5` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XE 提案

KiCad footprint pad drill offset 值槽
完整性披露 + 板框 dimension height/
leader_length 值槽范围完整性披露 +
check3 anchor oval 与 gr_arc fill
solid 偏移舌形 gap，三面实质复核。
