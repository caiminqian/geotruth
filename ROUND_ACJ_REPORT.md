# Round ACJ 报告（step 367）

提交：`479dfc7`（代码+测试+README）+ 本报告。基线 `6febccc`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首瓦伊文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+A500..U+A60B/U+A610..U+A61F/U+A62A..U+A62B）、音节延长符 Lm（U+A60C）、标点 Po（U+A60D..U+A60F）、数字 Nd（U+A620..U+A629），无本族组合记号，块内未分配 U+A62C..U+A63F。合成探针无静默洞：字母/延长符/标点/数字段首合法零计（四码点瓦伊词、内部段、单字基名 U+A500、延长符 U+A60C 段首与词尾、逗号 U+A60D 段首、句号 U+A60E 与问号 U+A60F 词尾、数字零 U+A620 段首、数字九 U+A629 词尾、末字母 U+A62B 词尾、通用组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；通用组合记号段首入孤儿账、块内未分配入未分配账（Unicode 版本分档同 ABU，未来赋值跳过该例，`_skipped<=5`/`_ran>=40` 最低运行守卫）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照，四码点词计一），重复 model 逐个判。无判定改动（仅口径注释），README 枚举补段首瓦伊文、计数同步。新增 `test_acj_footprint_model_path_segment_leading_vai`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ACG 强化）。** 十四重复=13、空好交替十二对双序各 35、十三裸原子双序各 13、十二仅 face=83、六轮数值/引号/bogus=162、十二重复与 justify/hide 双畸形=17、缺尾=13、缺 hide/justify 各 12；leader/center/radial 同口径 14/36、15/78、15/85；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂七重复各计六、property 七重复入 footprint 账六。无判定改动。新增 `test_acj_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_rect SE 偏移舌形 gap 旋转变体精确 pin（ACE 八分之一圈强化至十六分之一圈）。** SE 偏移矩形 start (16.5,-16.5) end (26.5,-6.5) 描边 2 fill solid，外廓 15.5..27.5/-17.5..-5.5，四舌/锚顶/对角舌精确 0.5，SE 角探针精确 3sqrt2-3，块心/锚心 -2，fill none 九元素腔心舌 2.0，宽描边南舌外移/原舌 -0.5，零宽南舌 1.5。旋转 11.25°/56.25°/101.25°/146.25°/191.25°/236.25°/281.25°/326.25° 全部旋转舌恒 0.5、角探针恒 3sqrt2-3、中心/fill none/宽描边/零宽读数旋转不变、type 序与点数不变。文件解析 footprint 旋转 157.5° 同 mm 几何零 unknown、二元素、旋转南/东舌精确。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 291 / check4 132 / kicad 466，函数合计 1221（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 479dfc7` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACK 提案（step 368，实质面）

model 路径段首巴姆穆文（Bamum）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
