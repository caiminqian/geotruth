# Round UW 报告（queue H step 172，实质面）

基线 `878f1aa`，代码提交 `fd21eba`。合成证明先行，三面复核 + UV 交叉验证窄残留追加。

## 1. cli check2 原理图侧 KiCad .kicad_sch 路由

- 合成证明：`check2 probe.kicad_sch probe.kicad_pcb` 此前原理图整页落入 .esch2 记录解析、器件静默为零 matched=0（R1 两脚网络与焊盘全交换亦零 finding，只带 `malformed_record_lines=1`），PIN_PAD_NET_MISMATCH 整组不可见；check1 UV 与 check2 PCB 侧 UU 已路由，命令面只剩原理图侧。
- 修复：`_load_schematic` 按后缀走 `_load_kicad_sch_components` 直解进同一对账核心：lib_symbols 引脚模板（编号/名称、子符号 `_unit_style` 后缀按 unit/convert 选）、symbol 实例（Reference 位号、Value 型号、lib_id part_id）、wire 折线、label/global/hierarchical 标号与电源符号网名沿导线连通分量传播（具名唯一才赋网、异名冲突不猜、标号仅与引脚重合不赋网同 check1 口径）。引脚逐实例预变换绝对点存相对原点偏移。bus/sheet 不猜几何计数 `kicad_sch_bus_segments`/`kicad_sch_sheet_instances` 入 coverage；lib 对不上实例无引脚入账（位号仍配对）；根节点非 `kicad_sch` 抛 ValueError（cli rc=1）。README 命令面与 cli usage 补 check2 的 .kicad_sch 用法。
- 实测：合成 R1 两脚 GND/VCC 与焊盘全交换 matched=1、报两条 PIN_PAD_NET_MISMATCH、引脚编号/名称/网络逐项入 components，bus 1 段/sheet 1 计数入 coverage。

## 2. KiCad zone priority 降级与 keepout 限制/zone 未知层组合仲裁

- 真洞在披露：未知层/未知 keepout 限制只有板级计数，priority 降级与 KEEPOUT_VIOLATION detail 无从归因裁决对象声明了哪些不存在的层（该层裁决整段缺席）、keepout 拼写错误限制被丢弃后剩余限制集是否完整。现逐区入表（`unknown_layer_names`/`keepout_unknown_restrictions`），priority detail 逐侧披露 `zone_unknown_layers_*`/`zone_keepout_restrictions_*`/`zone_keepout_unknown_restrictions_*`，KEEPOUT detail 披露 `keepout_unknown_restrictions`/`keepout_unknown_layers`，空集不虚构键，只披露不改判，计数口径不变。
- 形态 pin：priority 降级侧未知层在场另一侧无键 WARN 不变、keepout 未知限制+未知层入 detail 且 priority 不同仍 HARD、干净声明双无键。

## 3. check3 环形圆与 custom gr_poly 舌形 gap 取样边界

- 真洞三处：`(fill none)` 此前整多边形实心入判定、内腔幻影铜假 HARD；2 点/1 点描边整图元静默消失铜皮缺失；畸形 xy 点静默删点改写多边形舌形（舌尖可消失假绿）。现 `CustomPrimitive.fill` 入表，fill none 只描边（边矩形+顶点圆盘），2 点按线段描边+两端帽、1 点圆盘，畸形点整图元丢弃不猜坐标（锚点铜仍在）。
- 实测：fill none 三角舌尖顶点圆盘 gap=3.0 精确且比 solid 少一条实心元素，2 点/1 点描边 gap 同为 3.0，畸形点图元不入表只剩锚点元素。

## 4. UV 交叉验证窄残留

- wire/bus 畸形 xy 计数并断开折线（优先）：此前静默删点、跨畸形点直连成幻影段伪造连接/网络传播；现逐畸形点计 `kicad_sch_malformed_wire_points` 并在该处断开，check1/check2 两加载器同口径，pts 缺失同计。
- convert yes/no 映射 style 2/1：此前 int() 失败静默按 style 1 选引脚、备选符号引脚整组错位；现 yes→2、no→1，数字形态照旧，两加载器同口径。
- 重复 property 与电源空 Value 计数披露：重复同名首胜不变、后续逐条计 `kicad_sch_duplicate_properties`；电源符号空 Value 计 `kicad_sch_power_without_net_name` 不再静默消失。
- no_connect 容差匹配：0.01mm 内抑制（旋转浮点尾差不再误报 PIN_UNCONNECTED），格栅级偏移不误伤。
- label inst_id 取 uuid：finding detail `component_id` 此前恒空串，现取标号 uuid。
- mirror 多 token 与 gr_arc 共线极值端点 pin：mirror 多 token 逐个应用翻转、未知/额外 token 计 `kicad_sch_malformed_mirror_inputs`；gr_arc 共线 mid 落段外时矩形/端帽取三点最远对，极值段铜不缺失。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 37→38、check2 61→62、check3 94→95、check4 131、kicad 51→52，含 coverage audit；测试函数 586→590，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive fd21eba` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. UX 提案（实质面）

1. cli scan 原理图侧 KiCad .kicad_sch 路由复核（合成证明先行，真洞修+pin，命令面收尾）。
2. KiCad zone priority 降级与 fill/connect_pads 未知形态组合仲裁复核。
3. check3 环形圆与 custom gr_circle/gr_rect fill none 舌形 gap 取样边界复核。
