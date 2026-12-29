# Round VA 报告（queue H step 176）

基线 `234675c`，代码+测试提交 `6836cdb`（check1/check2/cli/kicad + 三测试文件 + README，8 文件，541+/29−），未 push。

## 1. KiCad .kicad_sch junction 与 bus_entry wire 侧直连传播

合成证明先行：异名 wire 交叉无 junction 误报 `DIFFERENT_NETS_SAME_ISLAND`、同名交叉假连通掩盖异岛（junction 记录整段忽略）；全局成员标号恰落 bus_entry wire 点、无 wire 桩时误报 `NET_FLAG_UNATTACHED` 且虚拟连接不建；引脚直连 entry 点误报 `PIN_UNCONNECTED`；畸形 junction 全静默。

修复：公共连通谓词 `_segments_connect`——KiCad 路内部交叉须交叉点落 junction 才连通，端点落对方段（T 形/共线）恒连通，LCEDA 路无 junction 记录维持接触口径；check1/check2/bus 虚拟分量同口径。`junction` 计 `kicad_sch_junctions`，畸形（无 at/坐标畸形/不落 wire·bus 段）计 `kicad_sch_malformed_junctions` 入 cli 白名单。直连标号名直接归 entry 参与同名虚拟配对；直连引脚/标号按附着判（负合成岛根，同名异 bus 仍判异岛），无标号直连引脚不猜网名。pin：`test_va_kicad_sch_junction_bus_entry_direct`（异名/同名交叉两形态、畸形三项、直连全局成员、直连引脚两形态、check1/check2 同账）。

## 2. KiCad zone priority 降级与 netclass diff_pair 对端缺失/via 未知披露

合成证明先行：`diff_pair_gap`/`diff_pair_width` 声明在场但对端不在同类 add_net（或网名非差分形态）时静默不绑定、规则消失零披露；`via_dia 0` 零声明入表恒不触发且阻断后续合法声明；`via_dia < via_drill` 不可能组合静默接受。

修复：diff 规则逐未绑定网计 `netclass_unknown_count` 入逐网归因与 priority detail 逐侧披露，不猜对端绑定；via 零声明按畸形计数、后续合法补位；dia<drill 计 unknown 披露、两规则照常绑定不猜修正。pin：`test_va_zone_priority_diff_pair_via_unknown`（对端缺失两规则、齐全绑定、非差分名、via 零补位、dia<drill）。

## 3. check3 环形圆与 custom anchor circle + gr_arc fill 扇区组合

探针全口径正确 pin 锁定，无代码修复：锚点圆（短边半径）+扇区 solid 负 gap、none 约 +1mil、零宽两形态、非方锚点 20x10、旋转 45/90/180 舌尖随扇区、270° 扇区缺口象限舌尖只对锚点圆 gap 4mil。pin：`test_va_annulus_custom_anchor_circle_gr_arc_fill_sector_gap`。

## 4. UZ 交叉验证窄残留四项

1. gr_line 未知/重复 fill 计数：此前短路不调用计数函数、畸形 fill 全静默；现全图元同计数，none 只对有填充语义图元生效，gr_line 描边照常。
2. netclass 逐网摊派口径明示：本类未知数全额归因每个 add_net（不分摊），by_net 各网之和可大于板级计数；注释+pin（两网各得全额 2、板级 2）。
3. overbar net 分支空白归一：`~{ RESET }` 网名归一 `~{RESET}`，与成员分支同口径。
4. gr_arc 缺省 fill 形态 pin：无 fill 声明按 solid 扇区入表。

四项 pin 并入 check1/kicad VA 测试。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 41→42、check2 62、check3 98→99、check4 131、kicad 55→56，含 coverage audit；测试函数 599→602，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 6836cdb` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VB 提案（实质面）

1. KiCad .kicad_sch junction 落 bus 段与 bus_entry bus 侧直连标号网名传播复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass track_width/diff_pair_width 未知形态逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor rect + gr_poly fill none 描边组合舌形 gap 取样边界复核。
