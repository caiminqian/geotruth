# Round ABZ 报告（step 357）

提交：`dc47d88`（代码+测试+README）+ `e7dcbe0`（ABU–ABY 网页席 DeepSeek/书生残差）+ 本报告。基线 `e2ff393`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首索永博文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11A50/U+11A5C..U+11A89/U+11A9D）、组合记号 Mn（U+11A51..U+11A56/U+11A59..U+11A5B/U+11A8A..U+11A96/U+11A98/U+11A99）与 Mc（U+11A57/U+11A58/U+11A97）、标点 Po（U+11A9A..U+11A9C/U+11A9E..U+11AA2），无本族数字，块内未分配 U+11AA3..U+11AAF。字母/标点段首合法零计（四码点词、内部段、单字基名、末字母 kssa、tsheg/shad 段首、head mark 段首、double shad 词尾、-A 与簇首 ra 段首及词尾、pluta 词尾、组合记号词内、保留名邻接、变量段后），段首组合记号入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，不按 Cn/非 Cn 二分假红），ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一，防双计口径同 ABU；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照），重复 model 逐个判。无判定改动（仅口径注释），README 枚举补段首索永博文、计数同步。新增 `test_abz_footprint_model_path_segment_leading_soyombo`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ABW 强化）。** 单挂引号 "yes" 零计，十一节点重复=10、空好交替十六节点双序各 15、十裸原子邻接双序各 10、九仅 bogus=17、多余 token 0..8 递增九节点=44、数值+引号+五 bogus=12、justify 双畸形与 hide 九重复交互=11、缺 justify/font 九重复各 9；leader/center/radial 同口径 11/16、19/12、12/12；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂重复各计一、property 重复入 footprint 账一。无判定改动。新增 `test_abz_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_rect SE 偏移舌形 gap 旋转变体精确 pin（ABU 轴向旋转强化至对角旋转）。** SE 偏移矩描边 2 fill solid、外廓 15.5..27.5/-17.5..-5.5，四舌/锚顶/对角舌精确 0.5、SE 角外探针精确 3√2−3、块心/锚心 −2、fill none 九元素腔心舌 2.0、宽描边南舌外移/原舌 −0.5、零宽南舌 1.5；旋转 45°/135°/225°/315° 全部旋转舌恒精确 0.5、角探针恒 3√2−3、盘心/fill none/宽描边/零宽读数旋转不变、元素 type 序与点数不变；文件解析 footprint 旋转 45° 同 mm 几何零 unknown、二元素、锚圆 center/radius 与旋转南/东舌精确断言、unknown 键不虚构。新增 check3 测试 1 个。

## ABU–ABY 网页席残差裁决（DeepSeek PASS + 书生 NEEDS_WORK）

1. **措辞一致（DeepSeek）**：cli.py 注释「首节点无字符串槽不虚构键」改首合法胜口径，`ROUND_ABU_REPORT.md` 同步改措辞（计数快照口径不改旧报告）。
2. **model 默认 None（DeepSeek）**：`FootprintPlacement.model` 默认 None 已核（零案例门已证），残差测试直断言，类注释补首合法胜口径。
3. **_children model 类型守卫（DeepSeek）**：裸原子/引号名/数值原子/(model)/(model (path)) 探针无崩无误绑、各计 footprint 账一且不阻断后续合法节点绑定，sound pin。
4. **image 子树真洞修（DeepSeek）**：白名单后整棵子树静默接受（bogus 子节点/畸形槽零信号）为真洞。现 `_image_unknown` 逐子节点核：合法形态 at/layer/scale/uuid/data/locked 零计不收紧（缺子节点不计，`(image (at 0 0))` 既有 pin 不变），未知子节点/裸原子逐个计一、重复计一且内部照核、畸形槽计一多余逐个计、裸 `(image)` 计一，入 root_unknown 账。
5. **书生断言（多为截断误读，核后落地）**：fp_future/fp_lien 正向路由（root 1、board_edge 0）、image root 0、数值首节点+合法次节点绑定（首合法胜绑 "42"、账计一）均在残差测试逐项断言；AST 函数清单机验已有（ABU 残差测试 collected==AST defined），报告注明不重复建。

新增 `test_abz_abu_aby_web_residuals_model_image_routing`。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 281 / check4 132 / kicad 442，函数合计 1187，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（残差批后复跑全套）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同，残差后复核不变）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive e7dcbe0` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACA 提案（step 358，实质面）

model 路径段首包钦豪文（Pau Cin Hau）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
