# Round ADQ 报告（queue H step 400）

无既有断言删除。

## 三面结论

1. **model 路径段首塔格班瓦文（Tagbanwa）**：合成探针无静默洞，sound pin——字母 Lo U+1760..U+176C/U+176E..U+1770 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/本族组合记号词内/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族数字/标点，本族组合记号 Mn U+1772..U+1773 段首照孤儿账、未分配 U+176D/U+1771/U+1774..U+177F 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 37、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 102 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ADN 强化，期望值合成探针实测）——单挂 right bottom mirror 零计，二十四重复=23、空好交替二十二对双序各 65、二十三裸原子双序各 23、二十三仅 bogus=45、二十二双畸形=32、一好加十六轮数值/引号/bogus/bogus=112、二十二重复与 hide 双畸形=24、缺尾=23/22、缺 font=23；leader/center/radial 24/66、25/47、25/25；非 Edge.Cuts 零计，gr_text/fp_text/property 十八重复各计十七。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：二千零四十八分之一圈精确 pin（ADL 一千零二十四分之一圈强化，含 argmin 来源）——0.087890625°…315.087890625° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确。
4. **网页席残差（ADG–ADM 玻尔 NEEDS_WORK）**：ADJ 逆序 gr_line 端帽半径断言补齐（逆序分支两端帽 radius 恒 1.0，与正序同钉）；Meetei Mayek U+AAEF 类别注释更正——实测 unicodedata 15.0.0 为 Mc 非 Mn，kicad.py 与 test_kicad.py 注释 Mc 列补 U+AAEF、Mn 列删 U+AAEF，行为 pin 不变。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 324 / check4 132 / kicad 540，函数合计 1328（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive ca82fcd` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADR 提案（step 401，实质面）

model 路径段首林布文（Limbu）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
