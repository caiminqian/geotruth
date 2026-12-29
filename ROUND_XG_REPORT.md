# Round XG 报告（queue H step 234）

基线 `9b0e37e`（XF 报告提交）；代码
提交 `624496a` 在基线之上，结案门提
交版树为 `git archive 624496a` 解包
树（52 字符等长路径），本报告提交在
代码提交之上、只含本文件。三面实质
复核：KiCad footprint model scale xyz
零/负值域完整性披露 + 板框 dimension
style thickness/arrow_length 零值域
完整性披露 + check3 anchor oval 与
gr_circle fill solid 偏移舌形 gap。
追加 XF 交叉验证窄残留（§4）。

## 1. footprint model scale 值域

合成证明改前真洞：offset/scale/
rotate 共用带符号三槽核，(scale
(xyz 0 1 1))/(xyz 1 -1 1)/(xyz
0 0 0) 零/负分量与合法缩放同零计数
静默，模型压扁/镜像声明无从归因。现
scale 分量只认正数、零/负逐槽计一
入 `footprint_unknown_count`（三零/
三负各三、重复 scale 内部照核、路径
畸形时内部照计不叠加必备性）；
offset/rotate 零/负合法不变。只入披
露账、非 finding。

## 2. dimension style thickness/arrow 零值

合成证明改前真洞：XF 只收紧
extension 两槽，(thickness 0)/
(arrow_length 0) 零值与合法值同零计
数静默，标注线宽/箭头长为零时标注
几何退化无从归因。现 style 四槽零值
同计一入 `board_edge_unknown_count`
（双零二、重复零值逐节点计且重复账
另计共三、缺 thickness 必备槽与
arrow_length 零分账共二）；负值既有
`_size_mm` 拒计不变，非 Edge.Cuts
不计数。font thickness 零合法（WB）
与 dimension style thickness 零退化
分账，注释明示。

## 3. anchor oval × gr_circle fill solid 偏移

几何 sound pin 锁定（XF 为同锚
gr_rect fill solid 面、WQ 为同锚
gr_circle fill none 面）：横胶囊
30x10 + SW 偏移圆盘 center
(-21.5,-11.5) r5 描边宽 2 fill solid
（实心外缘 r6，包围盒同 XF 矩块
-27.5..-15.5/-17.5..-5.5），盘南/西
舌尖精确 0.5、盘心负 gap（fill
none 环心舌 2.0 对照证实心）、胶囊
顶/西端帽舌 0.5；宽描边 4 南舌外
移、零宽 solid 仍成盘 r5，旋转 90°
随转。元素 type/盘心/半径/包围盒逐
项断言，文件解析零 unknown，二元素。

## 4. XF 交叉验证窄残留

三项全落地：model 三附属可选/写出恒
全形态口径注释明示（格式上可选、缺
省 offset 零/scale 一/rotate 零，
KiCad 写出恒全形态，缺失只计披露
unknown 非非法/finding，同 WU 必备
槽口径）；style 零值判定改显式
`parsed == 0`（extension 两槽同路
径）；height/leader_length 负值对照
pin 补同量级 -5（height 合法零计、
leader_length 计一）。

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
check3 157→158 / check4 132 /
kicad 165→167，总函数 786→789，
coverage audit rc=0。结案门：提交版
树 `git archive 624496a` 解包 52 字
符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. XH 提案

KiCad footprint model offset/rotate
xyz 值域界完整性披露 + 板框
dimension style arrow_direction/
text_position_mode 必备性披露 +
check3 anchor circle 与 gr_rect fill
solid 偏移舌形 gap，三面实质复核。
