# Round WW 报告（queue H step 224）

基线 `068317d`。三面实质复核：KiCad
footprint pad padstack 内部 layer/
shape/size 必备槽完整性披露 + 板框
gr_rect/gr_poly stroke/fill 与 gr_line
stroke 节点必备性披露 + check3 anchor
rect 与 gr_line 偏移舌形 gap。追加 WV
交叉验证窄残留四项（§4）。

## 1. pad padstack 内部必备槽

合成证明改前真洞：空 `(padstack)`、未
知子节点/裸 token、重复 padstack 节
点、layer 缺名/shape/size、shape 空/
未知值/多余 token、size 缺槽/畸形/零
值/多余 token、重复 shape/size、layer
内未知子节点/裸 token、layer 名列表占
位、同名 layer 重复，全部静默跳过零计
数——逐层铜形声明与实际绑定偏差无从归
因，畸形 shape 甚至照绑入表。

现新账 `padstack_unknown_count`（字段+
`ZONE_DISCLOSURE_KEYS` 白名单，非零动
态入 scan）逐 padstack 节点审计：重复
节点计一且内部照核（绑定仍只认首节
点），无 layer 条目计一，未知子节点/
裸 token 逐个计；layer 名缺失/列表/空
白计一不绑定，名后裸 token 与未知子节
点逐个计，同名 layer 重复计一；shape
缺失计一、重复计一且内部照核，只认单
合法形状槽（circle/rect/oval/
trapezoid/roundrect/custom，缺值/未知
计一、多余逐个计）；size 缺失计一、重
复计一且内部照核，两槽须有限正数（缺
槽/畸形/非正逐槽计、多余逐个计）。绑
定首合法 shape/size 胜（首畸形不阻断后
续合法），畸形条目不入 padstack_
layers；未识别列明层仍入原
padstack_unrecognized_layer_count 不
双计。

## 2. 板框 rect/poly/line stroke/fill 必备性

合成证明改前真洞：Edge.Cuts 裸
gr_line/gr_rect/gr_poly（无 stroke/
fill 节点）board_edge_unknown 零计
数，描边宽按零、fill 按缺省猜，板框
段表与声明偏差无信号（WV 只覆盖
arc/circle）。

现 `_edge_stroke_fill_necessity`（原
`_edge_arc_circle_necessity` 泛化）共
用顶层 gr_* 与 footprint fp_* 两路：
line 无 width 声明（stroke 内与直挂皆
无）计一，rect/poly/arc/circle 无
width 计一、无 fill 节点计一，入
board_edge_unknown 同账；节点在场畸形
已由 _edge_stroke_width/_edge_fill 计
数不叠加，gr_curve 几何不猜另账不虚
构，非 Edge.Cuts 不计数，段表绑定不
变。既有 fixture 更新注明：VS 裸
line/poly 计数 4→8、VT 重复 layer 案
2→6、VU 零长案 2→5 与裸 poly 0→2、
fp_rect/fp_circle 退化案 4→6、VX rect
无 fill 2→3、VY 畸形 fill 案 4→7 与跨
形态案 2→4、VZ bad rect 7→8 与 fp/gr
line 案 2→4、VZ 残留 fill 合法案 0→1
与 bogus 案 1→2、WA 空 layer 案 7→9、
WV 裸 line/rect/poly 案 0→5；WJ/WN
hide 合法形态补 stroke/fill 合法节点
保持原计数。

## 3. anchor rect × gr_line 偏移

几何 sound pin 锁定（WV 为 gr_poly 偏
移面）：矩锚 30x10（x-15..15/y-5..5）
+ SW 偏移线段 (-26.5,-16.5)..
(-16.5,-16.5) 描边宽 2（胶囊带底
-17.5、西帽心 -26.5），南舌/西帽舌精
确 0.5、线心负 gap、锚南舌 0.5，宽描
边 4 南舌外移一，零宽只剩矩一
Polygon，旋转 90° 线转竖 x=16.5 东舌
同值。元素 type 有序断言（锚矩 + 线矩
+ 两端帽 Circle 共四），文件解析零
unknown、四元素，footprint_unknown 不
虚构键。

## 4. WV 交叉验证窄残留

四项全落地：非首 options 内 anchor 值
核查（此前只按节点个数计，畸形值与合
法值同账；现逐 anchor 节点计一，值缺
失/未知/多余 token 另逐项计，同首
options 口径，合法 anchor 计数不变）；
非 custom 空 primitives 口径注释明示
+ pin（空节点照计一不因形状非 custom
豁免，非 custom 缺节点不虚构必备性）；
fp_arc 非板框零计数 pin（F.SilkS 裸
fp_arc unknown 零、无段入表）；测试注
释「共四」修正（VX 非零共四/unknown
共三、VY 跨形态 unknown 共四、VU
fp_rect/fp_circle 退化案共六，注释与
断言逐项对齐）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；
无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0
（TMPDIR 指定、先清 /tmp/gtverify）：
check1 51 / check2 69 / check3 147→148
/ check4 132 / kicad 144→146，总函数
755→758，coverage audit rc=0。结案
门：提交版树 `git archive 1e68dcb` 解
包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. WX 提案

KiCad footprint pad zone_connect/
thermal_width/thermal_gap 值槽完整性
披露 + 板框 gr_curve stroke/fill 与
pts 节点必备性披露 + check3 anchor
rect 与 gr_rect fill solid 偏移舌形
gap，三面实质复核。
