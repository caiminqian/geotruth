# Round ACS 报告（step 376）

无既有断言删除。

## 三面结论

1. **model 路径段首莱布查文**：合成探针无静默洞，sound pin。字母 Lo U+1C00..U+1C23/U+1C4D..U+1C4F、标点 Po U+1C3B..U+1C3F、数字 Nd U+1C40..U+1C49 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/首末标点与数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mc/Mn U+1C24..U+1C37 段首照孤儿账、块内未分配 U+1C38..U+1C3A 与 U+1C4A..U+1C4C 照未分配账（Unicode 分档同 ABU，零循环 `_zskipped<=5`/`_zran>=20`、计数循环 `_skipped<=8`/`_ran>=40`，版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，莱布查文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ACP 强化）——十七重复=16、空好交替十五对双序各 44、十六裸原子双序各 16、十五仅 face=104、一好加九轮数值/引号/bogus=243、十五重复与 justify/hide 双畸形=20、缺尾=16、缺 hide/justify 各 15；leader/center/radial 17/45、18/99、18/106；非 Edge.Cuts 零计，gr_text/fp_text/property 十重复各计九。断言消息带 want。无判定改动。
3. **anchor circle×gr_poly SE 旋转**：六十四分之一圈精确 pin（ACN 三十二分之一圈强化，含 argmin 来源）——2.8125°…317.8125° 八旋转四舌/锚顶/锚西舌恒 0.5、角舌恒 sqrt(2)−0.5、南舌 argmin 属多边形/边圆元素、锚顶舌 argmin 恒元素 0、块心/锚心恒 −2、fill none 九元素腔心 2.0、宽描边/零宽读数旋转不变、十元素 type 序不变；文件解析 footprint 旋转 174.375° 零 unknown、十元素、旋转南/东舌精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 300 / check4 132 / kicad 489，函数合计 1253（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 3e5b964` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACT 提案（step 377，实质面）

model 路径段首奥尔奇基文（Ol Chiki）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_rect SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
