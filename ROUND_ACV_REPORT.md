# Round ACV 报告（step 379）

无既有断言删除。

## 三面结论

1. **model 路径段首克耶文**：合成探针无静默洞，sound pin。数字 Nd U+A900..U+A909、字母 Lo U+A90A..U+A925、标点 Po U+A92E..U+A92F 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/首末标点与数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn U+A926..U+A92D 段首照孤儿账、块内全分配无未分配码点（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环 `_skipped==0`/`_ran==55` 精确计数、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，克耶文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ACT 强化）——单挂 right bottom mirror 零计，十七重复=16、空好交替十五对双序各 44、十六裸原子双序各 16、十六仅 bogus=31、十五双畸形=22、一好加九轮数值/引号/bogus/bogus=63、十五重复与 hide 双畸形=17、缺尾=16/15、缺 font=16；leader/center/radial 17/45、18/33、18/18；非 Edge.Cuts 零计，gr_text/fp_text/property 十一重复各计十。断言消息带 want。无判定改动。
3. **anchor circle×gr_arc SE 旋转**：六十四分之一圈精确 pin（ACQ 三十二分之一圈强化，含 argmin 来源）——2.8125°…317.8125° 八旋转端帽/bbox 旋转矩阵像、帽舌/对角舌恒 0.5 且帽舌 argmin 属帽/扇元素、锚舌 argmin 恒元素 0、中心/扇区恒 −2、fill none 十九元素中心舌精确式、宽描边/零宽读数旋转不变、二十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、二十元素、旋转帽舌精确。
4. **ACR–ACU 网页席 DeepSeek 残差**：ACO 文件分支旋转锚顶舌补值与 argmin 断言（旋转循环内原有 argmin 在位，文件分支此前无锚顶探针），check3 复跑全绿。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 303 / check4 132 / kicad 496，函数合计 1263（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 8a58385` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACW 提案（step 380，实质面）

model 路径段首勒姜文（Rejang）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
