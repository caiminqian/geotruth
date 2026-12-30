# Round ACM 报告（step 370）

无既有断言删除。

## 三面结论

1. **model 路径段首苗文**：合成探针无静默洞，sound pin。字母 Lo U+16F00..U+16F4A 与 U+16F50、声调字母 Lm U+16F93..U+16F9F 段首合法零计（四码点词/内部段/单字基名/末主字母与鼻化字母段首词尾/首末声调字母段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；无本族数字/标点，本族组合记号 Mn U+16F4F、U+16F8F..U+16F92 与 Mc U+16F51..U+16F87 段首照孤儿账、块内未分配 U+16F4B..U+16F4E 与 U+16F88..U+16F8E 照未分配账（Unicode 分档同 ABU，`_skipped<=5`/`_ran>=40`，零循环 Cn 守卫旧运行时跳过、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 font**：sound pin（ACJ 强化）——十五重复=14、空好交替十三对双序各 38、十四裸原子双序各 14、十三仅 face=90、一好加七轮数值/引号/bogus=189、十三重复与 justify/hide 双畸形=18、缺尾=14、缺 hide/justify 各 13；leader/center/radial 同口径 15/39、16/85、16/92；非 Edge.Cuts 零计，gr_text/fp_text/property 八重复各计七。断言消息带 want。无判定改动。
3. **anchor circle×gr_circle SE 旋转**：三十二分之一圈精确 pin（ACH 十六分之一圈强化，含 argmin 来源）——5.625°…320.625° 八旋转圆心为旋转矩阵像、半径恒 6、八舌恒 0.5 且盘舌 argmin 恒元素 1/锚舌恒元素 0、盘心/锚心恒 −2、fill none 环心 2.0、宽描边/零宽读数旋转不变；文件解析 footprint 旋转 168.75° 零 unknown、二元素、旋转南/东/锚顶舌精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 294 / check4 132 / kicad 475，函数合计 1233（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 1fdd1b0` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACN 提案（step 371，实质面）

model 路径段首彝文（Yi）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 justify 节点内部完整性披露复核；check3 anchor circle 与 gr_poly SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
