# Round VC 报告（queue H step 178）

基线 `bbb7c3c`，代码+测试提交 `22d8936`（check1/check2/cli/kicad + 三测试文件 + README，8 文件，444+/23−），未 push。

## 1. KiCad bus_entry 双侧直连标号冲突与 sheet pin bus 侧直连传播

合成证明先行：wire 桩 `DATA[0]` + bus 侧直连 `DATA[1]` + 对侧 `DATA[0]` 此前名集取并集配对、bus 侧异名静默吞零信号；双 bus 侧直连异名、sheet pin bus 侧异名同；三 entry 形态冲突 entry 可同时匹配两成员桥接异成员。sheet pin bus 侧同名直连此前已传播（VB 入直连集）pin 确认。

修复：同一 entry 的 wire 侧名集（桩标号 + wire 直连）与 bus 侧直连名合计异名 >1 时，逐 entry 计 `kicad_sch_bus_entry_label_conflicts`（cli 动态键、check1/check2 同账）且整 entry 不参与虚拟配对，成员身份不明不猜；双侧同名、sheet pin bus 侧同名照常传播。pin：`test_vc_kicad_sch_bus_entry_both_side_conflict_sheet_pin`（双侧同名/sheet 同名、冲突三形态、桥接形态）。

## 2. KiCad zone priority 与 netclass 规则跨类同网最大值/冲突未知逐区披露

合成证明先行：同网被两 net_class 绑定异值 clearance/track_width 此前逐网取最大静默合并、冲突零披露；via_dia/via_drill 分属两类合并后 dia<drill 类内检查看不见、静默接受。

修复：跨类同网异值逐声明计 `netclass_unknown_count` 并经本类归因入 priority detail 逐侧披露，判定仍取最大值不猜哪类为准，同值重复绑定不计；via 合并后逐网复核 dia<drill，未在类内计数者计 unknown 并逐网归因，类内已计不重复。pin：`test_vc_zone_priority_netclass_cross_class_conflict`（clearance/track 跨类异值与同值、三类两异值、via 跨类/类内/合并正常）。

## 3. check3 anchor rect 与 gr_circle fill none 描边舌形 gap

探针全口径正确 pin 锁定，无代码修复：fill solid 整盘负 gap、fill none 环带内缘间隙 1.0、零宽 none 只剩锚点矩形 gap 4、宽描边够到舌尖负 gap、内/外缘相切 gap 0、偏心旋转一致、描边吞心退回实心盘、大锚点盖过环带内腔负半环宽。pin：`test_vc_annulus_custom_anchor_rect_gr_circle_fill_none_gap`。

## 4. VB 交叉验证窄残留两项

1. clearance/diff_pair_gap 零语义核规范：两者是最小间距约束而非尺寸，0 是合法最小值（KiCad custom rule clearance min 甚至可为负以允许重叠，docs.kicad.org 约束帮助；board min_clearance 默认亦为 0），VB 一并按畸形误伤。现恢复绑定：零入表 0.0 不计 unknown、重复声明首胜、判定阈值取 max 不降低全局门槛、跨类零 vs 正值属异值冲突计数取最大；尺寸类（track/diff width、via dia/drill）零仍畸形。VB 旧 pin 期望同步更正并注明，VC pin 补零绑定断言。
2. `attached_points` 类型注解补 scope 语义：`frozenset[tuple[int, Point]]`，注释明示元素为 (scope, 点)、附着只认同 scope（KiCad 单页恒 0、LCEDA 按 DOCHEAD 分页），VC pin 断言注解、VB 单元 pin 锁定行为。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 43→44、check2 62、check3 100→101、check4 131、kicad 57→58，含 coverage audit；测试函数 605→608，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 22d8936` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VD 提案（实质面）

1. KiCad .kicad_sch sheet pin wire 侧直连冲突与同 wire 分量多 bus_entry 成员仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass diff_pair 跨类拆对/同网多类绑定未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor circle + gr_circle fill none 描边组合舌形 gap 取样边界复核。
