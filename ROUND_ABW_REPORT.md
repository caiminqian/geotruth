# Round ABW 报告（step 354）

提交：`aed067e`（代码+测试+README）+ 本报告。基线 `a59d54f`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首迪维希阿库鲁文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11900..U+11906/U+11909/U+1190C..U+11913/U+11915/U+11916/U+11918..U+1192F/U+1193F/U+11941）、组合记号 Mc U+11930..U+11935/U+11937/U+11938/U+1193D/U+11940/U+11942 与 Mn U+1193B/U+1193C/U+1193E/U+11943、标点 Po U+11944..U+11946、数字 Nd U+11950..U+11959，块内未分配 U+11907/U+11908/U+1190A/U+1190B/U+11914/U+11917/U+11936/U+11939/U+1193A/U+11947..U+1194F/U+1195A..U+1195F。字母/数字/标点段首合法零计，段首组合记号入孤儿账、未分配入未分配账（Unicode 版本分档：未来赋值则跳过该例，不按 Cn/非 Cn 二分假红），防双计口径同 ABU。新增 `test_abw_footprint_model_path_segment_leading_dives_akuru`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ABT 强化）。** 十节点重复=9、空好交替十四节点双序各 13、九裸原子邻接双序各 9、八仅 bogus=15、多余 token 八节点叠加=35、数值+引号+四 bogus=10、justify 双畸形与 hide 八重复交互=10、缺 justify/font 八重复=8；leader/center/radial 同口径 10/14、17/11、11/11；非 Edge.Cuts 零计，gr_text/fp_text 直挂与 property 路由断言齐。新增 `test_abw_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_arc SE 偏移舌形 gap 旋转变体精确 pin（ABR 旋转 45°/315° 强化）。** 旋转 45° 端帽心 (20√2,0)/(30√2,0)、包围盒 -5..30√2+1/-5..5√2；旋转 315° 端帽心 (0,-30√2)/(0,-20√2)、包围盒 -5..5√2/-30√2-1..5；两旋转端帽/对角外壁舌心按旋转矩阵精确 0.5、圆心/扇区舌 -2，fill none 十九元素圆心舌精确式、宽描边舌外移、零宽二元素南舌口径 1.5；文件分支逆序 start/end 同 mm 几何零 unknown、二十元素、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 278 / check4 132 / kicad 435，函数合计 1177，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive aed067e` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABX 提案（step 355，实质面）

model 路径段首南迪纳加里文（Nandinagari）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
