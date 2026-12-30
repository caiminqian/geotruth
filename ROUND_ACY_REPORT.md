# Round ACY 报告（queue H step 382）

无既有断言删除。

## 三面结论

1. **model 路径段首缅甸扩展 A 文（Myanmar Extended-A）**：合成探针无静默洞，sound pin——字母 Lo U+AA60..U+AA6F/U+AA71..U+AA76/U+AA7A/U+AA7E..U+AA7F、修饰字母 Lm U+AA70、符号 So U+AA77..U+AA79 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/修饰字母与首末符号段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；块内全分配、无本族数字标点，本族组合记号 Mc U+AA7B/U+AA7D、Mn U+AA7C 段首照孤儿账（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环 `_skipped==0`/`_ran==65` 精确计数、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ACV 强化）——单挂 right bottom mirror 零计，十八重复=17、空好交替十六对双序各 47、十七裸原子双序各 17、十七仅 bogus=33、十六双畸形=23、一好加十轮数值/引号/bogus/bogus=70、十六重复与 hide 双畸形=18、缺尾=17/16、缺 font=17；leader/center/radial 18/48、19/35、19/19；非 Edge.Cuts 零计，gr_text/fp_text/property 十二重复各计十一。无判定改动。
3. **anchor circle×gr_rect SE 旋转**：一百二十八分之一圈精确 pin（ACT 六十四分之一圈强化，含 argmin 来源）——1.40625°…316.40625° 八旋转四舌/锚顶/对角舌恒 0.5、南舌 argmin 恒元素 1/锚顶舌恒元素 0、SE 角探针恒 3√2−3、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、type 序与点数不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确且 argmin 来源在位。
4. **ACR–ACU 网页席书生残差**：ACS property font 十重复=9 与 ACU 十一重复=10 为不同重数、非矛盾；实测裁决 pin 十/十一/十二重复=9/10/11，board-edge 账恒零。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 306 / check4 132 / kicad 504，函数合计 1274（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定；残差后 kicad 复跑 504 全绿）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive d8974af` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACZ 提案（step 383，实质面）

model 路径段首缅甸扩展 B 文（Myanmar Extended-B）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
