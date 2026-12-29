# Round VG 报告（queue H step 182）

基线 `23504a5`，代码+测试提交 `8de2b25`（check1/check2/kicad + 三测试文件 + README，7 文件），未 push。

## 1. KiCad 电源符号多引脚点与 bus_entry 双侧直连组合仲裁

合成证明先行：双脚同落桩、单脚附着+悬空脚、旋转/镜像、全悬空仍报未附着，pin 锁定。真洞两处：一脚落 entry bus 点配对成功、另一脚悬空时实例只含悬空 wire 点，误报 NET_FLAG_UNATTACHED（wire 脚附着+悬空脚按成组附着不报，两路不对称；落 bus 段中段同误报）；同坐标叠脚逐脚路由，bus_labels 双计。修复：电源点按坐标去重保序（check1/check2 同账）；bus 侧附着在场时 check1 实例只保留真附着 wire 点（落 wire 段/entry wire 点），全悬空同单脚 bus 口径不建实例（bus_labels 已披露）。pin：`test_vg_kicad_sch_power_multi_pin_bus_entry`。

## 2. KiCad zone priority 与 netclass 类名/描述畸形形态未知逐区披露

合成证明先行：合法名/描述（含空描述、数字串类名）、大小写异名不算重复，pin 锁定。真洞：`(net_class)` 无名整段静默跳过零信号；类名槽为规则子节点、空/全空格类名、描述槽缺失或为规则子节点时规则照常绑定且 unknown 零信号，priority detail 无从归因。修复：逐项计 unknown 入本类归因（类名/描述槽未知子节点已由未知子项计数、不重复计；重复空类名逐项计），绑定口径不变，detail/scan 同账；无 add_net 只板级计数不虚构逐区归因。pin：`test_vg_zone_priority_netclass_name_description_malformed`。

## 3. check3 anchor rect 与 gr_arc fill 扇区舌形 gap

合成证明先行：270 大弧缺口、90 小弧、非方锚点、旋转组合 pin 锁定。真洞：mid 超出 sweep 同号（start 0/mid 180/end 90，真弧为反向 270 大弧）此前 sweep 判定只处理异号、按 90 小弧采样，扇区/描边整象限错位——舌尖落真扇区判正间隙假绿、小弧区幻影铜。修复：异号或 |mid|>|sweep| 均绕反向大弧，custom gr_arc 与顶层 arc 采样（`_arc_sample_points`）同口径。pin：`test_vg_annulus_custom_anchor_rect_gr_arc_major_sector_gap`。

## 4. VF 交叉验证窄残留四项

1. 描述位裸标量计数：描述槽标量与已知规则名同名（如 `(net_class "C" clearance ...)` 裸规则名被当描述吞掉、规则整条消失）计 unknown 且不绑定 pin；其余标量串与合法描述不可区分（tokenizer 不保留引号），按描述在场不计数 pin 明示。
2. 冲突去重改欧氏距离：无 wire 分量直连冲突去重此前逐轴切比雪夫盒判定，对角偏移 (0.008,0.008) 欧氏 0.0113 误判同一冲突漏计；现 hypot 与附着/并岛 0.01mm 口径统一，(0.005,0.005) 仍只计 1 pin。
3. 虚拟对容差去重 + 自环跳过：重复 entry 端点偏 0.005mm 此前精确键不重合、同一虚拟连接留两条；两 entry 同 wire 点自环虚拟段此前保留。现端点欧氏 0.01mm 内任一序即同一对、自环跳过，单元 pin。
4. bus 侧电源无配对负例 pin：电源落 entry bus 点、对侧桩无同名标号时不猜配对（两桩网名 None）、bus_labels 披露、不报未附着，check1/check2 同账。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 47→48、check2 62、check3 104→105、check4 131、kicad 61→62，含 coverage audit；测试函数 617→620，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 2159B `ec26bbc66d5d`、check3 369B `18d10b724994`、check4 5233B `2e6a60f3364a`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 8de2b25` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VH 提案（实质面）

1. KiCad .kicad_sch 电源符号多 unit/style 引脚选择与 bus_entry 双侧直连组合仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass add_net 网名大小写/空白归一未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor rect + gr_poly fill solid 凹多边形舌形 gap 取样边界复核。
