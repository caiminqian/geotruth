# Round ACF 报告（step 363）

提交：`904015a`（代码+测试+README）+ 本报告。基线 `42e5274`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首望加锡文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11EE0..U+11EF2）、组合记号 Mn（U+11EF3..U+11EF4）与 Mc（U+11EF5..U+11EF6）、标点 Po（U+11EF7..U+11EF8），无本族数字，块内未分配 U+11EF9..U+11EFF。合成探针无静默洞：字母/标点段首合法零计（四码点望加锡词、内部段、单字基名 U+11EE0、ANGKA U+11EF2 段首与词尾、字母 A U+11EF1 与 SA U+11EF0、RA/PA 段首与词尾、passimbang U+11EF7 与 end-of-section U+11EF8 段首与词尾、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mc U+11EF5/U+11EF6 与 Mn U+11EF3/U+11EF4 及通用组合记号段首入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留最低运行计数断言 `_skipped<=5`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首望加锡文、计数同步。新增 `test_acf_footprint_model_path_segment_leading_makasar`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ACC 强化）。** 单挂引号 "yes" 零计，十三节点重复=12、空好交替十对双序各 19、十二裸原子邻接双序各 12、十一仅 bogus=21、多余 token 递增十一节点=65（十重复加五十五 extras）、数值+引号+七 bogus=16、十一重复与 justify 双畸形交互=13、缺 justify/font 各 11；leader/center/radial 同口径 13/20、23/14、14/14；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂五重复各计四、property 五重复入 footprint 账四。无判定改动。新增 `test_acf_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_line SE 偏移舌形 gap 旋转变体精确 pin（ACA 对角旋转强化至八分之一圈）。** SE 对角线段 (12.5,-25)-(22.5,-15) 宽 2；旋转 22.5°/67.5°/112.5°/157.5°/202.5°/247.5°/292.5°/337.5° 两侧舌/两端帽舌/锚四舌恒精确 0.5、线心/锚心恒 -2、元素 type 序与端帽半径不变、逆序端点只换端帽序；宽描边 4 两侧舌外移、原端帽舌恒 -0.5；零宽只剩锚圆。文件解析 footprint 旋转 135° 同 mm 几何零 unknown、四元素、锚圆 center/radius 与旋转端帽心精确断言、unknown 键不虚构。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 287 / check4 132 / kicad 457，函数合计 1208（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 904015a` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACG 提案（step 364，实质面）

model 路径段首卡维文（Kawi）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
