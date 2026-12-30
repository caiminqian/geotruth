# Round ACU 报告（step 378）

无既有断言删除。

## 三面结论

1. **model 路径段首索拉什特拉文**：合成探针无静默洞，sound pin。字母 Lo U+A882..U+A8B3、标点 Po U+A8CE..U+A8CF、数字 Nd U+A8D0..U+A8D9 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/首末标点与数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mc U+A880..U+A881 与 U+A8B4..U+A8C3、Mn U+A8C4..U+A8C5 段首照孤儿账、块内未分配 U+A8C6..U+A8CD 与 U+A8DA..U+A8DF 照未分配账（Unicode 分档同 ABU，`_skipped<=8`/`_ran>=40`，零循环 Cn 守卫、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，索拉什特拉文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ACS 强化）——十八重复=17、空好交替十六对双序各 47、十七裸原子双序各 17、十六仅 face=111、一好加十轮数值/引号/bogus=270、十六重复与 justify/hide 双畸形=21、缺尾=17、缺 hide/justify 各 16；leader/center/radial 18/48、19/106、19/113；非 Edge.Cuts 零计，gr_text/fp_text/property 十一重复各计十。断言消息带 want。无判定改动。
3. **anchor circle×gr_line SE 旋转**：六十四分之一圈精确 pin（ACP 三十二分之一圈强化，含 argmin 来源）——2.8125°…317.8125° 八旋转两侧舌/端帽舌/锚四舌恒 0.5、侧舌 argmin 恒元素 1/锚顶舌恒元素 0、线心/锚心恒 −2、逆序端帽互换且两侧舌复核（类型序先断言）、宽描边原端帽舌 −0.5、零宽只剩锚圆；文件解析 footprint 旋转 174.375° 零 unknown、四元素、旋转端帽心精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 302 / check4 132 / kicad 494，函数合计 1260（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 6588529` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACV 提案（step 379，实质面）

model 路径段首克耶文（Kayah Li）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
