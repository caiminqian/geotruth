# Round ACC 报告（step 360）

提交：`96c22bf`（代码+测试+README）+ 本报告。基线 `845045f`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首马尔亨文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11C72..U+11C8F）、组合记号 Mc（U+11CA9/U+11CB1/U+11CB4）与 Mn（U+11C92..U+11CA7/U+11CAA..U+11CB0/U+11CB2..U+11CB3/U+11CB5..U+11CB6）、标点 Po（U+11C70..U+11C71），无本族数字，块内未分配 U+11C90..U+11C91/U+11CA8/U+11CB7..U+11CBF。合成探针无静默洞：字母/标点段首合法零计（四码点拜克苏基词、内部段、单字基名 U+11C72、字母 -A U+11C88 段首与词尾、头标 U+11C70 与 shad U+11C71 段首与词尾、字母 A U+11C8F、PA/WA/RA 段首与词尾、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mc U+11CA9/U+11CB1/U+11CB4 与 Mn U+11C92 及通用组合记号段首入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留 ACA 最低运行计数断言 `_skipped<=4`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首马尔亨文、计数同步。新增 `test_acc_footprint_model_path_segment_leading_marchen`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ABZ 强化）。** 单挂引号 "yes" 零计，十二节点重复=11、空好交替九对双序各 17、十一裸原子邻接双序各 11、十仅 bogus=19、多余 token 递增十节点=54（九重复加四十五多余）、数值+引号+六 bogus=14、十重复与 justify 双畸形交互=12、缺 justify/font 各 10；leader/center/radial 同口径 12/18、21/13、13/13；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂三重复各计二、property 三重复入 footprint 账二。无判定改动。新增 `test_acc_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_circle SE 偏移舌形 gap 旋转变体精确 pin（ABX 对角旋转强化至八分之一圈）。** SE 偏移圆盘 center (21.5,-11.5) r5 描边 2 fill solid，外缘 r6，包围盒 15.5..27.5/-17.5..-5.5，四舌/锚顶/锚西/对角舌精确 0.5，盘心/锚心 −2，fill none 环心舌 2.0，宽描边南舌外移/原舌 −0.5，零宽仍成盘南舌 1.5。旋转 22.5°/67.5°/112.5°/157.5°/202.5°/247.5°/292.5°/337.5° 圆心为 (21.5,-11.5) 精确旋转像、半径恒 6、全部旋转舌恒精确 0.5、盘心/fill none/宽描边/零宽读数旋转不变。文件解析 footprint 旋转 135° 同 mm 几何零 unknown、二元素、锚圆 center/radius 与旋转南/东舌精确断言、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 284 / check4 132 / kicad 449，函数合计 1197（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 96c22bf` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACD 提案（step 361，实质面）

model 路径段首马萨拉姆贡迪文（Masaram Gondi）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
