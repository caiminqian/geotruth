# Round ADD 报告（queue H step 387）

无既有断言删除。

## 三面结论

1. **model 路径段首埃塞俄比亚扩展文（Ethiopic Extended）**：合成探针无静默洞，sound pin——字母 Lo U+2D80..U+2D96/U+2DA0..U+2DA6/U+2DA8..U+2DAE/U+2DB0..U+2DB6/U+2DB8..U+2DBE/U+2DC0..U+2DC6/U+2DC8..U+2DCE/U+2DD0..U+2DD6/U+2DD8..U+2DDE 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字/标点，通用组合记号段首照孤儿账、未分配 U+2D97..U+2D9F 与孤立未分配码点照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环未分配两例可跳过预算二/最小运行六十一、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ADA 强化）——二十一重复=20、空好交替十九对双序各 56、二十裸原子双序各 20、十九仅 face=132、一好加十三轮数值/引号/bogus=351、十九重复与 justify/hide 双畸形=24、缺尾=20、缺 hide/justify 各 19；leader/center/radial 21/57、22/127、22/134；非 Edge.Cuts 零计，gr_text/fp_text/property 十四重复各计十三。无判定改动。
3. **anchor circle×gr_rect SE 旋转**：二百五十六分之一圈精确 pin（ACY 一百二十八分之一圈强化，含 argmin 来源）——0.703125°…315.703125° 八旋转四舌/锚顶/对角舌恒 0.5、南舌 argmin 恒元素 1/锚顶舌恒元素 0、SE 角探针恒 3√2−3、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、type 序与点数不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确且 argmin 来源在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 311 / check4 132 / kicad 514，函数合计 1289（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 61f27b9` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADE 提案（step 388，实质面）

model 路径段首埃塞俄比亚扩展 A 文（Ethiopic Extended-A）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
