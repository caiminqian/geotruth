# Round ADO 报告（queue H step 398）

无既有断言删除。

## 三面结论

1. **model 路径段首哈努诺文（Hanunoo）**：合成探针无静默洞，sound pin——字母 Lo U+1720..U+1731、标点 Po U+1735..U+1736 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/标点段首词尾/本族组合记号词内/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族数字，本族组合记号 Mn U+1732..U+1733、Mc U+1734 段首照孤儿账、未分配 U+1737..U+173F 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 37、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 102 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ADL 强化，期望值合成探针实测）——单挂引号 "yes" 零计，二十四重复=23、空好交替二十一对双序各 41、二十三裸原子双序各 23、二十二仅 bogus=43、多余 token 递增二十二节点=252、数值+引号+十八 bogus=38、二十二重复与 justify 双畸形=24、缺 justify/font 各 22；leader/center/radial 24/42、45/25、25/25；非 Edge.Cuts 零计，gr_text/fp_text/property 十六重复各计十五。无判定改动。
3. **anchor circle×gr_line SE 旋转**：一千零二十四分之一圈精确 pin（ADJ 五百一十二分之一圈强化，含 argmin 来源）——0.17578125°…315.17578125° 八旋转两侧舌/端帽舌/锚四舌恒 0.5、侧舌 argmin 恒元素 1/锚顶舌恒元素 0、线心/锚心恒 −2、逆序端帽互换且两侧舌复核、宽描边原端帽舌 −0.5、零宽只剩锚圆；文件解析 footprint 旋转 174.375° 零 unknown、四元素、旋转端帽心与侧/锚顶舌精确且 argmin 来源在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 322 / check4 132 / kicad 536，函数合计 1322（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive ff1d9d2` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理（首试路径误为 85 字符致 report_html rc=1，已按 52 字符等长口径重跑通过）。

## ADP 提案（step 399，实质面）

model 路径段首布希德文（Buhid）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
