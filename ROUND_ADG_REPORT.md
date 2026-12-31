# Round ADG 报告（queue H step 390）

无既有断言删除。

## 三面结论

1. **model 路径段首切罗基补充文（Cherokee Supplement）**：合成探针无静默洞，sound pin——小写字母 Ll U+AB70..U+ABBF（全块 80 码点全分配）段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字/标点/未分配码点，通用组合记号段首照孤儿账（Unicode 分档同 ABU，零循环与计数循环均带 Cn 跳过分支、精确运行计数 32/63、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ADD 强化）——二十二重复=21、空好交替二十对双序各 59、二十一裸原子双序各 21、二十仅 face=139、一好加十四轮数值/引号/bogus=378、二十重复与 justify/hide 双畸形=25、缺尾=21、缺 hide/justify 各 20；leader/center/radial 22/60、23/134、23/141；非 Edge.Cuts 零计，gr_text/fp_text/property 十五重复各计十四。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：五百一十二分之一圈精确 pin（ADB 二百五十六分之一圈强化，含 argmin 来源）——0.3515625°…315.3515625° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 314 / check4 132 / kicad 520，函数合计 1298（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 8345b0a` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADH 提案（step 391，实质面）

model 路径段首切罗基文（Cherokee）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
