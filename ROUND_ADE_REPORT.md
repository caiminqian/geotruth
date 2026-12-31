# Round ADE 报告（queue H step 388）

无既有断言删除。

## 三面结论

1. **model 路径段首埃塞俄比亚扩展 A 文（Ethiopic Extended-A）**：合成探针无静默洞，sound pin——字母 Lo U+AB01..U+AB06/U+AB09..U+AB0E/U+AB11..U+AB16/U+AB20..U+AB26/U+AB28..U+AB2E 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字/标点，通用组合记号段首照孤儿账、未分配 U+AB00/U+AB07..U+AB08/U+AB0F..U+AB10/U+AB17..U+AB1F/U+AB27/U+AB2F 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环未分配两例可跳过预算二/最小运行六十一、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ADB 强化）——单挂 right bottom mirror 零计，二十重复=19、空好交替十八对双序各 53、十九裸原子双序各 19、十九仅 bogus=37、十八双畸形=27、一好加十二轮数值/引号/bogus/bogus=84、十八重复与 hide 双畸形=20、缺尾=19/18、缺 font=19；leader/center/radial 20/54、21/39、21/21；非 Edge.Cuts 零计，gr_text/fp_text/property 十四重复各计十三。无判定改动。
3. **anchor circle×gr_line SE 旋转**：二百五十六分之一圈精确 pin（ACZ 一百二十八分之一圈强化，含 argmin 来源）——0.703125°…315.703125° 八旋转两侧舌/端帽舌/锚四舌恒 0.5、侧舌 argmin 恒元素 1/锚顶舌恒元素 0、线心/锚心恒 −2、逆序端帽互换且两侧舌复核、宽描边原端帽舌 −0.5、零宽只剩锚圆；文件解析 footprint 旋转 174.375° 零 unknown、四元素、旋转端帽心与侧/锚顶舌精确且 argmin 来源在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 312 / check4 132 / kicad 516，函数合计 1292（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive e4650be` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADF 提案（step 389，实质面）

model 路径段首埃塞俄比亚扩展 B 文（Ethiopic Extended-B）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
