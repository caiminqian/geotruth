# Round UZ 报告（queue H step 175）

基线 `af56942`，代码+测试提交 `a17729f`（check1/check2/cli/kicad + 三测试文件 + README，8 文件，810+/92−），未 push。

## 1. KiCad .kicad_sch bus member label 与 bus_entry 网名传播

合成证明先行：两 wire 桩各带成员标号 `DATA[0]`、经 bus_entry 接同一 bus，check1 误报 `SAME_NET_DISCONNECTED_ISLANDS`；成员标号落 bus 段误报 `NET_FLAG_UNATTACHED`；overbar 成员 `~{DATA[0]}` 因含 `{` 误计总线标号、单网丢失；畸形 bus_entry 只计总数。

修复：check1/check2 同口径公共分类 `_kicad_label_kind`（bus/member/net）与虚拟连接 `_kicad_bus_virtual_segments`——同 bus 连通分量上两 bus_entry 的 wire 侧分量带同名标号时加虚拟段（异成员 `DATA[0]`/`DATA[1]` 同 bus 不连、一侧无标号不猜）；成员/单网标号落 bus 段不落 wire 计 `kicad_sch_bus_labels` 不误报未连；overbar 按内层分类、网名保留原样；成员括号空白归一；畸形 bus_entry（无 at/size、零尺寸、bus 点不落 bus 段）计 `kicad_sch_malformed_bus_entries` 入 cli 白名单。pin：`test_uz_kicad_sch_bus_member_entry_propagation`（同成员相连、异成员不连、无标号不猜、落 bus/overbar/畸形计数、check1/check2 同账）。

## 2. KiCad zone priority 降级与 netclass/keepout 未知形态逐区披露

合成证明先行：netclass clearance 首声明畸形阻断后续合法 0.3mm、未知子节点/add_net 重复与不在网表全静默（间隙规则消失假绿）；keepout 重复/空/同名重复只有板级计数，priority detail 无从归因。

修复：netclass 未知/畸形逐项计 `netclass_unknown_count` 入披露白名单（规则畸形/重复、未知子节点含未应用规则、add_net 畸形/重复/不在网表），规则取首个合法值；逐网归因 `netclass_unknown_by_net` 供 priority detail 逐侧披露 `zone_netclass_unknown_count_a/b`。Zone 新增逐区 `unknown_keepout_count`（解析期板级计数差分），detail 非零逐侧披露，逐区与板级同账，只披露不改判。pin：`test_uz_zone_priority_netclass_keepout_unknown`（首合法生效、未知六项、keepout 四项、干净形态不虚构键）。

## 3. check3 环形圆与 custom anchor rect + gr_arc fill 声明组合舌形 gap

合成证明先行：anchor rect + gr_arc 半圆 fill solid 与 fill none 元素全同，扇区内腔幻影空洞——环形圆舌尖伸入扇区（锚点矩形外、弧带内侧）判正间隙假绿；零宽 fill solid 整弧无铜。

修复：gr_arc fill solid 建扇区多边形（圆心+外半径采样，同描边外包络），fill none 只描边不变，未知 fill 保守扇区（解析期计数），零宽 fill solid 扇区铜仍在、零宽 fill none 无铜。既有 gr_arc 元素数 pin 随扇区 +1 更新注明（44->45、19->20、步数+3->+4）。pin：`test_uz_annulus_custom_anchor_rect_gr_arc_fill_sector_gap`（solid 负 gap、none 约 +1mil、零宽两形态）。

## 4. UY 交叉验证窄残留四项

1. 重复 options 逐项计数：重复 options 逐个计、其内 anchor 逐项计，首 options 口径明示（后续不应用）。
2. anchor 首合法补位：首 anchor 畸形不阻断后续合法（重复 anchor 逐个计、首合法胜），不再首胜含畸形。
3. 重复 fill 逐项计数：gr_poly 与通用图元同口径，重复 fill 逐个计、多余 token 逐个计，首声明胜。
4. 总线判定严格正则并抽公共函数：`_kicad_label_kind` 为 check1/check2 公共口径，成员/范围/组严格正则，含括号不合形态者按 bus 计披露不猜单网。

四项 pin 并入 check1/kicad UZ 测试。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 40→41、check2 62、check3 97→98、check4 131、kicad 54→55，含 coverage audit；测试函数 596→599，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive a17729f` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VA 提案（实质面）

1. KiCad .kicad_sch junction 与 bus_entry wire 侧直连引脚/全局成员标号网名传播复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass diff_pair 对端缺失/via 规则未知形态逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor circle + gr_arc fill 扇区组合舌形 gap 取样边界复核。
