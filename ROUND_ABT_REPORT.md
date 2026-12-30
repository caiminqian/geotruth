# Round ABT 报告（step 351）

提交：`ab5b875`（代码+测试+README）+ 本报告。基线 `e20bf36`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首提尔胡塔文形态：sound pin，无判断变更。** unicodedata 15.0.0 核实：字母 Lo U+11480..U+114AF、U+114C4/U+114C5/U+114C7；组合记号 Mc/Mn U+114B0..U+114C3；标点 Po U+114C6；十进制数字 Nd U+114D0..U+114D9；块内未分配 U+114C8..U+114CF、U+114DA..U+114FF。提尔胡塔文词（U+1148F U+1149E U+114A2 U+1148F）段首合法标识符零计；段首组合记号入孤立账、段首标点/数字合法、块内未分配段首按 Unicode 版本分档口径（同 ABP，期望 `1 if category=="Cn" else 0`）计数，防双计口径同前；model 值保留逐项断言。新增 `test_abt_footprint_model_path_segment_leading_tirhuta`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ABQ 强化）。** 9 节点=8、空/好双序各 11、8 裸原子各 8、7 仅 bogus=13、多余 token 七节点（extra 0..6 递增）=27、数值+引号+三 bogus=8、justify 双畸形+hide 七重复=9、缺 justify/font 七重复各 7；leader/center/radial 单基线 1/2/2 上同口径；非 Edge.Cuts 重复零计且 scan 键不虚构，gr_text/fp_text 直挂与 property 路由终端 scan 键正负断言齐。新增 `test_abt_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_poly SE 偏移舌形 gap 精确 pin（ABO 旋转 90°/270° 强化面）。** 旋转 90° 块转至 NE center (11.5,21.5)、包围盒 -5..17.5/-5..27.5；旋转 270° 块转至 SW center (-11.5,-21.5)、包围盒 -17.5..5/-27.5..5；两旋转四舌与锚圆舌精确 0.5，四角对角舌精确 sqrt(2)-0.5，块心 -2，fill none 腔心舌 2.0，宽描边舌外移、零宽舌 1.5；旋转后每元素点列逐项旋转变换断言；文件分支正序点列同 mm 几何零 unknown、十元素 type 序/包围盒/舌精确、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 275 / check4 132 / kicad 429，函数合计 1168，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化（`json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))`）逐字一致（cmp 通过）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive ab5b875` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABU 提案（step 352，实质面）

model 路径段首阿洪文（Ahom）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
