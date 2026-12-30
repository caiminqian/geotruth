# Round ABQ 报告（step 348）

提交：`b1457c6`（代码+测试+README）+ 本报告。基线 `96c7a4f`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首塔克里文形态：sound pin，无判断变更。** unicodedata 15.0.0 核实：字母 Lo U+11680..U+116AA、U+116B8；组合记号 Mc U+116AC/U+116AE..U+116AF/U+116B6 与 Mn U+116AB/U+116AD/U+116B0..U+116B5/U+116B7；标点 Po U+116B9；数字 Nd U+116C0..U+116C9；块内未分配 U+116BA..U+116BF、U+116CA..U+116CF。塔克里文词（U+1168A U+11699 U+116A2 U+1168A）段首合法标识符零计；段首组合记号入孤立账、段首数字/标点合法、块内未分配段首按 Unicode 版本分档口径（同 ABP，期望 `1 if category=="Cn" else 0`）计数，防双计口径同前；model 值保留逐项断言。新增 `test_abq_footprint_model_path_segment_leading_takri`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ABN 强化）。** 8 节点=7、空/好双序各 9、7 裸原子各 7、6 bogus=11、多余 token 六节点=21、数值+引号+双 bogus=6、justify 双畸形+hide 六重复=8、缺 justify/font 六重复各 6；leader/center/radial 单基线 1/2/2 上同口径；非 Edge.Cuts 重复零计且 scan 键不虚构，gr_text/fp_text 直挂与 property 路由终端 scan 键正负断言齐。新增 `test_abq_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_line SE 偏移舌形 gap 精确 pin（ABG 旋转 90°/270° 强化面）。** 旋转 90° 线转至 NE 端帽心 (25,12.5)/(15,22.5)、包围盒 15−√2/2..25+√2/2 / 12.5−√2/2..22.5+√2/2；旋转 270° 线转至 SW 端帽心 (−25,−12.5)/(−15,−22.5)；两侧/端帽对角舌与锚圆四舌精确 0.5，线心/锚心 −2，宽描边原端帽舌 −0.5，零宽只剩锚圆，逆序端帽序互换外廓不变；文件分支同 mm 几何零 unknown、四元素 type 序/端帽/两侧舌精确、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 272 / check4 132 / kicad 423，函数合计 1159，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0。
- 零案例改前/改后同法 CLI demo fixture 序列化（`json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":"))`）逐字一致（cmp 通过）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive b1457c6` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABR 提案（step 349，实质面）

model 路径段首莫迪文（Modi）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
