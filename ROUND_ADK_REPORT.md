# Round ADK 报告（queue H step 394）

无既有断言删除。

## 三面结论

1. **model 路径段首统一加拿大土著语音节扩展 A 文（Unified Canadian Aboriginal Syllabics Extended-A）**：合成探针无静默洞，sound pin——字母 Lo U+11AB0..U+11ABF（全块 16 码点全分配）段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字/标点/未分配码点，通用组合记号段首照孤儿账（Unicode 分档同 ABU，零循环与计数循环 Cn 守卫精确计数 32/63、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 95 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ADH 强化，期望值合成探针实测）——单挂 right bottom mirror 零计，二十二重复=21、空好交替二十对双序各 59、二十一裸原子双序各 21、二十一仅 bogus=41、二十双畸形=30、一好加十四轮数值/引号/bogus/bogus=98、二十重复与 hide 双畸形=22、缺尾=21/20、缺 font=21；leader/center/radial 22/60、23/43、23/23；非 Edge.Cuts 零计，gr_text/fp_text/property 十六重复各计十五。无判定改动。
3. **anchor circle×gr_arc SE 旋转**：五百一十二分之一圈精确 pin（ADF 二百五十六分之一圈强化，含 argmin 来源）——0.3515625°…315.3515625° 八旋转端帽/bbox 旋转矩阵像、帽舌/对角舌恒 0.5 且帽舌 argmin 属帽/扇元素、锚舌 argmin 恒元素 0、中心/扇区恒 −2、fill none 十九元素中心舌精确式、宽描边/零宽读数旋转不变、二十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、二十元素、旋转帽舌精确且文件分支端帽半径恒 1.0 在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 318 / check4 132 / kicad 528，函数合计 1310（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 721a704` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADL 提案（step 395，实质面）

model 路径段首欧甘文（Ogham）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
