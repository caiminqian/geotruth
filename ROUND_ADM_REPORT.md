# Round ADM 报告（queue H step 396）

无既有断言删除。

## 三面结论

1. **model 路径段首卢恩文（Runic）**：合成探针无静默洞，sound pin——字母 Lo U+16A0..U+16EA/U+16F1..U+16F8、标点 Po U+16EB..U+16ED、字母数字 Nl U+16EE..U+16F0 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/标点与字母数字段首词尾/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族组合记号/数字，通用组合记号段首照孤儿账、未分配 U+16F9..U+16FF 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 32、计数循环未分配两例可跳过预算二/最小运行六十一、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 95 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ADJ 强化，期望值合成探针实测）——二十四重复=23、空好交替二十二对双序各 65、二十三裸原子双序各 23、二十二仅 face=153、一好加十六轮数值/引号/bogus=432、二十二重复与 justify/hide 双畸形=27、缺尾=23、缺 hide/justify 各 22；leader/center/radial 24/66、25/148、25/155；非 Edge.Cuts 零计，gr_text/fp_text/property 十七重复各计十六。无判定改动。
3. **anchor circle×gr_poly SE 旋转**：一千零二十四分之一圈精确 pin（ADH 五百一十二分之一圈强化，含 argmin 来源）——0.17578125°…315.17578125° 八旋转四舌/锚顶/锚西舌恒 0.5、角舌恒 sqrt(2)−0.5、南舌 argmin 属多边形/边圆元素、锚顶舌 argmin 恒元素 0、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、十元素、旋转南/东/锚顶舌精确且 argmin 来源在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 320 / check4 132 / kicad 532，函数合计 1316（分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 03cb95a` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ADN 提案（step 397，实质面）

model 路径段首他加禄文（Tagalog）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
