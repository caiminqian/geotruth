# Round ADN 报告（queue H step 397）

无既有断言删除。

## 三面结论

1. **model 路径段首他加禄文（Tagalog）**：合成探针无静默洞，sound pin——字母 Lo U+1700..U+1711/U+171F 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/本族组合记号词内/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族数字/标点，本族组合记号 Mn U+1712..U+1714、Mc U+1715 段首照孤儿账、未分配 U+1716..U+171E 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 34、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 99 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ADK 强化，期望值合成探针实测）——单挂 right bottom mirror 零计，二十三重复=22、空好交替二十一对双序各 62、二十二裸原子双序各 22、二十二仅 bogus=43、二十一双畸形=31、一好加十五轮数值/引号/bogus/bogus=105、二十一重复与 hide 双畸形=23、缺尾=22/21、缺 font=22；leader/center/radial 23/63、24/45、24/24；非 Edge.Cuts 零计，gr_text/fp_text/property 十七重复各计十六。无判定改动。
3. **anchor circle×gr_rect SE 旋转**：一千零二十四分之一圈精确 pin（ADI 五百一十二分之一圈强化，含 argmin 来源）——0.17578125°…315.17578125° 八旋转四舌/锚顶/对角舌恒 0.5、南舌 argmin 恒元素 1/锚顶舌恒元素 0、SE 角探针恒 3√2−3、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、type 序与点数不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确且 argmin 来源在位。
4. **网页席残差**：ADG–ADM DeepSeek NEEDS_WORK——ADH 切罗基小写字母 Ll U+13F8..U+13FD 边界例补齐（U+13F8/U+13FD 单字段首、段首词尾各一例，零循环精确计数 32→36），实测通过。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 321 / check4 132 / kicad 534，函数合计 1319（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后（残差后复核）同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 219ae1a` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADO 提案（step 398，实质面）

model 路径段首哈努诺文（Hanunoo）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_line SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
