# Round ACH 报告（step 365）

提交：`684dd34`（代码+测试+README）+ `3218d96`（ACD–ACG 网页席 DeepSeek/玻尔残差）+ `f861a18`（ACD–ACG 网页席 Qwen 残差）+ 本报告。基线 `bf7e74b`。no push，stage 按文件名。无既有断言删除（ACE 两条 data 数值 pin 期望随口径修正更新、ACG font 断言双侧化，均非删除）。

## 三面裁决

1. **model 路径段首凯提文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11083..U+110AF）、组合记号 Mc（U+11082、U+110B0..U+110B2、U+110B7/U+110B8）与 Mn（U+11080/U+11081、U+110B3..U+110B6、U+110B9/U+110BA、U+110C2）、标点 Po（U+110BB/U+110BC、U+110BE..U+110C1）、格式 Cf 数字符号（U+110BD/U+110CD），块内未分配 U+110C3..U+110CC、U+110CE/U+110CF。合成探针无静默洞：字母/标点段首合法零计（四码点凯提词、内部段、单字基名 U+11083、abbreviation sign U+110BB 段首、double danda U+110C1 词尾、section mark U+110BE 段首、enumeration sign U+110BC 词尾、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mc U+11082/U+110B0/U+110B7 与 Mn U+11080/U+110B3/U+110C2 及通用组合记号段首入孤儿账、本族 Cf 数字符号段首与词内入 Cf 账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留最低运行计数断言 `_skipped<=5`、`_ran>=40`；零循环另加 Cn 分档守卫 `_zskipped<=25`、`_zran>=20`，Qwen 残差同补 Kawi 零循环）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首凯提文、计数同步。新增 `test_ach_footprint_model_path_segment_leading_kaithi`。
2. **dimension 内 gr_text effects 重复 justify：sound pin（ACE 强化）。** 单挂 right bottom mirror 零计，十二重复=11、空好交替十对双序各 29、十一裸原子双序各 11、十一仅 bogus=21、十双畸形组合=15、好节点加四轮数值/引号/bogus/bogus=28、十重复与 hide 双畸形=12、缺尾=11/10、缺 font=11；leader/center/radial 同口径 12/30、13/23、13/13；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂六重复各计五、property 六重复入 footprint 账五。无判定改动。新增 `test_ach_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_circle SE 偏移舌形 gap 旋转变体精确 pin（ACC 八分之一圈强化至十六分之一圈）。** SE 偏移圆盘 center (21.5,-11.5) r5 描边 2 fill solid，外缘 r6，包围盒 15.5..27.5/-17.5..-5.5，四舌/锚顶/锚西/对角舌精确 0.5，盘心/锚心 -2，fill none 环心舌 2.0，宽描边南舌外移/原舌 -0.5，零宽南舌 1.5。旋转 11.25°/56.25°/101.25°/146.25°/191.25°/236.25°/281.25°/326.25° 圆心为精确旋转像、半径恒 6、全部旋转舌恒精确 0.5、读数旋转不变。文件解析 footprint 旋转 157.5° 同 mm 几何零 unknown、二元素、旋转南/东舌精确。新增 check3 测试 1 个。

## 网页席残差（ACD–ACG）

- **DeepSeek+玻尔（data 数字形 base64）真洞修：** tokenizer 此前剥引号，引号数字形 base64 `(data "1234")` 与裸数值 `(data 1234)` 不可分，ACE 数值形逐个计误计合法全数字 base64 块。现 tokenizer 以 `_QuotedStr`（str 子类，等值/哈希/JSON 语义不变）保留引号标记：引号数字形零计、裸数值逐个计（`(data 42 43)`=2）、嵌套列表逐个计。新增 `test_ach_acd_acg_web_residual_image_data_numeric` 引号/裸两形态 pin。
- **Qwen 三项：** ① image at 坐标与角度改独立检查，坐标畸形不再吞角度超圈（`(at bogus 0 720)`=2、`(at bogus bogus bogus)`=2、组合叠加 pin）；② ACG font 断言恢复双侧（want 零/非零双分支）并带 (typ, inner, want) 复现信息；③ Kawi 零循环 Unicode 版本分档守卫（Cn 跳过+最低运行计数，Kaithi 同补）。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 289 / check4 132 / kicad 462，函数合计 1215（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive f861a18` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACI 提案（step 366，实质面）

model 路径段首傈僳文（Lisu）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
