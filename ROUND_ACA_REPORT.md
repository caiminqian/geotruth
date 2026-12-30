# Round ACA 报告（step 358）

提交：`4c71185`（代码+测试+README）+ `3abe33c`（ABU–ABY 网页席 Qwen 残差）+ 本报告。基线 `99c1604`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首包钦豪文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11AC0..U+11AF8）为全块唯一已赋值类别，无组合记号、无标点、无本族数字，块内未分配 U+11AF9..U+11AFF。字母段首合法零计（四码点词、内部段、单字基名、末喉塞音 U+11AF8、升调长 U+11AE5 段首与词尾、尾音 P U+11ADC 段首与词尾、喉塞音 U+11AF5、通用组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；通用组合记号段首入孤儿账（本族无组合记号）、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，并加最低运行计数断言 `_skipped<=4`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首包钦豪文、计数同步。新增 `test_aca_footprint_model_path_segment_leading_pau_cin_hau`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ABX 强化）。** 十一节点重复=10、空好交替九对双序各 26、十裸原子邻接双序各 10、九仅 face=62、好节点加三轮数值/引号/bogus=81、九重复与 justify/hide 双畸形交互=14、缺尾=10、缺 hide/justify 各 9；leader/center/radial 同口径 11/27、12/57、12/64；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂四重复各计三、property 四重复入 footprint 账三。无判定改动。新增 `test_aca_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_line SE 偏移舌形 gap 旋转变体精确 pin（ABV 轴向旋转 180° 强化至对角旋转）。** SE 对角线段 (12.5,-25)-(22.5,-15) 宽 2，旋转 45°/135°/225°/315° 全部两侧舌、两端帽舌、锚圆四舌恒精确 0.5，线心/锚心恒 −2，元素 type 序与端帽半径不变，逆序端帽序互换；宽描边 4 两侧舌外移、原端帽舌精确 −0.5，零宽只剩锚圆；文件解析 footprint 旋转 45° 同 mm 几何零 unknown、四元素、锚圆 center/radius 与旋转端帽心精确断言、unknown 键不虚构。新增 check3 测试 1 个。

## ABU–ABY 网页席 Qwen 残差裁决

1. **注释矛盾**：kicad.py ABX/ABY 英文口径注释原把组合记号与字母/标点并列零计、又称段首入孤儿账，改明示组合记号仅词内零计、段首入孤儿账非零计。
2. **image 畸形载荷**：ABZ 已修，残差测试逐项独立 pin 缺 data 零计、未知子节点计一、非数值 scale 计一（另空 data 计一）。
3. **ABU 尾四族契约**：model 绑定、fp_ 精确八名、_run_all 收集、root 白名单+model 首合法胜四族自 ABU 测试尾拆为独立命名测试 `test_aca_abu_tail_four_family_contracts`，断言逐字迁移（_run_all 证据与新增 pin 除外）。
4. **_run_all 证据行为式**：隔离命名空间以同名假测试真跑 _run_all，invoked 与 AST 定义集逐名相等，非 callable 的 test_ 名与非 test_ callable 不入调用；首个假测试替换次名函数后调用到替换者，证明 globals()[name] 调用时查找守卫。
5. **(model 42) 数值绑定 pin**：数值槽首合法胜绑 "42"、账计一、后续合法不覆盖；合法首节点后数值节点不覆盖、账照计一。
6. **Unicode 分档最低运行计数**：ACA 段首测试加 `_skipped<=4`、`_ran>=40` 断言，分档跳过不得吞掉整轮。
7. **README Ahom 符号 So**：枚举改「字母/数字/标点/符号 So」。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 282 / check4 132 / kicad 445，函数合计 1191，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（残差批后 kicad 复跑 445 全绿）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同，残差后复核不变）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 3abe33c` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACB 提案（step 359，实质面）

model 路径段首拜克苏基文（Bhaiksuki）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
