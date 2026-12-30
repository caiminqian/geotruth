# Round ACR 报告（step 375）

无既有断言删除。

## 三面结论

1. **model 路径段首巴塔克文**：合成探针无静默洞，sound pin。字母 Lo U+1BC0..U+1BE5、标点 Po U+1BFC..U+1BFF 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/首末标点段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn/Mc U+1BE6..U+1BF3 段首照孤儿账、块内未分配 U+1BF4..U+1BFB 照未分配账（Unicode 分档同 ABU，零循环 `_zskipped<=5`/`_zran>=20`、计数循环 `_skipped<=8`/`_ran>=40`，版本钉 unicodedata 15.0.0），无本族数字，ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，巴塔克文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ACO 强化）——单挂引号 "yes" 零计，十七重复=16、空好交替十四对双序各 27、十六裸原子双序各 16、十五仅 bogus=29、多余 token 递增十五节点=119、数值+引号+十一 bogus=24、十五重复与 justify 双畸形=17、缺 justify/font 各 15；leader/center/radial 17/28、31/18、18/18；非 Edge.Cuts 零计，gr_text/fp_text/property 九重复各计八。断言消息带 want。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：六十四分之一圈精确 pin（ACM 三十二分之一圈强化，含 argmin 来源）——2.8125°…317.8125° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 174.375° 零 unknown、二元素、旋转南/东/锚顶舌精确。

## 网页席残差

ACO–ACQ 网页席玻尔 NEEDS_WORK：逆序端帽 zip 前加类型序断言（同形四处）；ACO 旋转锚顶舌补值断言、对角舌补旋转值与 argmin 断言。check3 复跑 299 全绿，零案例逐字一致不变。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 299 / check4 132 / kicad 487，函数合计 1250（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 005de1e` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACS 提案（step 376，实质面）

model 路径段首莱布查文（Lepcha）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
