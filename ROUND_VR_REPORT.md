# Round VR 报告（step 193，实质面）

基线 `b5c4172`，代码提交 `14e5d7e`（6 文件
+521/−30）。三面合成证明先行、真洞修+pin；
VQ 交叉残留五项全落地（§4）。未 push，stage
按文件名，未碰无关脏报告 EQ/ES/EX/FL/HS/IA/JE。

## 1. footprint attr smd/through_hole 与 pad type 对账

合成证明改前：`(attr smd)` 全 thru_hole 焊盘、
`(attr through_hole)` 全 smd 焊盘、双 token
`(attr smd through_hole)`、bogus pad type 全零
信号——attr 安装类型只认 token 不绑定，pad
type 不入模。

现 `FootprintPlacement.mount_type` 与
`Pad.pad_type` 绑定入模：

- 声明 smd 含 thru_hole 电镀焊盘、或声明
  through_hole 只有 smd/connect 焊盘无通孔
  者，逐 footprint 计
  `footprint_mount_type_mismatch_count` 入
  披露白名单。只披露不报 finding：混合焊盘
  封装合法（through_hole 声明带 smd 焊盘不
  计），NPTH 定位孔不触发 smd 不一致。
- 双 token 冲突计 `footprint_unknown_attr_count`
  且 mount_type 不猜为 None；未知 pad type
  逐焊盘计 `footprint_unknown_pad_type_count`，
  几何口径不变。对账按声明焊盘集计（含几何
  畸形被丢弃者）。
- cli scan 放置表动态带 `mount_type`。

pin：`test_vr_mount_type_setup_rules_and_vq_residuals`
（kicad 73→74，含既有 Pad 全等 pin 补
pad_type 三处）。

## 2. board setup 全局设计规则判定

合成证明改前：`(setup (min_clearance 0.3)
(min_track_width 0.25) (min_via_diameter 0.6)
(min_via_drill 0.3))` 整段忽略，7.9mil 间距、
0.1mm 线宽、0.4/0.2mm via 全假绿。

现四规则绑定 `KicadBoard.setup_min_*`（mil）
入判定：

- min_clearance 入间距对阈值与 POUR 余量要
  求取大，detail 披露 `board_min_clearance`；
  零声明合法绑定不降低全局门槛（同 VC）。
- min_track_width 入线宽 required 取大，
  detail 披露 `board_min_track_width`；
  min_via_diameter/drill 入 via required 取
  大（micro via 不受约束，同 VQ 分流），
  detail 披露 `board_min_via_*`。线宽/via
  finding 文案改中性「小于声明」。
- 重复规则/缺值/多余 token/畸形值/尺寸类
  零值/dia<drill/重复 setup 节点逐项计
  `board_setup_unknown_count` 入披露白名单，
  首合法胜、畸形不阻断后续合法；其余 setup
  子节点（stackup/pcbplotparams 等）不计数
  不猜。

pin：同 §1 函数（四规则 finding + detail、
畸形计数 5、micro 豁免）。

## 3. check3 anchor oval 与 gr_poly fill none 舌形 gap

几何 sound pin 锁定：矩形多边形框外缘/内腔
四向舌尖 gap 精确 0.5、角部圆 join 对角
0.828、胶囊顶边主导 0.5、零宽 none 只剩胶
囊、fill solid 内腔实心负 gap、描边吞腔负
gap、旋转 90° 胶囊随转、凹多边形缺口内舌
gap 精确 6（缺口无幻影铜）、2 点退化线段
描边舌尖 0.5。文件解析 anchor oval +
gr_poly fill none 零 unknown、九元素。

pin：`test_vr_annulus_custom_anchor_oval_gr_poly_fill_none_gap`
（check3 116→117，runner 硬编码计数同步）。

## 4. VQ 交叉残留五项

- 别名同值重复不计（仅冲突计）：规范名与
  uvia 别名同值并存豁免重复计数一格，异值
  照计冲突、同形态重复照常计。pin 含同值
  豁免 + 异值计一同账。
- 重复 attr 节点去叠加：重复节点本身计一，
  其内已见合法 token 不再逐个计重复（新
  token 照常绑定、未知 token 照计）；首节
  点内重复 token 照常计。pin。
- excluded_designators 四键并存语义注释：
  check4 明示四键互不排斥、同一位号可入
  多键，消费方不得按互斥口径去重。
- netclass_via_impossible_counted 类型标注
  改 `set[tuple[str, str]]`。
- via 多合法 token 注释与行为对齐：首合法
  胜、后续合法 token 逐个计 unknown（同值
  重复亦计）。pin `(via micro blind micro)`
  计 2、类型 micro。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
cmp 一致：check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改前改后
相同；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 117 / check4 132 / kicad 74，
总函数 653→655，coverage audit rc=0，README
计数同步。结案门：提交版树 `git archive 14e5d7e`
解包 52 字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. VS 提案

KiCad setup min_microvia_diameter/min_microvia_drill/
min_copper_edge_clearance 全局规则判定 + footprint
attr allow_soldermask_bridges/allow_missing_courtyard
声明绑定披露 + check3 anchor oval 与 gr_arc fill
none 环带舌形 gap，三面实质复核。

待协调方：`push_github.py b5c4172` 同步 + 真 diff
交叉验证 + 派 VS。
