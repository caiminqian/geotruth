# Round TT 报告（queue H step 143，实质面）

基线 `e19ab84`，代码提交 `971a373`。合成证明先行，四面真洞 + TR/TS 交叉残留五项，全部修 + pin。

## 1. Gerber modal 状态作用域

- %SR 块内 G02/G03 插补泄漏出块：块后直线变弧；反向块内 G01 吞块前 G02，块后弧变直线。G74 单象限同样泄漏污染块后弧。SR 栈现保存/恢复 interpolation 与 single_quadrant（与极性、光圈选择同一 pop 路径，嵌套/畸形关闭同口径）。
- %AB 模板内 modal 本不泄漏（吞没捕获），pin 锁定。
- TR 残留：drill route 弧后直段覆写 `segment_to` 时清 `segment_via`（G85 槽配对同），中间点不再挂 77 个旧弧采样。

## 2. KiCad via / thermal 规则面

- netclass `via_dia`/`via_drill` 此前整段忽略：小于声明的外径/钻孔现报 `VIA_DIAMETER_VIOLATION`/`VIA_DRILL_VIOLATION`（HARD，等值不报，钻孔未声明不猜，畸形单项跳过）。
- zone `thermal_bridge_width < min_thickness` 现报 `THERMAL_BRIDGE_WIDTH_VIOLATION`（辐条不生成、连接意图失效）。`thermal_gap` 是同网热焊盘间隙，不改异网 anti-pad 余量口径（connect_pads clearance），pin 锁定：connect 0.05 + thermal_gap 0.5 时 margin 3.9mil 仍 WARN。
- TR 残留：detail `threshold` 只写 SPACING_VIOLATION，SHORT 还原全局 min_spacing，不被 netclass 抬高的 scan_threshold 污染（改前 11.811，改后 6.0）。
- TR 残留：padstack `*.Cu` 通配展开（显式列明层优先，通配补余下焊盘铜层；改前回退基础 2×2 假报 HARD SHORT）；未识别列明层计数 `padstack_unrecognized_layer_count` 披露。
- TS 残留：connect_pads 间隙重判限定 `foreign_kind == "PAD"`，LINE/VIA 维持全局 pour_clearance 口径；detail `pour_clearance` 只在 FOREIGN_NET_SHORT 且 margin 有效分支内赋值。

## 3. check3 POUR 多边形洞环/岛环面

- 多环 path 此前只取首环：洞环丢弃致落洞内异网元素假报、并列岛铜漏报。现逐环解析，按包含深度分类：偶数深度外环（并列岛各自成元素）、奇数深度为最近外环祖先的洞环；`Polygon.holes` 建模，铜区 = 外环减洞环，距离/containment margin/去重身份键全线带洞环。退化环计数口径不变，单环行为不变。
- 合成验证：via 落洞心 = SPACING 5.0mil（非 SHORT）；压洞边铜 = HARD；岛上 via 被看见 WARN；铜内 via 口径不变。bowtie 奇偶口径不变（TI pin）。

## 4. 测试与零案例

- 全套 20 脚本 plain runner 全绿（`rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 65→66 / check4 104→105 / kicad 22→23。
- 零案例改前基线 vs 改后同法序列化 `cmp` 四文件逐字一致：check1 41B `2ef5570d97fc…`、check2 2129B `0524635de254…`、check3 354B `79ca6e3510b4…`、check4 5143B `04c41f8b77b3…`，无 malformed/unclosed/discarded 键。

## 5. TU 提案（实质面）

Gerber G36/G37 region 内 modal/极性作用域横扫 + KiCad zone priority 重叠区（同层异网 zone 优先级语义）与 filled_polygon 多环洞面 + check3 POLY/FILL 洞环奇偶复核，各补 pin；交叉验证窄残留追加。
