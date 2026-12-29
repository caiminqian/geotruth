# Round VX 报告（queue H step 199）

基线 `409a2c8`。三面实质复核：KiCad
footprint 级 solder_mask_margin/
solder_paste_margin_ratio 默认声明与逐焊
盘覆盖仲裁披露 + 板框 Edge.Cuts 段
stroke width 非零完整性披露 + check3
roundrect 焊盘圆角舌形 gap；含 VW 交叉
验证窄残留四项。

## 1. footprint 级余量默认与逐焊盘覆盖仲裁

合成证明改前真洞：footprint 节点直挂
`(solder_mask_margin 0.05)` /
`(solder_paste_margin_ratio -0.1)` 整段忽
略——无覆盖焊盘余量为 None、畸形重复声
明零计数、scan 放置表不可见，默认开窗
收缩的封装与未声明不可区分。

现同逐焊盘口径绑定（同族
`solder_paste_margin` 一并绑定）：

- footprint 级带符号解析（负值合法），
  绑定入 `FootprintPlacement` 三字段，未
  声明/畸形为 None 不猜；畸形/重复/多余
  token 逐项计
  `footprint_margin_unknown_count`，首合
  法胜、畸形首声明不阻断后续合法；
- 绑定成功声明 footprint 数（含零声明）
  计 `footprint_solder_mask_margin_count`
  / `footprint_solder_paste_margin_count`
  / `footprint_solder_paste_margin_ratio_count`，
  入披露白名单动态入 summary/scan；
- 覆盖仲裁：逐焊盘声明在场（含零声明）
  胜，缺失/畸形无合法声明时继承 footprint
  默认，有效值入 Pad；`pad_*_count` 口径
  改为有效值在场焊盘数（VW 为声明焊盘
  数，继承焊盘现计入）；
- scan 放置表 footprint 默认非零值以
  `footprint_solder_*` 键与逐焊盘有效值
  去重表分开披露，零/未声明不虚构键；
- 开窗/钢网几何未建模，只解析披露不判
  定（同 VW/VV 口径）。

## 2. 板框 Edge.Cuts 段 stroke width 非零披露

合成证明改前真洞：`gr_rect` 板框
`(stroke (width 0.1))`、旧式直挂
`(width 0.05)`、`fp_line` 非零宽整段忽
略零信号——切割中心线与板边口径含糊
（KiCad 要求板框宽度为零）无从归因。
真实 fixture 两板 sht40 板框 gr_rect
width 0.1 亦在此列。

现 gr_*/fp_* Edge.Cuts 图元逐图元计
`board_edge_nonzero_stroke_count`（段数
无关，gr_curve/fp_curve 几何不猜与宽度
披露分开同账），入披露白名单；`(stroke
(width W))` 与旧式直挂 `(width W)` 同口
径收集首合法胜，畸形（缺值/多余 token/
非数/负值）/重复 width 逐项计
`board_edge_unknown_count`；零宽/未声明
不计，非 Edge.Cuts 图形不计；段表仍按
中心线绑定、铜边距判定不变。sht40 两
fixture summary 精确字典断言同步加
`board_edge_nonzero_stroke_count: 1`
（真实非零披露，非阈值调整）。

## 3. check3 roundrect 焊盘圆角舌形 gap

几何 sound pin 锁定：40×20 mil、ratio
0.25（半径 5、角心 (15, 5)）边/顶舌尖
gap 精确 0.5，对角舌尖采样弦口径
0.5~0.52（实测 0.519），矩形角外舌正
gap（圆角切除无幻影铜，rect 同位为
负）、角内舌负 gap；ratio 0 退化矩形对
角 0.5、ratio 0.5 半圆端边舌尖 0.5/对
角采样口径、未声明默认 0.25 同几何、旋
转 90° 随转；文件解析零 unknown 一元素。

合成另发现真洞：`roundrect_rratio` 超
[0, 0.5]（如 0.6/负值）此前整焊盘铜静
默消失（假绿方向），重复/多余 token/畸
形静默首胜或回退默认。现逐项计
`pad_roundrect_ratio_unknown_count` 入披
露白名单，首合法胜，无合法声明回退
KiCad 默认 0.25 照常产铜不猜消失；合法
边界 0/0.5 与未声明零计数。

## 4. VW 交叉验证窄残留四项

- 共线 `_orient` 长度归一小容差：精确零
  判定对斜线十进制端点（叉积 ~1e-5）漏
  计共线重叠，现垂距 |orient|/段长
  <= 1e-6mm 判共线，平行偏移 0.001mm
  不计，pin 锁定；
- 去重键量化归一：坐标量化到 1e-6mm 网
  格无序比较，端点微差 4e-7mm 同段判重
  复、1e-4mm 判异段（共线重叠兜底），量
  化边界口径注释明示，不做传递聚类；
- margin 合法重复计数语义注释对齐：
  pad/footprint 两级合法重复（含同值）均
  计 unknown 为冗余声明披露、非冲突才
  计，同值重复 pin 锁定；
- cli 零值过滤显式化：`if value:` 改
  `value is not None and value != 0.0`，
  零声明不入值表口径不变。

## 5. 零案例对账与测试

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
/ check2 69 / check3 122→123 / check4 132
/ kicad 82→85，总函数 668→672，coverage
audit rc=0。结案门：提交版树
`git archive 7d2917b` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。（注：VX 三测试初版误置于
test_kicad `__main__` 块之后、plain runner
未执行，结案门计数核对发现后已移至文件
尾并复跑 85 全过。）

## 6. VY 提案

KiCad footprint 级 clearance 默认声明与
逐焊盘 clearance 覆盖仲裁披露 + 板框
Edge.Cuts 段 fill 非 none 完整性披露 +
check3 trapezoid 焊盘 rect_delta 舌形
gap，三面实质复核。
