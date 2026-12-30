# Round ABR 报告（step 349）

提交：`e45b71c`（代码+测试+README）+ 本报告。基线 `733cae5`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首莫迪文形态：sound pin，无判断变更。** unicodedata 15.0.0 核实：字母 Lo U+11600..U+1162F、U+11644；组合记号 Mc U+11630..U+11632/U+1163B..U+1163C/U+1163E 与 Mn U+11633..U+1163A/U+1163D/U+1163F..U+11640；标点 Po U+11641..U+11643；数字 Nd U+11650..U+11659；块内未分配 U+11645..U+1164F、U+1165A..U+1165F。莫迪文词（U+1160A U+11619 U+11622 U+1160A）段首合法标识符零计；段首组合记号入孤立账、段首数字/标点合法、块内未分配段首按 Unicode 版本分档口径（同 ABP，期望 `1 if category=="Cn" else 0`）计数，防双计口径同前；model 值保留逐项断言。新增 `test_abr_footprint_model_path_segment_leading_modi`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ABO 强化）。** 8 节点=7、空/好双序各 17、7 裸原子各 7、6 仅 face=41、数值+引号+三 bogus=45、justify/hide 双畸形+font 六重复=11、六重复缺尾=7、缺 justify/hide 六重复各 6；leader/center/radial 单基线 1/2/2 上同口径；非 Edge.Cuts 重复零计且 scan 键不虚构，gr_text/fp_text 直挂与 property 路由终端 scan 键正负断言齐。新增 `test_abr_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_arc SE 偏移舌形 gap 精确 pin（ABM 旋转 180°/270° 强化面）。** 旋转 180° 弧转至 NW 端帽心 (-30,30)/(-20,20)、包围盒 -31..5/-5..31；旋转 270° 弧转至 SW 端帽心 (-30,-30)/(-20,-20)、包围盒 -31..5/-31..5；两端帽舌/对角外壁舌与锚圆舌精确 0.5，圆心/扇区内 -2，fill none 十九元素圆心舌精确式、宽描边舌外移、零宽二元素舌 1.5；文件分支同 mm 几何零 unknown、二十元素 type 序/端帽/舌精确、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 273 / check4 132 / kicad 425，函数合计 1162，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化（`json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))`）逐字一致（cmp 通过）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive e45b71c` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABS 提案（step 350，实质面）

model 路径段首马哈贾尼文（Mahajani）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
