# Round VB 报告（queue H step 177）

基线 `1586daa`，代码+测试提交 `6b5b7e5`（check1/check2/kicad + 三测试文件 + README，7 文件，464+/25−），未 push。

## 1. KiCad .kicad_sch junction 落 bus 段与 bus_entry bus 侧直连标号传播

合成证明先行：两 bus 内部交叉无 junction 不连（同名异岛）、junction 落 bus 交叉点连通——探针全口径正确；成员/全局标号恰落 entry bus 点此前只计 `kicad_sch_bus_labels` 不传播（对侧桩同名亦不连、引脚网名 None）；落 bus 中段/bus 类标号落 bus 点不传播；wire 交叉 bus 带 junction 不误连。

修复：bus 侧直连标号（成员/单网类、含 sheet pin）收集后恰落 entry bus 点（0.01mm 容差）时与 wire 侧直连同口径归该 entry 参与同名虚拟配对，`bus_labels` 计数保留披露；中段落点不匹配任何 entry bus 点，仍只计数不传播（给整条 bus 命名不标识单个 entry 成员）。check1/check2 同账。pin：`test_vb_kicad_sch_junction_on_bus_bus_side_direct`（bus 交叉两形态、bus 侧直连成员/全局、中段/bus 类不传播、wire×bus junction）。

## 2. KiCad zone priority 降级与 netclass track_width/diff_pair_width 未知逐区披露

合成证明先行：`track_width`/`diff_pair_width`（及 `clearance`/`diff_pair_gap`）零声明此前入表恒不触发且阻断后续合法声明（同 VA via 零），规则静默消失零披露。

修复：全部 netclass 规则零声明按畸形计 `netclass_unknown_count`、后续合法补位绑定；只有零声明不入表、unknown 经逐网归因入 priority detail 逐侧披露。重复合法首胜、额外 token 计数照常绑定、负值不入表 pin 锁定。pin：`test_vb_zone_priority_track_diff_width_zero_unknown`（四规则零补位、只有零、重复/额外/负值）。

## 3. check3 环形圆与 custom anchor rect + gr_poly fill none 描边组合

探针全口径正确 pin 锁定，无代码修复：fill solid 方块舌尖负半环宽 −0.75、fill none 只描边对内缘间隙 1.0、零宽 none 只剩锚点矩形 gap 4、宽描边够到舌尖负 gap、旋转 45/90/180 一致、凹 L 形缺口舌尖只对锚点 gap 4.5、重复闭合点不改判。pin：`test_vb_annulus_custom_anchor_rect_gr_poly_fill_none_gap`。

## 4. VA 交叉验证窄残留四项

1. direct_root 键改匹配到的 entry 点坐标+scope：同 entry 两直连标号坐标跨 round(2) 舍入界（59.996/60.006）此前分裂两合成根误报同名异岛，现同根。
2. at_attached_point 带 scope 过滤（改 `matched_attached_point(p, scope)` 返回匹配 entry 点）：异页同坐标 entry 不串页附着，单元 pin（KiCad 单页 scope 恒 0）。
3. junction 两键非互斥与非交叉 junction 口径明示：`kicad_sch_junctions` 为总数（含畸形）、`kicad_sch_malformed_junctions` 为其子集；junction 偏离交叉点落单段合法不计畸形、亦不使交叉连通，pin 锁定。
4. README 测试分项注明仅 check1~check4，其余脚本含 kicad 57 等计入总数。

四项 pin 并入 check1 VB 测试与 README。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 42→43、check2 62、check3 99→100、check4 131、kicad 56→57，含 coverage audit；测试函数 602→605，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 369B `18d10b724994`、check4 5233B `2e6a60f3364a`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 6b5b7e5` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VC 提案（实质面）

1. KiCad .kicad_sch bus_entry 双侧直连标号冲突与 sheet pin bus 侧直连传播复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass 规则跨类同网最大值/冲突未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor rect + gr_circle fill none 描边组合舌形 gap 取样边界复核。
