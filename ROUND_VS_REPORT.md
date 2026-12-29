# Round VS 报告（step 194，实质面）

基线 `dd07e81`，代码提交 `c939218`（5 文件
+656/−35）。三面合成证明先行、真洞修+pin；
VR 交叉残留五项全落地（§4）。未 push，stage
按文件名，未碰无关脏报告 EQ/ES/EX/FL/HS/IA/JE。

## 1. setup min_microvia_*/min_copper_edge_clearance

合成证明改前：三规则不在 VR 四规则名单整段
静默忽略，unknown 零计数——声明
0.5/0.25mm microvia 下 0.3/0.1mm 微孔、声明
0.5mm 铜边距下焊盘压 Edge.Cuts 板边全假绿
（findings 空）。

现七规则绑定入判定：

- min_microvia_diameter/drill 入 micro via
  required 取大（通孔不受约束，分流反向同
  VQ），detail 披露 `board_min_microvia_*`；
  尺寸零值/dia<drill 组合逐项计
  `board_setup_unknown_count`，首合法胜。
- min_copper_edge_clearance 按 Edge.Cuts 板框
  段与铜元素距离判定，报
  `COPPER_EDGE_CLEARANCE_VIOLATION`（HARD，
  detail 带 gap/threshold/board_min_*）；零
  声明合法同 min_clearance。POUR 外框意图
  轮廓不判、FILL 实铜照判；同图元多层/弧
  段组去重同 keepout 口径。
- 顶层 gr_line/gr_rect/gr_arc/gr_circle/
  gr_poly（layer Edge.Cuts）此前整段忽略，
  现逐段绑定 `board_edge_segments`（弧/圆
  采样弦高口径同 `_arc_sample_points`）；
  gr_curve 贝塞尔不猜、畸形点/退化矩形/
  重复 layer 逐项计 `board_edge_unknown_count`
  入披露白名单；非 Edge.Cuts 图形不计数。
  声明边距却无板框段计 unknown 一（板框在
  footprint fp_line 等未建模形态同此归因，
  不猜几何）。

pin：`test_vs_setup_microvia_edge_clearance_allow_flags`
（kicad 74→75，含边距满足不报、通孔豁免、
畸形计数、scan 披露）。

## 2. footprint attr allow_* 声明绑定披露

合成证明改前：`allow_soldermask_bridges`/
`allow_missing_courtyard` 只认 token 不绑定，
FootprintPlacement 无字段、scan 放置表不可
见——封装容忍声明误读为未声明。

现逐 token 绑定
`allow_soldermask_bridges`/
`allow_missing_courtyard`，cli scan 放置表
动态披露（非默认才入表，同 VQ 装配标志口
径）；重复 token/attr 节点计数口径不变。

pin：同 §1 函数。

## 3. check3 anchor oval 与 gr_arc fill none 环带

几何 sound pin 锁定：半圆弧环带外缘/内腔舌
尖 gap 0.5（采样误差 ≤0.02mil）、端帽精确
0.5、缺失半圆无幻影铜（gap 12.5）、零宽
none 只剩胶囊、fill solid 扇区内腔负 gap、
描边吞腔负 gap、旋转 90° 弧随转至 -x 半
圆、竖 oval 长轴舌尖采样口径。文件解析
anchor oval + gr_arc fill none 零 unknown、
锚点+弧段多元素。

pin：`test_vs_annulus_custom_anchor_oval_gr_arc_fill_none_gap`
（check3 117→118，runner 硬编码计数同步）。

## 4. VR 交叉残留五项

- setup 声明在场即披露 `board_min_clearance`：
  间距处入块门由 `setup > min_spacing` 改
  `setup > 0`，POUR 余量遍入口门由
  `setup > pour_clearance` 改 `setup > 0` 且
  早退分支同披露——两处统一 >0 口径，判定
  不变。pin：setup 0.1mm 小于全局门槛时
  间距/POUR detail 皆带 board_min。
- POUR `required_label` 相等优先级明示：
  pad > diff_pair_gap > setup > netclass >
  connect_pads > 全局假设（setup 与 netclass
  相等标签归 setup；setup 须严格大于 base
  才入标签，等于 base 归 connect/全局）。
  pin 两形态，detail 逐项披露不变。
- 双 attr 节点双 mount token 计数口径明示：
  `(attr smd)(attr through_hole)` 重复节点
  一 + mount 冲突一共二，单节点双 token
  只计冲突一，mount_type 皆 None。pin。
- setup 多余 token 口径明示：整项不绑定、
  合法值亦不取，后续合法同名照常绑定；
  缺值同口径。pin。
- 测试文件尾多余空行清理：test_kicad.py /
  test_check3.py 本轮新增函数后三空行改两
  空行。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
cmp 一致：check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改前改后
相同；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 118 / check4 132 / kicad 75，
总函数 655→657，coverage audit rc=0，README
计数同步。结案门：提交版树 `git archive c939218`
解包 52 字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. VT 提案

KiCad setup min_hole_to_hole/min_hole_clearance
全局规则判定 + footprint fp_line/fp_arc
Edge.Cuts 板框段绑定披露 + check3 anchor oval
与 gr_line fill none 宽描边舌形 gap，三面实质
复核。

待协调方：`push_github.py dd07e81` 同步 + 真 diff
交叉验证 + 派 VT。
