# Round UV 报告（queue H step 171，实质面）

基线 `8349258`，代码提交 `093dda6`。合成证明先行，三面复核 + UU 交叉验证窄残留追加。

## 1. cli check1 原理图侧 KiCad .kicad_sch 路由

- 合成证明：`check1 probe.kicad_sch` 此前整页落入 .esch2 记录解析、静默零 finding（只带 `malformed_record_lines=13`），标号仅与引脚重合无导线穿过的核心缺陷形态不可见，与 cli check3 US 前同类。
- 修复：`check_connectivity` 按后缀走 `_load_kicad_sch` 直解进同一判定核心（核心抽 `_check_model`，LCEDA 口径不变）：`lib_symbols` 引脚模板（子符号 `_unit_style` 后缀按实例 unit/convert 选）、`symbol` 实例（lib_id/at/mirror、Reference/Value）、`wire` 折线、`label`/`global_label`/`hierarchical_label`、电源符号（Reference `#PWR`/`#FLG` 或 lib_id `power:`，Value 为网名）、`no_connect` 抑制未连引脚。坐标 mm，near-miss 容差一格栅 1.27mm；引脚变换为镜像（符号空间）→ Y 翻转 → 逆时针视觉旋转 → 平移，逐实例预变换绝对点。`bus` 段与层次 `sheet` 实例不猜几何，计数 `kicad_sch_bus_segments`/`kicad_sch_sheet_instances` 动态披露；lib 对不上走既有 `check1_instances_without_pin_template` 计数；根节点非 `kicad_sch` 抛 ValueError（cli rc=1）。README 命令面与 cli usage 补 check1 的 .kicad_sch 用法。
- 实测：合成 R1 pin2 标号重合报 NET_FLAG_UNATTACHED+PIN_UNCONNECTED、GND 标号与电源符号同名异岛、R2 旋转 90 导线贯穿零 finding、R3 mirror x + no_connect 抑制、bus 2 段/sheet 1 计数入结果。

## 2. KiCad zone priority 降级与 filled 岛重叠/自交组合仲裁

- 真洞在披露：岛重叠/自交只有板级计数，priority 降级 detail 无从归因裁决对象本身 filled 铜形是否可靠（重叠双岛/bowtie 自交环时 WARN 对象不可见）。现 `to_check3_elements` 同步逐 zone 标记（`zone_fill_island_overlap_flags`/`zone_fill_self_intersecting_flags`，与 zones 同序），priority detail 逐侧披露 `zone_fill_island_overlap_a/b`、`zone_fill_self_intersecting_a/b` 真值，未标记不虚构键，只披露不改判，计数口径不变。
- 形态 pin：重叠双岛标记在场自交无键、bowtie 自交标记在场重叠无键、干净 filled 双无键。

## 3. check3 环形圆与 custom gr_arc 舌形 gap 取样边界

- 真洞：gr_arc 弧段矩形平头帽，舌尖沿切向指向环带时 gap 偏大至半宽量级（合成弧心 (43,57)mil 半径 57mil 宽 10mil，真 gap 8mil 判 12.99）；共线退化三点整弧无元素、铜皮静默消失；弦高只按中心线半径计步数，外边半径（+半宽）弦切内缩按比例放大超 0.02mil 上限。现两端补精确圆端帽（同 gr_line 口径）、共线按直段矩形+端帽、步数按外半径计。US 旧元素数 pin 随口径更新注明（44/19）。
- 实测：切向舌尖 gap 精确 8.0、共线退化 gap 8.0、小半径宽描边步数按外半径 30mil 计。

## 4. UU 交叉验证窄残留

- check2 KiCad 路径 board 畸形/冲突计数回填 stats：此前 board 计数（zone 未知/位号冲突等）不入 check2 coverage，畸形板对账零信号；现按 `summarize_board` 动态键非零回填，与 cli check3 同口径，pin 冲突计数入 coverage。
- local 坐标反旋转：此前 local 为未反旋转板面偏移，旋转封装 `local_center` 与 LCEDA 模板坐标口径分裂；现板面偏移反旋转 footprint 角、反镜像（B.Cu y 翻转）得局部坐标，center 仍板面中心，旋转 90 与镜像两形态 pin。
- 位号冲突计数口径注明：同形态重复异值与跨形态异值同计、每条后续异值声明计一、strip 后精确比较大小写敏感（U1 与 u1 计冲突）、同值重复不计、首声明胜；pin 三声明两异值计二。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 36→37、check2 61、check3 93→94、check4 131、kicad 50→51，含 coverage audit；测试函数 583→586，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 093dda6` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UW 提案（实质面）

1. cli check2 原理图侧 KiCad .kicad_sch 路由复核（合成证明先行，真洞修+pin，命令面收尾）。
2. KiCad zone priority 降级与 keepout 限制/zone 未知层组合仲裁复核。
3. check3 环形圆与 custom gr_poly 舌形 gap 取样边界复核。
