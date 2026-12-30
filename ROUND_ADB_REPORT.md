# Round ADB 报告（queue H step 385）

无既有断言删除。

## 三面结论

1. **model 路径段首傣越文（Tai Viet）**：合成探针无静默洞，sound pin——字母 Lo U+AA80..U+AAAF/U+AAB1/U+AAB5..U+AAB6/U+AAB9..U+AABD/U+AAC0/U+AAC2/U+AADB..U+AADC、修饰字母 Lm U+AADD、标点 Po U+AADE..U+AADF 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/修饰字母与首末标点段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族数字，本族组合记号 Mn 段首照孤儿账、未分配 U+AAC3..U+AADA 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ACY 强化）——单挂 right bottom mirror 零计，十九重复=18、空好交替十七对双序各 50、十八裸原子双序各 18、十八仅 bogus=35、十七双畸形=25、一好加十一轮数值/引号/bogus/bogus=77、十七重复与 hide 双畸形=19、缺尾=18/17、缺 font=18；leader/center/radial 19/51、20/37、20/20；非 Edge.Cuts 零计，gr_text/fp_text/property 十三重复各计十二。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：二百五十六分之一圈精确 pin（ACW 一百二十八分之一圈强化，含 argmin 来源）——0.703125°…315.703125° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确。

## 网页席残差（ACV–ACZ 玻尔 NEEDS_WORK）

- ACX 文件分支东舌补 argmin 来源断言（元素 4，南舌 1/2/3 与锚顶 0 原有）；ACY 文件分支南/东舌补 argmin 来源断言（各元素 1，锚顶 0 原有）；ACZ 文件分支两侧舌补 argmin 来源断言（各元素 1，锚顶 0 原有）。实测裁决后落地，三测试复跑全绿。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 309 / check4 132 / kicad 510，函数合计 1283（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后（含残差后复核）同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 3c416a6` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADC 提案（step 386，实质面）

model 路径段首梅泰扩展文（Meetei Mayek Extensions）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
