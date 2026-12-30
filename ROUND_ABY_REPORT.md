# Round ABY 报告（step 356）

提交：`024ac77`（代码+测试+README）+ 本报告。基线 `ef56174`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首扎纳巴扎尔方体文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11A00/U+11A0B..U+11A32/U+11A3A）、组合记号 Mn（U+11A01..U+11A0A/U+11A33..U+11A38/U+11A3B..U+11A3E/U+11A47）与 Mc U+11A39、标点 Po U+11A3F..U+11A46，无本族数字，块内未分配 U+11A48..U+11A4F。字母/标点段首合法零计（四码点词、内部段、单字基名、末字母、首尾头标与长 tsheg 段首、标点词尾、-A 与簇首 ra 段首、组合记号词内、保留名邻接、变量段后），段首组合记号入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，不按 Cn/非 Cn 二分假红），ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一，防双计口径同 ABU；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照），重复 model 逐个判。无判定改动（仅口径注释），README 枚举补段首扎纳巴扎尔方体文、计数同步。新增 `test_aby_footprint_model_path_segment_leading_zanabazar_square`。
2. **dimension 内 gr_text effects 重复 justify：sound pin（ABV 强化）。** 单挂 right bottom mirror 零计，九节点重复=8、空好交替十四节点双序各 20、八裸原子邻接双序各 8、八仅 bogus=15、七双畸形组合=11、数值+引号+四 bogus=10、justify 七重复与 hide 双畸形交互=9、缺尾=8/7、缺 font=8；leader/center/radial 同口径 9/21、10/17、10/10；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂重复各计一、property 重复入 footprint 账一。无判定改动。新增 `test_aby_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_poly SE 偏移舌形 gap 旋转变体精确 pin（ABT 轴向旋转强化至对角旋转）。** SE 偏移方块四点描边 2 fill solid、外廓 15.5..27.5/-17.5..-5.5，四舌/锚顶/锚西舌精确 0.5、四角对角舌精确 sqrt(2)-0.5、块心/锚心 -2、fill none 九元素腔心舌 2.0、宽描边南舌外移/原舌 -0.5、零宽二元素南舌 1.5；旋转 45°/135°/225°/315° 全部旋转舌恒精确 0.5、角舌恒 sqrt(2)-0.5、盘心/fill none/宽描边/零宽读数旋转不变、元素 type 序十元素不变；文件解析 footprint 旋转 45° 同 mm 几何零 unknown、十元素、锚圆 center/radius 与旋转南/东舌精确断言。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 280 / check4 132 / kicad 439，函数合计 1183，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 024ac77` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABZ 提案（step 357，实质面）

model 路径段首索永博文（Soyombo）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
