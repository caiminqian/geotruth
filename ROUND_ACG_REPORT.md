# Round ACG 报告（step 364）

提交：`28128ec`（代码+测试+README）+ 本报告。基线 `2b52d24`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首卡维文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11F02、U+11F04..U+11F10、U+11F12..U+11F33）、组合记号 Mc（U+11F03、U+11F34/U+11F35、U+11F3E/U+11F3F、U+11F41）与 Mn（U+11F00/U+11F01、U+11F36..U+11F3A、U+11F40、U+11F42）、标点 Po（U+11F43..U+11F4F）、数字 Nd（U+11F50..U+11F59），块内未分配 U+11F11、U+11F3B..U+11F3D、U+11F5A..U+11F5F。合成探针无静默洞：字母/标点/数字段首合法零计（四码点卡维词、内部段、单字基名 U+11F04、repha U+11F02 段首与词尾、danda U+11F43 段首、double danda U+11F44 词尾、flower U+11F47 段首、closing spiral U+11F4F 词尾、数字零 U+11F50 段首、数字九 U+11F59 词尾、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mc U+11F34/U+11F03/U+11F41 与 Mn U+11F00/U+11F36/U+11F42 及通用组合记号段首入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留最低运行计数断言 `_skipped<=5`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首卡维文、计数同步。新增 `test_acg_footprint_model_path_segment_leading_kawi`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ACD 强化）。** 十三节点重复=12、空好交替十一对双序各 32、十二裸原子邻接双序各 12、十一仅 face=76、好节点加五轮数值/引号/bogus=135、十一重复与 justify/hide 双畸形交互=16、缺尾=12、缺 hide/justify 各 11；leader/center/radial 同口径 13/33、14/71、14/78；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂六重复各计五、property 六重复入 footprint 账五。无判定改动。新增 `test_acg_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_arc SE 偏移舌形 gap 旋转变体精确 pin（ABW 45°/315°、ACB 135°/225° 强化至八分之一圈）。** SE 偏移四分之一弧圆心 (30,-20) r10 描边 2 fill solid，二十元素，西/南端帽舌、对角外壁舌与锚舌精确 0.5、圆心/扇区舌 -2、包围盒 -5..31/-31..5；fill none 十九元素圆心舌精确式、宽描边西舌外移、零宽二元素南舌 1.5。旋转 22.5°/67.5°/112.5°/157.5°/202.5°/247.5°/292.5°/337.5° 端帽心为 (20,-20)/(30,-30) 旋转矩阵精确像、包围盒为旋转后基几何极值、端帽/对角舌恒精确 0.5、圆心/扇区恒 -2、fill none 精确式与宽描边/零宽读数旋转不变。文件解析 footprint 旋转 22.5° 同 mm 几何零 unknown、二十元素、端帽/舌精确断言、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 288 / check4 132 / kicad 459，函数合计 1211（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 28128ec` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACH 提案（step 365，实质面）

model 路径段首凯提文（Kaithi）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
