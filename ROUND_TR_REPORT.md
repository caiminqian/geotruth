# Round TR Report（queue H step 141）

基线 `48f3732`（Round TQ report）。三实质面横扫 + TQ 交叉验证四窄残留，合成证明先行，真洞修 + pin。

## 1. check1/2 层次页端口跨页连接面

真洞：带 `Designator` + `Global Net Name` 的层次页 sheet 符号/端口实例，模板 pin 点落在导线上、原点不在导线时，check1 误报 `NET_FLAG_UNATTACHED` + `WIRE_ENDPOINT_NEAR_MISS`，check2 网络不传播（S1/R1 pin 均为 `None`）；纯多 pin 端口一 pin 接一 pin 悬空同样误报未接。

修复口径：

1. flag 实例按组判附着：纯标签用模板 pin 点（无模板用原点），任一 pin 附着即整组附着，根取全部附着点——保留 Round TN「导线只过原点不算纯偏移标签附着」语义。
2. Designator+net 实例以原点为标签主点、模板 pin 点为附着回退：原点附着时只命名原点分量（保留 Round TJ「器件 pin 在异网不被实例标签命名」），原点未附着时用附着的模板 pin 分量。
3. 全未附着组只报一条 `NET_FLAG_UNATTACHED`（首候选点）；已附着组的候选点不再作 near-miss 靶点，floating-wire 判定仍用全部候选点。
4. check2 `label_points()` 与 check1 同口径镜像。

非洞探针（不改）：子页端口未接而父页同名已接仍正确报未接、子页器件 pin 保持 `None`；标签只在第 1 页、器件在第 2 页无标签时 pin 网络保持 `None`，不猜。

pin：`test_tr_hierarchy_sheet_port_group_attachment`（check1）、`test_tr_hierarchy_sheet_port_net_propagation`（check2）。

## 2. check4 %SR/%LP 几何面

真洞两处：

1. `%SR` 块内 `%LPC` 未配 `%LPD` 时极性泄漏到块后，块后 dark flash 全被当 clear 吞（pad 端点消失、`clear_primitives` 多计）。修复：SR 栈记录开块时极性，关块（含嵌套/畸形/tainted 同一 pop 路径）恢复；孤立 `%SR*%` 不恢复任何状态。反向对照（块前 clear、块内 dark、块后恢复 clear）一并 pin。
2. 畸形极性命令（`%LP C*%`、`%lpc*%`、`%LPX*%`）此前静默忽略零披露。修复：新增 `malformed_polarity_command_count` 与动态键 `malformed_polarity_commands`（非零才出现），不猜不应用极性，后续 flash 仍按 dark 候选但带披露。

已探行为 pin/确认：`%SRX0...` 与 repeats>1 零步长 repeat 畸形披露在位；SR 内嵌 `%AB`、`%AB` 内嵌 SR 行为正确；`%AB` 内 `%LPC` 不泄漏；未知扩展命令 `%ZZFOO*%` 仍静默忽略（本轮不改）。

pin：`test_tr_sr_polarity_restore_and_malformed_lp`。

## 3. KiCad netclass/padstack 面

真洞三处：

