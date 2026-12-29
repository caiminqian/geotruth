# Round WY 报告（queue H step 226）

基线 `0dc90e8`。三面实质复核：KiCad
footprint pad remove_unused_layers/
keep_end_layers/pinfunction/pintype
值槽完整性披露 + 板框 gr_arc/
gr_circle 几何点节点必备性披露 +
check3 anchor rect 与 gr_circle fill
solid 偏移舌形 gap。追加 WX 交叉验
证窄残留（§4）。

## 1. pad 层保留旗标与 pin 值槽

合成证明改前真洞：pad 级
`(remove_unused_layers bogus extra)`、
`(keep_end_layers 空)`、
`(pinfunction 空)`、`(pintype 列表
extra)`、重复声明，全部静默
pad_unknown 为零——四节点只在 pad
白名单、值槽从未核查，逐焊盘层保留
与引脚功能/类型声明偏差无从归因。

现逐项计 pad_unknown：旗标同
locked 口径只认裸声明或单 yes/no，
pinfunction/pintype 只认单字符串槽
（空串/纯数值文本合法不误判）；缺槽/
列表槽/畸形值计一、多余逐个计，重
复计一且内部照核。绑定口径不变（不
入几何判定），合法形态零计数不虚构
键。

## 2. 板框 gr_arc/gr_circle 几何点必备性

合成证明：点节点整体缺失/首点畸形
此前已在绑定处逐点计一（缺 mid/缺
end 各一、无段，pin 锁定），但点内
多余 token 与重复点内部畸形整段静
默——`(start 0 0 extra1 extra2)` 零
计数照绑，重复 `(end bogus 0)` 只计
重复一。

现 `_edge_unknown_subnodes` 几何点
分支逐点审计（start/mid/end/center，
gr_line/gr_rect 同账）：多余 token
逐个计，重复点坐标畸形再计一（首点
畸形绑定账已计不叠加）；pts 节点不
适用（多 xy 合法），fp_ 同口径，非
板框不计数，段表绑定口径不变。

## 3. anchor rect × gr_circle fill solid 偏移

几何 sound pin 锁定（WS 为 fill
none 偏移面、WA 为 fill solid 居中
面）：矩锚 30x10（x-15..15/y-5..5）
+ SW 斜偏移实心圆盘 center
(-20,-10) r10 描边宽 2（外缘 r11，
实心无孔），盘左/盘底/对角与矩右/
顶/底舌尖精确 0.5，盘心舌负 gap
（与 WS 环心孔舌 sqrt(50)-2 对照证
实心），矩角内舌负 gap；宽描边 4
外扩 r12 盘左舌尖外移至 -34.5 处
gap 仍 0.5、盘心负 gap，零宽 solid
仍成盘 r10（盘左舌 1.5、盘心负
gap，与 WS 零宽 fill none 只剩矩对
照），旋转 90° 矩转竖盘心转
(10,-20) 同值。元素 type/盘心/外缘
半径/矩外廓极值逐项断言，文件解析
零 unknown、二元素，footprint_
unknown 不虚构键。

## 4. WX 交叉验证窄残留

三项全落地：curve pts 内部完整性
（此前只核首 pts xy 个数，xy 缺槽/
坐标不可解析/多余 token、pts 内裸
token/非 xy 子节点全静默；现逐 pts
节点审计，xy 数非四计一、坐标畸形
计一、多余逐个计、非 xy 逐个计，
几何不猜一不变）；重复 pts 内部照
核口径注释明示且实装（重复本身未
知账计一，其内部偏差逐项另计不合
并，重复畸形 pts 案共四 pin）；
zone_connect -0.0 口径明示（与模式
0 等值合法不收紧，pad/footprint 两
处注释 + WX 边界 pin）。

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
check1 51 / check2 69 / check3 149→150
/ check4 132 / kicad 148→150，总函数
761→764，coverage audit rc=0。结案
门：提交版树 `git archive 581fe84` 解
包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. WZ 提案

KiCad footprint pad chamfer_ratio/
chamfer/die_length 值槽完整性披露 +
板框 gr_poly/fp_poly pts 内部 xy 完
整性披露 + check3 anchor rect 与
gr_arc fill solid 偏移舌形 gap，三面
实质复核。
