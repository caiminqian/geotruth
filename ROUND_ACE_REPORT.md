# Round ACE 报告（step 362）

提交：`34dc2cf`（代码+测试+README）+ `53da5ab`（ABZ–ACC 网页席 Qwen 残差）+ 本报告。基线 `8883eb9`。no push，stage 按文件名。无既有断言删除。

## 三面裁决

1. **model 路径段首贡贾拉贡迪文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo（U+11D60..U+11D65/U+11D67..U+11D68/U+11D6A..U+11D89/U+11D98）、组合记号 Mc（U+11D8A..U+11D8E/U+11D93..U+11D94/U+11D96）与 Mn（U+11D90..U+11D91/U+11D95/U+11D97）、数字 Nd（U+11DA0..U+11DA9），无本族标点，块内未分配 U+11D66/U+11D69/U+11D8F/U+11D92/U+11D99..U+11D9F/U+11DAA..U+11DAF。合成探针无静默洞：字母/数字段首合法零计（四码点贡贾拉贡迪词、内部段、单字基名 U+11D60、OM U+11D98 段首与词尾、数字零 U+11DA0 与数字九 U+11DA9 段首与词尾、字母 SA U+11D89、RA/VA/PA 段首与词尾、组合记号词内、保留名邻接、变量段后），不入段首合并账防双计；本族组合记号 Mc U+11D8A/U+11D96 与 Mn U+11D90/U+11D97 及通用组合记号段首入孤儿账、未分配入未分配账（Unicode 版本分档口径同 ABU：未来赋值则跳过该例，保留最低运行计数断言 `_skipped<=5`、`_ran>=40`）、ZWJ/ZWNJ 入 Cf 账、全角空格/NBSP 入空白账，段首连字符/竖线/裸 $ 各入本账一；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰六字计一、七字零计对照）。无判定改动（仅口径注释），README 枚举补段首贡贾拉贡迪文、计数同步。新增 `test_ace_footprint_model_path_segment_leading_gunjala_gondi`。
2. **dimension 内 gr_text effects 重复 justify：sound pin（ACB 强化）。** 单挂 right bottom mirror 零计，十一节点重复=10、空好交替九对双序各 26、十裸原子邻接双序各 10、十仅 bogus=19、九双畸形组合=13、一好节点加三轮数值/引号/bogus/bogus=21、九重复与 hide 双畸形交互=11、缺尾=10/9、缺 font=10；leader/center/radial 同口径 11/27、12/21、12/12；非 Edge.Cuts 重复零计（板框层门控），gr_text/fp_text 直挂五重复各计四、property 五重复入 footprint 账四。无判定改动。新增 `test_ace_board_edge_dimension_gr_text_effects_repeat_justify_arbitration`。
3. **anchor circle×gr_rect SE 偏移舌形 gap 旋转变体精确 pin（ABZ 对角旋转强化至八分之一圈）。** SE 偏移矩形 start (16.5,-16.5) end (26.5,-6.5) 描边 2 fill solid，外廓 15.5..27.5/-17.5..-5.5，四舌/锚顶/对角舌精确 0.5，SE 角探针精确 3sqrt2-3，块心/锚心 -2，fill none 九元素腔心舌 2.0，宽描边南舌外移/原舌 -0.5，零宽南舌 1.5。旋转 22.5°/67.5°/112.5°/157.5°/202.5°/247.5°/292.5°/337.5° 全部旋转舌恒 0.5、角探针恒 3sqrt2-3、中心/fill none/宽描边/零宽读数旋转不变、元素 type 序与点数不变。文件解析 footprint 旋转 135° 同 mm 几何零 unknown、二元素、锚圆 center/radius 与旋转南/东舌精确断言、unknown 键不虚构。新增 check3 测试 1 个。
4. **ABZ–ACC 网页席 Qwen 残差。** ① ACB/ACC 测试 `_scan` 未绑定指控不成立：两轮 `_scan` 均由 `board, _scan = _vw_parse(...)` 先绑定后读（AST store/load 核对），ACB/ACC 四测试单跑与全套均绿，无 UnboundLocalError。② ABZ 分档循环补 `_ran`/`_skipped` 最低运行守卫（`_skipped<=4`、`_ran>=40`，四可跳行）。③ image at 角度超圈真洞修：`(image (at 0 0 720))` 此前静默零计，现按板框标注 at 界 [-360, 360] 计一（360 整圈合法、畸形角度不双计、多余 token 叠加）。④ image 各槽 pin：空 layer/uuid 计一、layer/uuid/scale extras 逐个计、数值 data token 此前静默零计现逐个计（base64 串零计不收紧），新增 `test_ace_abz_acc_web_residual_image_slots`。B2/C1-C3/D1 已在 ACD 修（image locked 缺值、at 多余 token、真实 globals 断言、本族探针词、_skipped 界、Soyombo 注释）。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 286 / check4 132 / kicad 455，函数合计 1205（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定；残差批后复跑全套）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 53da5ab` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理（首试 53 字符路径 report_html 确定性字节断言假 FAIL，改等长后全绿）。

## ACF 提案（step 363，实质面）

model 路径段首望加锡文（Makasar）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