1. netclass clearance 整段忽略、只按全局 6 mil 判，高压网间距假绿。修复：解析 `(net_class "name" "desc" (clearance mm) (add_net "GND")...)`，`net_clearances` 以 mil 存、多类取 max，畸形/非有限 clearance 不猜跳过；`check_board()` 按 `max(min_spacing, 全部 netclass clearance)` 扫描后按对阈值 `max(min_spacing, net_a, net_b)` 过滤 `SPACING_VIOLATION` 并重写 detail 阈值与消息，`FOREIGN_NET_SHORT` 接触恒保留。探针：边距 0.2 mm=7.87 mil，无 netclass 零 finding，0.3 mm 规则下 HARD SPACING 阈值约 11.811 mil；单侧绑定同样生效；`clearance inf` 不猜。
2. padstack 逐层尺寸忽略、每层按基础 size 判，假 SHORT。修复：`Pad.padstack_layers` 解析 `(padstack (layer "F.Cu" (shape rect) (size w h))...)`（严格有限正尺寸，畸形层跳过）；`to_check3_elements()` 逐层发形——padstack 列明层用该层 shape/size 单层发，其余铜层用基础形。探针：通孔 pad 基础 2×2、F.Cu 0.5×0.5、B.Cu 2×2，F.Cu 邻 pad 不再假报，邻 pad 移 B.Cu 仍判 SHORT。
3. via 规范形态 `(via (size 0.8) (drill 0.4)...)` 的 drill 此前恒 `None`（只认 `(size diameter drill)` 第二值）。修复：`(drill ...)` 严格解析作回退，旧形态优先。

未修（探过、留 TS）：pad 级 `(clearance 0.3)` 覆盖仍不生效。

pin：`test_tr_netclass_padstack_and_via_drill`。

## 4. TQ 交叉验证四窄残留

1. G02/G03 route 弧段：此前按弦对账，源孔落弧上误报 MISSING+EXTRA、落弦上假匹配。修复：模态弧向（G02 顺/G03 逆，G00/G01/G05 清除），I/J 为起点到圆心偏移，弦高上限 0.02 mil 采样（封顶 8192）存 `DrillPoint.segment_via`，两端互记反序中间点，对账（missing 与 extra 两侧）按采样折线段、不留弦段；无 I/J 退弦口径不猜圆心。pin 含弧上匹配干净、弦上假匹配被拒（`DRILL_HOLE_MISSING`+`DRILL_HOLE_EXTRA`）。
2. clear 极性 flash 中心不进 bbox：此前远处 clear flash 把 bbox 拉大（探针 100 mm），修复后只 dark flash 中心进 bbox，保留 TQ 前向 flash 中心进口径。
3. extra 参数只剥尾部空段：`2XX2X9` 中间空段计数触发 `extra_aperture_parameters`，`2X2X9X` 尾部空段仍不计。
4. keepout 合并口径文档化：同一图元、同一限制集的多个 keepout 区（含通配多层展开、重复区）合并为一条 `KEEPOUT_VIOLATION`，`detail.layer` 取首个命中层，限制集不同才分开报；代码注释 + 重复区 pin（`test_tr_keepout_merge_caliber`）。

pin：`test_tr_tq_residuals_arc_clear_bbox_extra_middle`（check4）、`test_tr_keepout_merge_caliber`（kicad）。

## 5. 测试与零案例对账

全套 plain runner 20 脚本 rc=0（`rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：

- check1 36（基线 35）、check2 60（59）、check3 65（65）、check4 103（101）、kicad 21（19）；
- 其余：arc_polyline 5、check3_dedup 12、disposition 16、pad_geometry 3、pad_hole_geometry 8、pad_zero_copper 5、pour_semantics 6、transform_matrix 8，attribute/inject/report_html PASS，check4_coverage_audit/demo_fixture/golden/sixlayer_v2 rc=0。

零案例同法序列化（`cli.check1/2/3/4` + `json.dumps(sort_keys=True, ensure_ascii=False)`，剥 `tests/fixtures/`）改前/改后 `cmp` 逐字一致，无 `malformed`/`unclosed`/`discarded` 键：

- check1 41 B sha256 `2ef5570d97fc…`
- check2 1206 B sha256 `613f962fc888…`
- check3 319 B sha256 `0048260d9045…`
- check4 6473 B sha256 `c88a86db72b6…`

## 6. TS 提案

TS：KiCad 规则面横扫——pad 级 `(clearance)` 覆盖、netclass `diff_pair_gap`/`track_width` 与 zone `connect_pads` 热焊盘间隙的合成证明与修复，兼 Gerber `%SR`/`%AB` 内光圈选择状态作用域横扫。
