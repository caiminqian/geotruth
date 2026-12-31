# Round ADR 报告（queue H step 401）

无既有断言删除。

## 三面结论

1. **model 路径段首林布文（Limbu）**：合成探针无静默洞，sound pin——字母 Lo U+1900..U+191E、符号 So U+1940、标点 Po U+1944..U+1945、数字 Nd U+1946..U+194F 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/其余字母单字段首词尾/符号标点数字段首词尾/本族组合记号词内/通用组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn U+1920..U+1922/U+1927..U+1928/U+1932/U+1939..U+193B 与 Mc U+1923..U+1926/U+1929..U+192B/U+1930..U+1931/U+1933..U+1938 段首照孤儿账、未分配 U+191F/U+192C..U+192F/U+193C..U+193F/U+1941..U+1943 照未分配账（Unicode 分档同 ABU，零循环 Cn 守卫精确计数 46、计数循环未分配两例可跳过预算二/最小运行六十三、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。探针行 AST 核对 111 行无重复。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ADO 强化，期望值合成探针实测）——单挂引号 "yes" 零计，二十五重复=24、空好交替二十二对双序各 43、二十四裸原子双序各 24、二十三仅 bogus=45、多余 token 递增二十三节点=275、数值+引号+十九 bogus=40、二十三重复与 justify 双畸形=25、缺 justify/font 各 23；leader/center/radial 25/44、47/26、26/26；非 Edge.Cuts 零计，gr_text/fp_text/property 十七重复各计十六。无判定改动。
3. **anchor circle×gr_poly SE 旋转**：二千零四十八分之一圈精确 pin（ADM 一千零二十四分之一圈强化，含 argmin 来源）——0.087890625°…315.087890625° 八旋转四舌/锚顶/锚西舌恒 0.5、角舌恒 sqrt(2)−0.5、南舌 argmin 属多边形/边圆元素、锚顶舌 argmin 恒元素 0、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、十元素、旋转南/东/锚顶舌精确且 argmin 来源在位。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 325 / check4 132 / kicad 542，函数合计 1331（AST 分项求和一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive f0c79a7` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，验证树已清理。

## ADS 提案（step 402，实质面）

model 路径段首傣勒文（Tai Le）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
