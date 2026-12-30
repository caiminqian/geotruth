# Round ACI 报告（step 366）

提交：`8b4fc5f`（代码+测试+README）+ 本报告。基线 `30f07f3`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首傈僳文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+A4D0..U+A4F7）、声调字母 Lm（U+A4F8..U+A4FD）、标点 Po（U+A4FE/U+A4FF），无本族组合记号、数字与块内未分配码点。合成探针无静默洞：字母/声调字母/标点段首合法零计（四码点傈僳词、内部段、单字基名 U+A4D0、声调字母 U+A4F8 段首与词尾、逗号 U+A4FE 段首、句号 U+A4FF 词尾、末字母 U+A4F7 词尾、通用组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；通用组合记号段首入孤儿账、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照，四码点词计一），重复 model 逐个判。零循环带 Cn 分档守卫与最低运行计数（`_zskipped<=25`、`_zran>=20`），计数循环无未分配例、无分档跳过（`_skipped==0`、`_ran>=40`）。无判定改动（仅口径注释），README 枚举补段首傈僳文、计数同步。新增 `test_aci_footprint_model_path_segment_leading_lisu`。
2. **dimension 内 gr_text effects 重复 hide：sound pin（ACF 强化）。** 单挂引号 "yes" 零计，十四重复=13、空好交替十一对双序各 21、十三裸原子双序各 13、十一仅 bogus 强化为十二=23、多余 token 递增十二节点=77、数值+引号+八 bogus=18、十二重复与 justify 双畸形=14、缺 justify/font 各 12；leader/center/radial 同口径 14/22、25/15、15/15；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂六重复各计五、property 六重复入 footprint 账五。无判定改动。新增 `test_aci_board_edge_dimension_gr_text_effects_repeat_hide_arbitration`。
3. **anchor circle×gr_poly SE 偏移舌形 gap 旋转变体精确 pin（ACD 八分之一圈强化至十六分之一圈）。** SE 偏移方块四点描边 2 fill solid，外廓 15.5..27.5/-17.5..-5.5，四舌/锚顶/锚西舌精确 0.5，四角对角舌精确 sqrt(2)-0.5，块心/锚心 -2，fill none 九元素腔心舌 2.0，宽描边南舌外移/原舌 -0.5，零宽二元素南舌 1.5。旋转 11.25°/56.25°/101.25°/146.25°/191.25°/236.25°/281.25°/326.25° 全部旋转舌恒 0.5、角舌恒 sqrt(2)-0.5、中心/fill none/宽描边/零宽读数旋转不变、type 序十元素不变。文件解析 footprint 旋转 157.5° 同 mm 几何零 unknown、十元素、旋转南/东舌精确。新增 check3 测试 1 个。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 290 / check4 132 / kicad 464，函数合计 1218（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 8b4fc5f` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACJ 提案（step 367，实质面）

model 路径段首瓦伊文（Vai）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
