# Round VH 报告（queue H step 183）

基线 `ea155fb`，代码+测试提交 `68c9b8d`（check1/check2/cli/kicad + 三测试文件 + README，8 文件），未 push。

## 1. KiCad 电源符号多 unit/style 引脚选择与 bus_entry 双侧直连组合仲裁

合成证明先行：unit2+convert yes 选 `_2_2` 脚落 wire 桩附着、合法形态零计数 pin 锁定。真洞：unit 0/负值、style 3+ 非法值照常入选、引脚整组静默落空，电源符号还回退实例原点冒充网名点（原点落桩假附着）；重复 unit/convert 只取首个、convert 与 body_style 冲突恒 body_style 胜，全无信号；重复 lib 符号后声明静默覆盖先声明；lib pin at 畸形静默丢弃。修复：共享 `_kicad_unit_style` 逐声明校验计数（重复/额外 token 逐个计、unit<1 或 style 不在 (1,2) 计畸形不入选、convert/body_style 异值冲突计 1 且 body_style 胜口径不变），选脚落空计 `kicad_sch_symbol_without_selected_pins` 且 lib 在场时不回退原点（lib 缺失原点回退不变），重复 lib 首胜计 `kicad_sch_duplicate_lib_symbols`，畸形 pin 逐个计 `kicad_sch_malformed_lib_pins`，三键入 cli 白名单，check1/check2/scan 同账（scan unit 显示同口径回退 1）。pin：`test_vh_kicad_sch_power_unit_style_selection`。

## 2. KiCad zone priority 降级与 netclass add_net 网名大小写/空白归一未知逐区披露

合成证明先行：精确网名零计数、绑定生效 pin 锁定。真洞：add_net `" GND "` 原样入绑定表与归因键，clearance 绑幻影网名不生效、unknown 归因 zone priority detail 查无；add_net `"gnd"` 对声明网 `"GND"` 大小写异名同理归因落空。修复：空白去首尾绑定/归因且空白形态本身计 unknown；大小写异名不绑定（KiCad 网名大小写敏感）但 unknown 归因唯一大小写折叠匹配的声明网（仅披露归因），detail 逐侧披露，scan 同账。pin：`test_vh_zone_priority_netclass_add_net_name_normalize`。

## 3. check3 环形圆与 custom anchor rect + gr_poly fill solid 凹多边形舌形 gap

合成证明先行：凹 L 形缺口舌尖正间隙 0.5、实心区负 gap、描边半宽扩入缺口、重复闭合点/反序/旋转 90 度口径一致 pin 锁定。真洞：custom 锚点 size 任一维为 0 时 emit 尺寸门整 pad 图元全丢，异网舌尖落图元铜假绿。修复：零锚点只跳锚点本身（rect/circle 退化不产铜），图元照常入判定；非 custom 零尺寸无铜口径不变。pin：`test_vh_annulus_custom_anchor_rect_gr_poly_concave_gap`。

## 4. VG 交叉验证窄残留四项

1. arc mid==start/mid==end 退化 pin：采样只剩两端点、扇区按 start-end 小弧（45 度舌尖负、135 度正间隙），不绕大弧不崩溃（并入 check3 VH pin）。
2. 电源脚落标号点（非 wire 段）+另一脚落 entry bus 点的 bus 在场口径 pin：电源实例不保留非真附着 wire 点、不报电源未附着；标号本身未落导线的 NET_FLAG_UNATTACHED 照常，bus_labels 披露 1（并入 check1 VH pin）。
3. 虚拟去重非传递/顺序依赖注释披露：容差"近"关系非传递，链式偏移 0/0.008/0.016mm 下贪心首胜保留虚拟对条数随 entry 声明序 3 vs 2，pin 锁定；不作传递闭包归一（避免链式并岛误并）。
4. 注释 0.014 与报告 0.0113 统一：check1 冲突去重注释改对角偏移 (0.008,0.008) 欧氏 0.0113mm，与 VG 报告/测试口径一致。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 48→49、check2 62、check3 105→106、check4 131、kicad 62→63，含 coverage audit；测试函数 620→623，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 50B `97f2c10568d7`、check2 586B `c2ad65c08fc8`、check3 326B `7297dd94e342`、check4 1733B `a13021f0198d`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 68c9b8d` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VI 提案（实质面）

1. KiCad .kicad_sch 电源符号 mirror/旋转与多 unit/style 选脚组合仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass add_net 差分对端大小写/空白归一未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor circle + gr_poly fill solid 凹多边形舌形 gap 取样边界复核。
