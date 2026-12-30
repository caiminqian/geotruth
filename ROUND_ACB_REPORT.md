# Round ACB 报告（step 359）

提交：`6bf09ba`（代码+测试+README）+ 本报告。基线 `ab94873`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首拜克苏基文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11C00..U+11C08/U+11C0A..U+11C2E/U+11C40）、组合记号 Mc（U+11C2F/U+11C3E）与 Mn（U+11C30..U+11C36/U+11C38..U+11C3D/U+11C3F）、标点 Po（U+11C41..U+11C45）、数字 Nd（U+11C50..U+11C59）、数字符号 No（U+11C5A..U+11C6C），块内未分配 U+11C09/U+11C37/U+11C46..U+11C4F/U+11C6D..U+11C6F。合成探针无静默洞：字母/标点/数字/No 段首合法零计（四码点词、内部段、单字基名、avagraha U+11C40 段首与词尾、danda U+11C41 与词分隔 U+11C43 段首与词尾、数字零 U+11C50/九 U+11C59 段首与词尾、数字一 No U+11C5A 与百位记号 U+11C6C 段首、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mc U+11C2F/U+11C3E 与 Mn U+11C30/U+11C3F 及通用组合记号段首入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留 ACA 最低运行计数断言 `_skipped<=4`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首拜克苏基文、计数同步。新增 `test_acb_footprint_model_path_segment_leading_bhaiksuki`。
2. **dimension 内 gr_text effects 重复 justify：sound pin（ABY 强化）。** 单挂 right bottom mirror 零计，十节点重复=9、空好交替八对双序各 23、九裸原子邻接双序各 9、九仅 bogus=17、八双畸形组合=12、好节点加两轮数值/引号/bogus/bogus=14、八重复与 hide 双畸形交互=10、缺尾=9/8、缺 font=9；leader/center/radial 同口径 10/24、11/19、11/11；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂三重复各计二、property 三重复入 footprint 账二。无判定改动。新增 `test_acb_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_arc SE 偏移舌形 gap 旋转变体精确 pin（ABW 45°/315° 强化至 135°/225°）。** SE 四分之一弧 center (30,-20) r10 描边 2 fill solid，二十元素，西/南端帽舌、对角外壁舌、锚圆四舌与对角舌精确 0.5，圆心/扇区舌 −2，包围盒 -5..31/-31..5；fill none 十九元素圆心舌精确式 `10*cos(pi/64)-3`，宽描边西舌外移、零宽二元素南舌 1.5。旋转 135° 端帽心 (0,20√2)/(0,30√2)、包围盒 -5√2..5/-5..30√2+1；旋转 225° 端帽心 (-30√2,0)/(-20√2,0)、包围盒 -30√2-1..5/-5√2..5；两旋转端帽/对角外壁舌心按旋转矩阵逐项精确 0.5，圆心/扇区舌 −2，fill none 精确式、宽描边/零宽读数旋转不变。文件解析 footprint 旋转 135° 同 mm 几何零 unknown、二十元素、端帽/包围盒/旋转舌精确断言、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 283 / check4 132 / kicad 447，函数合计 1194（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 6bf09ba` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACC 提案（step 360，实质面）

model 路径段首马尔亨文（Marchen）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
