# Round UY 报告（queue H step 174）

基线 `17049c3`，代码+测试提交 `13cb536`（check1/check2/cli/kicad + 三测试文件 + README，8 文件，460+/20−），未 push。

## 1. KiCad .kicad_sch hierarchical sheet pin 与 bus label 网名传播

合成证明先行：sheet pin `SIG_A`/`SIG_B` 经 wire 接 R1 两脚，check2 引脚 net 为 `None`（pin1 反被总线标号整串 `DATA[0..7]` 冒充单网赋网），check1 零 finding（sheet pin 未连不报）；总线标号落 bus 段误报 `NET_FLAG_UNATTACHED`。

修复：check1/check2 同口径——sheet `pin` 子节点按标号点入判定（网名沿 wire 传播、未落 wire 报 NET_FLAG_UNATTACHED、uuid 入 detail）；总线标号/总线 pin（`DATA[0..7]` 范围、`{SDA SCL}` 组语法）计 `kicad_sch_bus_labels` 不猜单网，成员标号 `DATA[0]` 仍单网；畸形 pin（无名/无 at）计 `kicad_sch_malformed_sheet_pins`，`bus_entry` 计 `kicad_sch_bus_entries`，三键入 cli 动态披露白名单。pin：`test_uy_kicad_sch_sheet_pin_bus_label_propagation`（SIG_A 传播、异名冲突不猜、ORPHAN 未连、三计数、check1/check2 同账）。

## 2. KiCad zone priority 降级与 polygon/filled_polygon 未知形态逐区披露

合成证明先行：priority 2 zone 带未知子节点 + polygon 多余子节点 + filled 缺 layer，板级 `zone_unknown_polygon_count=3`，但 priority 降级 detail 无归因（同 UX fill/connect 缺口）。

修复：Zone 新增逐区 `unknown_polygon_count`（解析期板级计数差分，含未知 zone 子节点），priority detail 非零逐侧披露 `zone_unknown_polygon_count_a/b`，逐区与板级同账，只披露不改判。pin：`test_uy_zone_polygon_unknown_and_custom_anchor_unknown` 前半。

## 3. check3 环形圆与 custom anchor circle + fill none 组合舌形 gap

合成证明先行：anchor circle（短边半径实心盘）与同心 gr_circle fill none 环带组合，内腔被锚点铜填实；未知 `(anchor bogus)` 静默回退 rect、未知图元 kind 整图元静默丢弃，铜形消失无信号。

修复：未知 anchor（重复 options/anchor、缺值、多余项、未知值）与未知图元 kind/裸标量逐项计 `custom_primitive_unknown_count`（新 board 字段，入披露白名单供 cli scan/check3 动态披露），判定口径不变（未知 anchor 回退 rect、未知图元不猜几何）。anchor circle + fill none 环带组合 pin：锚点盘 (10,0) + 环带 (20,10) 两圆元素，同心环形圆舌尖 gap=0 接触不假绿、小圆落腔内按锚点盘判负、无锚点铜对照 gap=+2。pin：`test_uy_annulus_custom_anchor_circle_fill_none_tongue_gap` + kicad UY 测试后半。

## 4. UX 交叉验证窄残留四项

1. scan 角度畸形计数披露：`at` 角度畸形（含 bool）此前静默回退 0，现计 `kicad_sch_malformed_symbol_angles`，回退口径不变，入 cli 白名单。
2. unit 畸形计数披露：check1/check2 unit/convert 畸形（含 bool）此前静默按默认选引脚，现计 `kicad_sch_malformed_unit_inputs` 两路同账；scan 复用 loader 计数不重复计，放置表回退 1 不变。
3. custom 图元未知 fill 值计数：fill 值非 solid/none（或缺值）此前静默保守实心，现逐项计 `custom_primitive_unknown_count`，保守实心口径明示不变。
4. gr_line fill none pin：无填充语义、描边铜照常（线矩形+两端帽），不计数，元素数 pin 锁定。

四项 pin 并入 check1/kicad UY 测试。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 39→40、check2 62、check3 96→97、check4 131、kicad 53→54，含 coverage audit；测试函数 593→596，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 13cb536` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. UZ 提案（实质面）

1. KiCad .kicad_sch bus member label 与 bus_entry 网名传播复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass/keepout 未知形态逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor rect + gr_arc fill 声明组合舌形 gap 取样边界复核。
