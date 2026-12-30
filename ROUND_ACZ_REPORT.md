# Round ACZ 报告（queue H step 383）

无既有断言删除。

## 三面结论

1. **model 路径段首缅甸扩展 B 文（Myanmar Extended-B）**：合成探针无静默洞，sound pin——字母 Lo U+A9E0..U+A9E4/U+A9E7..U+A9EF/U+A9FA..U+A9FE、修饰字母 Lm U+A9E6、数字 Nd U+A9F0..U+A9F9 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/修饰字母与数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族标点，本族组合记号 Mn U+A9E5 段首照孤儿账、未分配 U+A9FF 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ACW 强化）——单挂引号 "yes" 零计，十九重复=18、空好交替十六对双序各 31、十八裸原子双序各 18、十七仅 bogus=33、多余 token 递增十七节点=152、数值+引号+十三 bogus=28、十七重复与 justify 双畸形=19、缺 justify/font 各 17；leader/center/radial 19/32、35/20、20/20；非 Edge.Cuts 零计，gr_text/fp_text/property 十一重复各计十。无判定改动。
3. **anchor circle×gr_line SE 旋转**：一百二十八分之一圈精确 pin（ACU 六十四分之一圈强化，含 argmin 来源）——1.40625°…316.40625° 八旋转两侧舌/端帽舌/锚四舌恒 0.5、侧舌 argmin 恒元素 1/锚顶舌恒元素 0、线心/锚心恒 −2、逆序端帽互换且两侧舌复核、宽描边原端帽舌 −0.5、零宽只剩锚圆；文件解析 footprint 旋转 174.375° 零 unknown、四元素、旋转端帽心与锚顶舌精确且 argmin 来源在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 307 / check4 132 / kicad 506，函数合计 1277（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive cab317c` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0（首试 39 字符路径 report_html 确定性字节假红，已按等长口径重跑通过），树已清理。

## ADA 提案（step 384，实质面）

model 路径段首泰阮文（Tai Tham）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_arc SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
