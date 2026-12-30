# Round ABU 报告（step 352）

提交：`fb1e54c`（代码+测试+README）+ `9ea2aa0`（ABP–ABT 网页席 DeepSeek/玻尔残差）+ `7aa09cd`（Qwen/Kimi 残差）+ 本报告。基线 `ef66aab`。no push，stage 按文件名。无既有断言删除。

注：盯梢 cron 重复派工与本轮同面，`fb1e54c` 为三面代码提交，本报告在其上独立核验三面完整性并合并 ABP–ABT 五席（DeepSeek PASS、Qwen/Kimi/玻尔 NEEDS_WORK、书生缺席、Step5 额度缺席）残差裁决，未重复做同一面、未覆盖其提交。

## 三面裁决

1. **model 路径段首阿洪文形态：sound pin。** unicodedata 15.0.0 核实：字母 Lo U+11700..U+1171A/U+11740..U+11746、组合记号 Mc/Mn U+1171D..U+1172B、十进制数字 Nd U+11730..U+11739、其他数字 No U+1173A/U+1173B、标点 Po U+1173C..U+1173E、符号 So U+1173F、块内未分配 U+1171B/U+1171C/U+1172C..U+1172F/U+11747..U+1174F。字母/数字/标点/符号段首合法零计，段首组合记号入孤儿账、未分配入未分配账（Unicode 版本分档：未来赋值则跳过该例，不按 Cn/非 Cn 二分假红），防双计口径同前。新增 `test_abu_footprint_model_path_segment_leading_ahom`。
2. **dimension 内 gr_text effects 重复 font：sound pin（ABR 强化）。** 九节点重复=8、空好交替十四节点双序各 20、八裸原子邻接双序各 8、七仅 face=48、好+数值+引号+四 bogus=54、七重复与 justify/hide 双畸形交互=12、缺尾=8、缺 justify/hide 各 7；leader/center/radial 同口径 9/21、10/43、10/50；非 Edge.Cuts 零计，gr_text/fp_text 直挂与 property 路由断言齐。新增 `test_abu_board_edge_dimension_gr_text_effects_repeat_font_arbitration`。
3. **anchor circle×gr_rect SE 偏移舌形 gap 旋转变体精确 pin（ABP 旋转 90°/270° 强化）。** 旋转 90° 块转至 NE center (11.5,21.5)、包围盒 5.5..17.5/15.5..27.5；旋转 270° 转至 SW center (-11.5,-21.5)、包围盒 -17.5..-5.5/-27.5..-15.5；两旋转四舌与锚圆舌精确 0.5、块心 -2、角外探针 3√2-3，fill none 腔心舌 2.0、宽描边舌外移、零宽舌 1.5；点列逐项旋转变换断言；文件分支零 unknown、unknown 键不虚构。新增 check3 测试 1 个。

## ABP–ABT 网页席残差裁决（合并去重）

1. **model 空串真洞修（DeepSeek/玻尔/Qwen 共项）**：cli.py placements model 由真值门改 `is not None`，`(model "")` scan 照披露空串，未声明/无合法节点仍无键（首节点缺槽由下条首合法胜后续绑定）；重复 model 绑定断言、畸形 model 循环补 `footprints[0].model==raw`、绑定注释改准。
2. **model 首合法胜裁决（Qwen）**：首节点缺槽/列表槽畸形不阻断后续合法节点绑定（同 layers/clearance 仲裁），空串首节点照绑不被覆盖；逐项 pin。
3. **fp_ 精确八名（玻尔）**：根级 fp 图元由前缀匹配改精确八名集合，未知 `fp_future`/`fp_lien` 入 root_unknown 非 board_edge，八已知 fp 名根级错位仍入 board_edge；逐项 pin。
4. **root 白名单裁决（Qwen）**：`image` 为真实 PCB 顶层节补入白名单零计；`lib_symbols`/`sheet_instances`/`no_connect` 为原理图节、`layer`/`font`/`rule_area` 非 PCB 顶层节，落根级照 root_unknown 计一且 scan 键在位（Kimi 披露键集完整性），不吞没；裸 `(gr_curve)` 路由 pin（board_edge 1、root 0）。
5. **_run_all 收集证据（玻尔）**：改 AST 独立枚举顶层 test_ 定义集与 globals 收集集对照，并绑定 `_run_all` 源码收集表达式与逐个调用形态，不再同谓词自证。
6. **ABS 文件分支（玻尔）**：补 board_edge/trace/via/root unknown 零断言与 scan 键缺席。
7. **README 计数口径（Qwen/Kimi）**：AST 顶层定义逐脚本实测分项求和=合计 1171（Kimi「1160≠1168」为算术误读，实测分项和与合计一致），口径文字改准为定义口径+各脚本执行方式不一（显式调用表/globals 收集/_run_all）；`ROUND_ABP_REPORT.md` 测试名多余 `_arbitration` 后缀改准。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 276 / check4 132 / kicad 431，函数合计 1171，coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（残差两批后各复跑全套）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过，残差后复核不变）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 7aa09cd` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0，树已清理。

## ABV 提案（step 353，实质面）

model 路径段首多格拉文（Dogra）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
