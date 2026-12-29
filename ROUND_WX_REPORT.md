# Round WX 报告（queue H step 225）

基线 `4b531f5`。三面实质复核：KiCad
footprint pad zone_connect/thermal_
width/thermal_gap 值槽完整性披露 +
板框 gr_curve stroke/fill 与 pts 节点
必备性披露 + check3 anchor rect 与
gr_rect fill solid 偏移舌形 gap。追加
WW 交叉验证窄残留（§4）。

## 1. pad zone_connect/thermal 值槽

合成证明改前真洞：pad 级
`(zone_connect bogus/9/空/多余)`、
`(thermal_width -1)`、`(thermal_gap
空/bogus extra)`、重复声明，全部静默
pad_unknown 为零——三节点只在 pad
白名单、值槽从未核查（footprint 级
WT 已核、pad 级未扩），逐焊盘覆铜连
接/热焊盘声明偏差无从归因。

现同 WT 口径逐项计 pad_unknown：
zone_connect 只认单 0-3 整数模式（整
值形态 1.0/1e0 合法不收紧），
thermal_width/thermal_gap 只认单非
负有限数；缺槽/畸形计一、多余逐个
计，重复计一且内部照核。绑定口径不
变（pad 级覆铜连接模式不入几何判
定），合法形态零计数不虚构键。

## 2. 板框 gr_curve stroke/fill/pts 必备性

合成证明改前真洞：Edge.Cuts 裸
gr_curve（无 stroke/fill）与合法形
态同计几何不猜一，无 pts/空 pts 亦
然，节点整体缺失无从归因（WV/WW
必备性只覆盖 arc/circle/rect/poly/
line，curve 明示不虚构）。

现 `_edge_stroke_fill_necessity` 扩
gr_curve/fp_curve：无 width 声明计
一、无 fill 节点计一（同 arc/circle
口径），pts 缺失计一、首 pts 内 xy
数非四（贝塞尔四控制点，空 pts 含）
计一，入 board_edge_unknown 同账；
几何不猜一不变，重复 pts 已由未知子
节点账计不叠加，非板框不计数，段表
不变。既有 fixture 更新注明：VS
gr_curve 案 8→10、VT fp_curve 案
5→7（均无 stroke/fill 必备性各加
二）。

## 3. anchor rect × gr_rect fill solid 偏移

几何 sound pin 锁定（WT 为 fill none
偏移面）：矩锚 30x10（x-15..15/
y-5..5）+ SW 斜偏移实心矩
(-40,-30)..(-20,-10) 描边宽 2（外
廓 -41..-19/-31..-9，实心无腔），
框左/框底/锚右/锚顶/锚底舌尖精确
0.5，框心舌负 gap（与 WT 腔舌 7.0
对照证实心），宽描边 4 外扩一框左舌
尖外移，零宽 solid 仍成矩（外廓
-40..-20、框左舌 1.5、框心负
gap），旋转 90° 矩转竖框随转（外廓
x9..31/y-41..-19）同值。元素 type
有序断言（锚矩 + 实心矩共二
Polygon，无框分解/角帽），文件解析
零 unknown、二元素，footprint_
unknown 不虚构键。

## 4. WW 交叉验证窄残留

三项全落地：padstack 三处口径注释明
示（重复叠加——重复 padstack/shape/
size 重复计数与其内部畸形计数叠加不
合并去重；首畸形不阻断——首 shape/
size 畸形只计披露、后续合法照常绑定
首合法胜；缺名仍审计——layer 名缺
失/畸形条目只不绑定、shape/size 仍
逐项审计）；anchor 合法集抽模块常量
`_CUSTOM_ANCHOR_SHAPES`（首 options
绑定与非首 options 值核查共用，防漂
移）；`_size_mm` 非数值约定注释明示
（list/dict/None 与非数值字符串一律
返回 None 不抛错、数值字符串照常解
析、nan/inf 有限性检查返回 None）。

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
（TMPDIR 指定、先清 /tmp/gtverify）：
check1 51 / check2 69 / check3 148→149
/ check4 132 / kicad 146→148，总函数
758→761，coverage audit rc=0。结案
门：提交版树 `git archive a8aec53` 解
包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. WY 提案

KiCad footprint pad remove_unused_
layers/keep_end_layers/pinfunction/
pintype 值槽完整性披露 + 板框
gr_arc/gr_circle 几何点节点必备性披
露 + check3 anchor rect 与 gr_circle
fill solid 偏移舌形 gap，三面实质复
核。
