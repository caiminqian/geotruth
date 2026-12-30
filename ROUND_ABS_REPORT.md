# Round ABS 报告（step 350）

提交：`55a5a04`（代码+测试+README）+ 本报告。基线 `d432e65`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首马哈贾尼文形态：sound pin，无判断变更。** unicodedata 15.0.0 核实：字母 Lo U+11150..U+11172、U+11176；组合记号 Mn U+11173；标点 Po U+11174..U+11175；无本族数字；块内未分配 U+11177..U+1117F。马哈贾尼文词（U+11155 U+11163 U+1116C U+11155）段首合法标识符零计；段首组合记号入孤立账、段首标点合法、块内未分配段首按 Unicode 版本分档口径（同 ABP，期望 `1 if category=="Cn" else 0`）计数，防双计口径同前；model 值保留逐项断言。新增 `test_abs_footprint_model_path_segment_leading_mahajani`。
2. **dimension 内 gr_text effects 重复 justify：sound pin（ABM 强化）。** 7 节点=6、空/好双序各 14、6 裸原子各 6、6 仅 bogus=11、五双畸形组合=9、数值+引号+双 bogus=6、justify 五重复+hide 双畸形=7、缺 hide 五/六重复=5/6、缺 font 六重复=6；leader/center/radial 单基线 1/2/2 上同口径；非 Edge.Cuts 重复零计且 scan 键不虚构，gr_text/fp_text 直挂与 property 路由终端 scan 键正负断言齐。新增 `test_abs_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_circle SE 偏移舌形 gap 精确 pin（ABN 旋转 90°/270° 强化面）。** 旋转 90° 盘转至 NE center (11.5,21.5)、包围盒 5.5..17.5/15.5..27.5；旋转 270° 盘转至 SW center (-11.5,-21.5)、包围盒 -17.5..-5.5/-27.5..-15.5；两旋转四舌与锚圆舌精确 0.5，盘心/锚心 -2，fill none 环心舌 2.0，宽描边舌外移、零宽舌 1.5；文件分支东北对角终点同 mm 几何零 unknown、二元素 type 序/包围盒/舌精确、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 274 / check4 132 / kicad 427，函数合计 1165，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化（`json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))`）逐字一致（cmp 通过）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 55a5a04` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABT 提案（step 351，实质面）

model 路径段首提尔胡塔文（Tirhuta）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
