# Round ACW 报告（queue H step 380）

无既有断言删除。

## 三面结论

1. **model 路径段首勒姜文（Rejang）**：合成探针无静默洞，sound pin——字母 Lo U+A930..U+A946、标点 Po U+A95F 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/标点段首词尾与内部段/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn U+A947..U+A951、Mc U+A952..U+A953 段首照孤儿账、块内未分配 U+A954..U+A95E 照未分配账（Unicode 分档同 ABU，`_skipped<=8`/`_ran>=40`，零循环 Cn 守卫、版本钉 unicodedata 15.0.0），无本族数字，ZWJ/ZWNJ、全角空格/NBSP、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加，重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ACR 强化）——单挂引号 "yes" 零计，十八重复=17、空好交替十五对双序各 29、十七裸原子双序各 17、十六仅 bogus=31、多余 token 递增十六节点=135、数值+引号+十二 bogus=26、十六重复与 justify 双畸形=18、缺 justify/font 各 16；leader/center/radial 18/30、33/19、19/19；非 Edge.Cuts 零计，gr_text/fp_text/property 十重复各计九。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：一百二十八分之一圈精确 pin（ACR 六十四分之一圈强化，含 argmin 来源）——1.40625°…316.40625° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确。

## 网页席残差

ACR–ACU 网页席玻尔 NEEDS_WORK——data 深嵌套边界多叶 pin：三叶 nest64/nest65 逐叶计三、nest66/nest67 降级计一，边界精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 304 / check4 132 / kicad 499，函数合计 1267（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 紧凑排序序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 14dac12` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACX 提案（step 381，实质面）

model 路径段首占文（Cham）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
