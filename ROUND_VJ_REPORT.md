# Round VJ 报告（step 185）

基线 `f6eecde`。代码+测试+README 提交 `219f42e`（8 文件，646+/67−），本报告独立提交。未 push，stage 按文件名，未碰无关脏报告 EQ/ES/EX/FL/HS/IA/JE。

## 1. KiCad 电源 property Reference/Value 重复畸形仲裁

合成证明（改前）：property 缺值/值非标量/名非标量/名带空白/名大小写异写/额外标量 token 全静默跳过，位号或电源网名整段消失、符号无声丢弃零信号；首声明空值阻断后续合法同名（电源 Value "" 后 "GND" 网名丢、Reference "" 后 "R1" 位号丢）；旧式 `(fields (field ...))` 整段静默。

修复：共享 `_kicad_symbol_properties`（check1/check2/scan 同账，scan 经 `_load_kicad_sch` 计数、放置表同 helper 取值不重复计）。畸形声明逐项计 `kicad_sch_malformed_properties`（新键入 cli 白名单；缺名/缺值/名值非标量/额外标量 token 逐个/名空白或大小写异写/fields 每 field 一项/最终 Reference 在场为空一项），名去首尾空白、已知五名（Reference/Value/Footprint/Datasheet/Description）大小写异写归一绑定、自定义名原样保留，重复同名计 `kicad_sch_duplicate_properties` 且首非空胜、首空后续非空补位，畸形重复两键可同计（非互斥，同 junction 口径）。Value 空为常见未填不计，电源空 Value 已有 `kicad_sch_power_without_net_name` 分账。合法 at/effects 附属节点零计数 pin。

## 2. KiCad zone priority 与 netclass diff_pair_width/track_width 声明侧空白网名逐区披露

合成证明（改前）：声明侧网表名（VI）与 add_net 名（VH）已去空白绑定，唯 `(net id " GND ")` 内联名与 zone `(net_name " GND ")` 原样入网名——diff_pair_width/track_width 规则表按去空白名键控全落空静默失效（窄线零 finding、unknown 零信号），zone priority detail 逐区 netclass unknown 归因查无，zone 内联名冲突比较误计 `zone_unknown_net_layer_count` 两项。

修复：`_net_name` 内联名同口径去首尾绑定（segment/arc/via/pad/zone 五处同账），zone net_name 去首尾绑定，空白形态逐处计入板级 netclass unknown 并归因声明网（priority detail 逐侧披露同账，实测 `zone_netclass_unknown_count_a=3`），zone 冲突比较 strip 感知不再误计，区网名空串归一 None（net 0 keepout 既有口径不变）。

## 3. check3 anchor circle 与 gr_line 宽描边舌形 gap

几何探针全口径正确 pin 锁定：描边矩形侧边/圆端帽舌尖正间隙 0.5 精确、锚点与描边之间环带重叠负 gap、零宽只剩锚点、退化同点宽描边成圆盘端帽 gap 精确。真洞在解析层：非 gr_poly 图元（gr_line/gr_rect/gr_arc/gr_circle）命名点缺失/畸形整图元静默丢弃、重复命名点静默首胜、点节点额外 token 静默、未知子节点静默、零宽无铜静默。现泛化 VI gr_poly 口径：缺失/畸形逐点计 `custom_primitive_malformed_point_count` 并整图元丢弃不猜，重复命名点/未知子节点逐个计 `custom_primitive_unknown_count`（首胜），额外 token 逐个计 malformed point（几何照常），零宽无铜（gr_line 零宽、fill none 零宽描边、零半径零宽圆）计 unknown 披露、图元照常入表元素口径不变，scan 同账。

## 4. VI 交叉验证窄残留五项

1. `(width)` 缺值计 unknown：此前缺值回退零宽静默，gr_poly fill solid 铜照常、描边宽消失零信号。现 width/stroke width 缺值计 unknown 披露、零宽口径不变，无铜退化计数不重复叠加。
2. 重复 `(net 0 "")` 豁免重复计数：net 0 空名是未连接网规范声明，重复空声明无歧义不计；net 0 带名冲突照常计数 pin。
3. net 预扫与主表首胜口径统一（幽灵绑定）：首声明名为空/非标量时主表 `nets[id]=""` 首胜，后声明同 id 合法名此前仍入预扫声明集，add_net 绑后声明名通过在表检查、规则绑幽灵网静默失效；声明集全空时在表检查还整段短路。现 id 首现即占位、名仅首声明合法非空时入集，声明集为空不短路，幽灵 add_net 计数并归因（实测 unknown 2→3、by_net GND 1）；合法声明在场时照常绑定不误计 pin。
4. gr_poly 未知子节点白名单核合法附属节点：pad primitives 内 gr_poly 合法附属仅 pts/width/stroke/fill，layer/uuid 属 fp_* 图形项节点，在 pad 图元内计 unknown 披露、图元照常入判定不丢铜；其余 gr_* 同口径，注释与 pin 明示。
5. pts 裸 token 丢弃口径明示：pts 内裸标量与非 xy 子节点同计 malformed point 并整图元丢弃不猜形状（不静默删 token 改写舌形，同 UW 畸形点口径），注释与 pin 明示。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 50→51、check2 62、check3 107→108、check4 131、kicad 64→65，含 coverage audit；测试函数 626→629，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 2159B `ec26bbc66d5d`、check3 369B `18d10b724994`、check4 5233B `2e6a60f3364a`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 219f42e` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VK 提案（实质面）

1. KiCad 电源符号 Footprint/Datasheet property 重复畸形与 check2 型号仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 与 netclass clearance/via 声明侧内联空白网名逐区披露复核。
3. check3 anchor rect 与 gr_line 宽描边舌形 gap 复核，各补 pin。
