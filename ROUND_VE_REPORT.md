# Round VE 报告（queue H step 180）

基线 `8733e3c`，代码+测试提交 `b5ed8f2`（check1/check2/kicad + 三测试文件 + README，7 文件），未 push。

## 1. KiCad sheet pin 双侧直连与同 bus 分量多 entry 成员仲裁

合成证明先行：sheet pin 双侧同名照常传播、双侧异名冲突计 1 不配对，pin 锁定。真洞：同 bus 三 entry 成员 `DATA[0]`/`DATA[1]`/`DATA[0]` 时，外侧两同名 entry 的虚拟段为直线几何段、恰穿过中间 entry 的 wire 点与桩端，把异成员 `DATA[1]` 并入同岛（check1 误报 `DIFFERENT_NETS_SAME_ISLAND`、check2 三桩网名全 None）。修复：虚拟段只按端点并岛（check1 `_Segment.virtual` 标记、check2 虚拟段分离计数；端点落真实段或两虚拟段共端点才 union，段身不作几何，引脚/标号附着只认端点，near-miss 不取虚拟端点）；中间冲突 entry 排除后外侧照常配对、中间桩网名不被吞。重复同一 entry 声明的直连冲突按 (wire 点, bus 点, 名集) 去重计 1（异点直连冲突逐 entry 计 2 不变），重复虚拟对去重。check1/check2 同账。pin：`test_ve_kicad_sch_sheet_pin_both_side_same_bus_entries`。

## 2. KiCad zone priority 与 netclass via 跨类拆对/同网多类绑定未知逐区披露

探针全口径正确 pin 锁定，无代码修复：via_dia/via_drill 异网拆对互不扰；dia/drill 各自跨类异值逐声明计冲突取最大、detail 精确归因；拆对不可能 + 第三类大 dia 救援只计 dia 冲突 1；拆对可行 + 第三类大 drill 恶化计冲突+不可能 2；类内不可能 + 救援计 2 不重复；同网多类分绑 via 与其它规则无冲突；单侧 via 规则只绑本网；同值拆对不计。pin：`test_ve_zone_priority_netclass_via_split_multi_class`。

## 3. check3 anchor circle 与 gr_rect fill none 描边舌形 gap

探针全口径正确 pin 锁定，无代码修复：anchor 圆半径取 size 短边半宽，fill solid 整矩形 gap −0.75（环带半厚封顶）、fill none 对描边内缘间隙 1、零宽 none 只剩锚点圆 gap 4、宽描边够到舌尖负、内/外缘相切 gap 0、角部对角间隙 1、偏心旋转一致、退化矩形/反序/薄矩形不幻影、大锚点盖过内腔 gap −11、描边吞腔负。pin：`test_ve_annulus_custom_anchor_circle_gr_rect_fill_none_gap`。

## 4. VD 交叉验证窄残留三项

1. 预扫抽共享辅助函数：bus/wire 几何 + entry 两端点预扫此前 check1/check2 各抄一份（UZ+VD），现抽 `_kicad_bus_prescan`（及 `_kicad_on_bus_not_wire`/`_kicad_at_entry_point` 判定）入 check1、check2 共用，同账防漂移，计数仍在各自主循环。
2. 两 entry 端点重合负例 pin：entry B 的 bus 点恰为 entry A 的 wire 点，共享点标号对 A 是 wire 侧直连、对 B 是 bus 侧直连；B 桩异名冲突计 1 不配对、不经重合端点桥接异成员，A 照常配对（VE pin 尾段）。
3. precise+摊派叠加口径 pin 明示：同类既有未知子节点（class_unknown 摊派全部 add_net）又有跨类异值冲突（precise 只归冲突网）时，冲突网 by_net 为两者叠加、无冲突网只得摊派，板级计数为两者之和不重复，detail 同叠加值；代码注释 + VE kicad pin 锁定。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 45→46、check2 62、check3 102→103、check4 131、kicad 59→60，含 coverage audit；测试函数 611→614，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 7526B `5462fb5fe220`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive b5ed8f2` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VF 提案（实质面）

1. KiCad .kicad_sch bus_entry 虚拟段端点并岛与直连引脚/标号端点附着组合仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass 规则同类重复声明首胜/额外 token 未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor rect + gr_rect fill none 描边组合舌形 gap 取样边界复核。
