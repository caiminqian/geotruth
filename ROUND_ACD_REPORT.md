# Round ACD 报告（step 361）

提交：`98082d9`（代码+测试+README）+ `a681559`（ABZ–ACC 网页席玻尔残差）+ 本报告。基线 `7fa4e9d`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首马萨拉姆贡迪文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11D00..U+11D06/U+11D08..U+11D09/U+11D0B..U+11D30/U+11D46）、组合记号 Mn（U+11D31..U+11D36/U+11D3A/U+11D3C..U+11D3D/U+11D3F..U+11D45/U+11D47）、数字 Nd（U+11D50..U+11D59），无本族标点，块内未分配 U+11D07/U+11D0A/U+11D37..U+11D39/U+11D3B/U+11D3E/U+11D48..U+11D4F/U+11D5A..U+11D5F。合成探针无静默洞：字母/数字段首合法零计（四码点马萨拉姆贡迪词、内部段、单字基名 U+11D00、repha U+11D46 段首与词尾、数字零 U+11D50 与数字九 U+11D59 段首与词尾、字母 TRA U+11D30、PA/VA/RA 段首与词尾、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mn U+11D31/U+11D36/U+11D45/U+11D47 及通用组合记号段首入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留最低运行计数断言 `_skipped<=5`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首马萨拉姆贡迪文、计数同步。新增 `test_acd_footprint_model_path_segment_leading_masaram_gondi`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ACA 强化）。** 十二节点重复=11、空好交替十对双序各 29、十一裸原子邻接双序各 11、十仅 face=69、一好节点加四轮数值/引号/bogus=108、十重复与 justify/hide 双畸形交互=15、缺尾=11、缺 hide/justify 各 10；leader/center/radial 同口径 12/30、13/64、13/71；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂五重复各计四、property 五重复入 footprint 账四。无判定改动。新增 `test_acd_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_poly SE 偏移舌形 gap 旋转变体精确 pin（ABY 对角旋转强化至八分之一圈）。** SE 偏移方块四点描边 2 fill solid，外廓 15.5..27.5/-17.5..-5.5，四舌/锚顶/锚西舌精确 0.5，四角对角舌精确 sqrt(2)−0.5，块心/锚心 −2，fill none 九元素腔心舌 2.0，宽描边南舌外移/原舌 −0.5，零宽二元素南舌 1.5。旋转 22.5°/67.5°/112.5°/157.5°/202.5°/247.5°/292.5°/337.5° 全部旋转舌恒 0.5、角舌恒 sqrt(2)−0.5、中心/fill none/宽描边/零宽读数旋转不变、type 序十元素不变。文件解析 footprint 旋转 135° 同 mm 几何零 unknown、十元素、锚圆 center/radius 与旋转南/东舌精确断言、unknown 键不虚构。新增 check3 测试 1 个。
4. **ABZ–ACC 网页席残差真洞修。** DeepSeek：`(image (locked))` 缺值静默零计→计一；`(image (at 0 0 45 x y))` 多余 token 折叠计一→第四槽起逐个计（前三槽畸形/缺槽计一叠加），合法形态零计不收紧，新增 `test_acd_abz_acc_web_residual_image_locked_at`。玻尔：_run_all 行为测试保留真实 globals 清单断言（真实 callable test_ 名集与 AST 定义集逐名相等）；ACB/ACC 探针词误用上一族码点改本族（ACD 同步改本族马萨拉姆贡迪词）；最低运行守卫 `_skipped<=4` 与五可跳行矛盾改 `_skipped<=5`（ACA/ACB/ACC/ACD 四处）；Soyombo 注释组合记号零计矛盾改明仅词内零计、段首孤儿账。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 285 / check4 132 / kicad 452，函数合计 1201（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定；残差批后复跑全套）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive a681559` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ACE 提案（step 362，实质面）

model 路径段首贡贾拉贡迪文（Gunjala Gondi）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
