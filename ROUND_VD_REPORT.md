# Round VD 报告（queue H step 179）

基线 `9262a43`，代码+测试提交 `3e34a0c`（check1/check2/kicad + 三测试文件 + README，7 文件），未 push。

## 1. KiCad sheet pin wire 侧直连冲突与同 wire 分量多 bus_entry 成员仲裁

合成证明先行：sheet pin wire 侧异名冲突此前已同账计 1 不配对、同名照常传播，pin 锁定。真洞两处：① 同 wire 分量带 `DATA[0]`/`DATA[1]` 两标号挂两 entry 时冲突逐 entry 重复计数（两分量四 entry 计 4，披露随 entry 数膨胀）；② 直连标号/sheet pin 恰落 entry wire 点、bus 段穿过该点且无 wire 桩时，`on_bus_not_wire` 把它 divert 成 bus 侧直连候选，点与 bus 点不重合永不匹配、网名静默丢失（只计 bus_labels，VA 直连口径被 bus 穿点破坏）。

修复：冲突按 (wire 分量集, 名集) 去重计数（同分量同名集计 1、同分量异直连名逐个计、无分量直连冲突逐 entry 计，不配对口径不变）；entry 两端点预扫（与节点序无关），落 wire 点的标号/sheet pin 按 wire 侧直连入判定，兼落另一 entry bus 点时同时入 bus 侧候选并计 bus_labels。check1/check2 同账。pin：`test_vd_kicad_sch_sheet_pin_wire_direct_same_component_entries`。

## 2. KiCad zone priority 与 netclass diff_pair 跨类拆对/同网多类绑定未知逐区披露

探针全口径正确 pin 锁定：P/N 分属两类各带 diff_pair_gap/width 时规则不绑定、逐未绑定网计 unknown 入 priority detail；整对类 + 拆对异值类计 unknown 且整对值不被覆盖；两整对类异 gap 同 width 逐网冲突计 2 取最大；同网多类分绑不同规则各自绑定无冲突；单侧声明只计声明网。pin：`test_vd_zone_priority_netclass_diff_pair_split_multi_class`。

## 3. check3 anchor circle 与 gr_circle fill none 描边舌形 gap

探针全口径正确 pin 锁定，无代码修复：anchor 圆半径取 size 短边半宽，fill solid 整盘 gap −7、fill none 环带内缘间隙 1、零宽 none 只剩锚点圆 gap 4、宽描边够到舌尖 gap −1、内/外缘相切 gap 0、偏心旋转一致、描边吞心退回实心盘、大锚点盖过环带内腔 gap −11、非方 size 不改环带间隙。pin：`test_vd_annulus_custom_anchor_circle_gr_circle_fill_none_gap`。

## 4. VC 交叉验证窄残留三项

1. 跨类冲突逐网精确归因：冲突 unknown 只入冲突网 `netclass_unknown_by_net`，不经 `class_unknown` 全额摊派本类全部 add_net（此前同类无冲突网的 zone detail 亦带冲突计数）；其余类未知仍摊派口径明示。VD pin 补两整对类 detail 精确 1、冲突类含 GND 时 GND 不摊派。
2. 孤立 entry 冲突计数限定 bus_roots 非空：bus 点不落 bus 分量的 entry 本就不配对，名集冲突不计 `kicad_sch_bus_entry_label_conflicts`（畸形 entry 计数在调用方），VD pin 单元断言。
3. 单侧多异名口径明示：冲突看 entry 名集总量，wire 侧单侧两异名同计冲突不配对，docstring 明示、VD pin 锁定。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 44→45、check2 62、check3 101→102、check4 131、kicad 58→59，含 coverage audit；测试函数 608→611，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 3e34a0c` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VE 提案（实质面）

1. KiCad .kicad_sch sheet pin 双侧直连与同 bus 分量多 entry 成员仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass via 跨类拆对/同网多类绑定未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor circle + gr_rect fill none 描边组合舌形 gap 取样边界复核。
