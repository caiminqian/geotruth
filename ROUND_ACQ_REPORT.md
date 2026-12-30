# Round ACQ 报告（step 374）

无既有断言删除。

## 三面结论

1. **model 路径段首巽他文**：合成探针无静默洞，sound pin。字母 Lo U+1B83..U+1BA0/U+1BAE..U+1BAF/U+1BBA..U+1BBF、数字 Nd U+1BB0..U+1BB9 段首合法零计（四码点词/内部段/单字基名/末字母段首词尾/数字零九段首词尾/本族组合记号词内/保留名邻接/变量段后/反斜杠段/七字 8.3 对照），不入段首合并账防双计；本族组合记号 Mn/Mc 段首照孤儿账、本块无本族标点与未分配码点（Unicode 分档同 ABU，零循环 `_zskipped<=5`/`_zran>=20`、计数循环 `_skipped==0`/`_ran>=40`，版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照，巽他文段后保留基名 CON/aux 计一），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 justify**：sound pin（ACN 强化）——单挂 right bottom mirror 零计，十五重复=14、空好交替十三对双序各 38、十四裸原子双序各 14、十四仅 bogus=27、十三双畸形=20、一好加七轮数值/引号/bogus/bogus=49、十三重复与 hide 双畸形=15、缺尾=14/13、缺 font=14；leader/center/radial 15/39、16/29、16/16；非 Edge.Cuts 零计，gr_text/fp_text/property 九重复各计八。断言消息带 want。无判定改动。
3. **anchor circle×gr_arc SE 旋转**：三十二分之一圈精确 pin（ACL 十六分之一圈强化，含 argmin 来源）——5.625°…320.625° 八旋转端帽/bbox 旋转矩阵像、帽舌/对角舌恒 0.5 且帽舌 argmin 属帽/扇元素、锚舌 argmin 恒元素 0、中心/扇区恒 −2、fill none 十九元素中心舌精确式、宽描边/零宽读数旋转不变、二十元素 type 序不变；文件解析 footprint 旋转 168.75° 零 unknown、二十元素、旋转帽舌精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 298 / check4 132 / kicad 485，函数合计 1247（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 6ed2995` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACR 提案（step 375，实质面）

model 路径段首巴塔克文（Batak）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 hide 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
