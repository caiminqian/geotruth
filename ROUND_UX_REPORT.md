# Round UX 报告（queue H step 173）

基线 `8721f34`，代码+测试提交 `34f031c`（cli/check1/check2/kicad + 三测试文件 + README，8 文件，687+/23−），未 push。

## 1. cli scan 原理图侧 .kicad_sch 路由

合成证明先行：含 lib_symbols/2 symbol/wire/label/bus/sheet/no_connect 的 .kicad_sch 经 `cli.scan` 输出 `inventory={}`、`placements=[]`、只带 `malformed_record_lines=12`——落入 .esch2 记录解析静默零元素。check1（UV）/check2（UW）已直解、scan .kicad_pcb 已路由（UT），唯 scan 原理图侧未收尾。

修复：`cli._scan_kicad_sch` 直解 root 子节点。inventory 为 lib_symbols/symbols/labels/wires/buses/sheets/no_connects/junctions 计数；placements 为 symbol 实例（part_id 位号或 lib_id、Footprint/Value/Reference 属性、lib_id、坐标 mm 明示 `units`、rotation/mirror/unit）；bus/sheet/畸形 wire 点/重复属性/电源无网名/mirror 畸形计数复用 check1 `_load_kicad_sch` 同口径动态披露，零计数不虚构键。`at` 畸形的 symbol 保留放置行、坐标 None 并计 `kicad_sch_malformed_symbol_positions`，不猜坐标不静默消失。根节点非 kicad_sch 抛 ValueError，cli rc=1。usage 同步。pin：`test_ux_cli_scan_kicad_sch_routing`（计数/放置字段/披露键/干净页零键/畸形根）。

## 2. KiCad zone priority 降级与 fill/connect_pads 未知形态组合仲裁

合成证明先行：priority 2 zone 声明 `(fill bogus)` + `(connect_pads bogus_mode (clearance xyz))` 与 priority 1 zone 外框重叠，板级计数 fill=1/connect=2，但降级 detail 无任何 fill/connect 未知归因（只有对方 connect clearance），fill yes/no 与 connect 模式亦不入 detail——裁决对象声明畸形（未知 fill 当 yes 有铜、畸形 clearance 回退全局）无从归因。

修复：Zone 新增逐区 `unknown_fill_count`/`unknown_connect_pads_count`（解析期板级计数差分，板级口径不变）与 `connect_pads_mode`（首声明合法模式 yes/no/thru_hole_only，畸形/未声明 None 不猜）。priority 降级 detail 逐侧披露 `zone_fill_*`（恒）、`zone_connect_pads_mode_*`（合法才）、`zone_unknown_fill_count_*`/`zone_unknown_connect_pads_count_*`（非零才）。只披露不改判。pin：`test_ux_zone_priority_fill_connect_unknown_arbitration`（逐区与板级同账、detail 逐侧、干净声明不虚构未知键）。

## 3. check3 环形圆与 custom gr_circle/gr_rect fill none 舌形 gap

合成证明先行：同 UW gr_poly 口径，gr_circle/gr_rect `(fill none)` 解析期丢 fill 恒 `fill=True`，元素为实心圆盘/实心圆角矩形——内腔幻影铜，舌形元素落腔内假 HARD、环形圆舌尖伸入腔内归因误导。

修复：解析层 fill 捕获扩至 gr_circle/gr_rect（gr_line/gr_arc 无填充语义恒 True）。gr_circle fill none 成环形圆元素（外半径+半宽、洞半径 max(0, 半径−半宽)，check3 `hole_radius` 精确判定无采样；描边吞没圆心洞为零退回实心盘，零宽 fill none 无铜不产元素）。gr_rect fill none 四边描边矩形+四角圆盘（圆 join，退化线/点同成胶囊/圆盘，零宽无铜）。fill solid 口径不变。pin：`test_ux_annulus_custom_gr_circle_rect_fill_none_tongue_gap`（环带 gap=3 精确、洞半径 5mil、内腔间隙为正、矩形描边 gap=3/9 元素、零宽无铜、解析 fill 捕获）。

## 4. UW 交叉验证窄残留五项

1. gr_poly 畸形点计数键+cli 白名单：畸形 xy 整图元丢弃此前零计数，现逐畸形点计 `custom_primitive_malformed_point_count`（board 字段），入 `ZONE_DISCLOSURE_KEYS` 白名单供 cli scan/check3 动态披露。pin 并入 kicad UX 测试（2 畸形点、scan/check3 键在场）。
2. keepout 多余项/嵌套形态入逐区披露名：`(tracks not_allowed extra)` 多余项、 `((vias not_allowed))` 嵌套、裸标量此前只计数不入逐区表，现限制名/可读名入 `keepout_unknown_restrictions`，限制集与板级计数不变。pin 同上（tracks/vias/bogus_scalar 三名、计数 3）。
3. wire xy 多余 token 计数：`(xy x y extra)` 此前静默忽略，现 check1/check2 逐多余 token 计 `kicad_sch_malformed_wire_points`，点几何照常不猜 token 语义。pin 并入 check1 UX 测试（2 token 两路同账）。
4. check2 退化点计数与 check1 对齐：同点重复 wire 此前 check2 静默跳过，现同键 `malformed_check1_degenerate_line_inputs` 计数；bus 退化段同 check1 计 `kicad_sch_bus_segments`。pin 同上（两路三键同账）。
5. 删 mirror 死赋值：check1/check2 `_load_kicad_sch*` 中 `mirror = mirror_tokens[0]...` 赋值后从未读取（翻转走 mirror_tokens 逐个应用），两处删除，行为不变。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 38→39、check2 62、check3 95→96、check4 131、kicad 52→53，含 coverage audit；测试函数 590→593，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 34f031c` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. UY 提案（实质面）

1. KiCad .kicad_sch hierarchical sheet pin 与 bus label 网名传播复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 polygon/filled_polygon 未知形态逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor circle + fill none 图元组合舌形 gap 取样边界复核。
