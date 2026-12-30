# Round ABX 报告（step 355）

提交：`dbdaddc`（代码+测试+README）+ 本报告。基线 `bf10e0d`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首南迪纳加里文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+119A0..U+119A7/U+119AA..U+119D0/U+119E1/U+119E3）、组合记号 Mc U+119D1..U+119D3/U+119DC..U+119DF/U+119E4 与 Mn U+119D4..U+119D7/U+119DA/U+119DB/U+119E0、标点 Po U+119E2，无本族数字，块内未分配 U+119A8/U+119A9/U+119D8/U+119D9/U+119E5..U+119FF。字母/标点段首合法零计（四码点词、内部段、单字基名、末字母、avagraha/headstroke 段首、标点段首与词尾、组合记号词内、保留名邻接、变量段后），段首组合记号入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，不按 Cn/非 Cn 二分假红），ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一，防双计口径同 ABU；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照），重复 model 逐个判。无判定改动（仅口径注释），README 枚举补段首南迪纳加里文、计数同步。新增 `test_abx_footprint_model_path_segment_leading_nandinagari`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ABU 强化）。** 十节点重复=9、空好交替十六节点双序各 23、九裸原子邻接双序各 9、八仅 face=55、好节点加两轮数值/引号/bogus=54、justify/hide 双畸形与 font 八重复交互=13、缺尾=9、缺 hide/justify=8；leader/center/radial 同口径 10/24、11/50、11/57；非 Edge.Cuts 三重复零计（板框层门控），gr_text/fp_text 直挂三重复各计二、property 三重复入 footprint 账二。无判定改动。新增 `test_abx_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_circle SE 偏移舌形 gap 旋转变体精确 pin（ABS 轴向旋转强化至对角旋转）。** SE 偏移圆盘 center (21.5,-11.5) r5 描边 2 fill solid、外缘 r6、包围盒 15.5..27.5/-17.5..-5.5，四舌/锚顶/锚西/对角舌精确 0.5、盘心/锚心 -2、fill none 环心舌 2.0、宽描边南舌外移/原舌 -0.5、零宽仍成盘南舌 1.5；旋转 45°/135°/225°/315° 圆心为 (21.5,-11.5) 精确旋转像、半径恒 6、全部旋转舌恒精确 0.5、盘心/fill none/宽描边/零宽读数旋转不变；文件解析 footprint 旋转 45° 同 mm 几何零 unknown、二元素、锚圆 center/radius 与旋转南/东舌精确断言。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 279 / check4 132 / kicad 437，函数合计 1180，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive dbdaddc` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABY 提案（step 356，实质面）

model 路径段首扎纳巴扎尔方体文（Zanabazar Square）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
