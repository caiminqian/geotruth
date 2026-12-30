# Round ACL 报告（step 369）

无既有断言删除。

## 三面结论

1. **model 路径段首巴姆穆补充文**：合成探针无静默洞，sound pin。字母 Lo U+16800..U+16A38 段首合法零计（四码点词/内部段/单字基名/末字母 U+16A38 段首与词尾/通用组合记号词内/保留名邻接/变量段后），不入段首合并账防双计；无本族组合记号/数字/标点，通用组合记号段首照孤儿账、块内未分配 U+16A39..U+16A3F 照未分配账（Unicode 分档同 ABU，`_skipped<=5`/`_ran>=40`，零循环 Cn 守卫旧运行时跳过、版本钉 unicodedata 15.0.0），ZWJ/ZWNJ 照 Cf、全角空格/NBSP 照空白、段首连字符/竖线/裸 $ 各入本账；与绝对/UNC/盘符/scheme/%VAR%/glob/保留名/空段/扩展名/内部点段/上跳/8.3 逐项叠加（8.3 前缀恰六字计一、七字零计对照），重复 model 逐个判。仅口径注释，README 枚举+计数同步。
2. **dimension 内 gr_text effects 重复 hide**：sound pin（ACI 强化）——单挂引号 "no" 零计，十五重复=14、空好交替十二对双序各 23、十四裸原子双序各 14、十三仅 bogus=25、多余 token 递增十三节点=90、数值+引号+九 bogus=20、十三重复与 justify 双畸形=15、缺 justify/font 各 13；leader/center/radial 同口径 15/24、27/16、16/16；非 Edge.Cuts 零计，gr_text/fp_text/property 七重复各计六。断言消息带 want。无判定改动。
3. **anchor circle×gr_arc SE 旋转**：十六分之一圈精确 pin（ACG 八分之一圈强化）——11.25°…326.25° 八旋转端帽/bbox 旋转矩阵像、帽舌/对角舌恒 0.5、中心/扇区恒 −2、fill none 十九元素中心舌精确式、宽描边/零宽读数不变、二十元素 type 序不变；文件解析 footprint 旋转 157.5° 零 unknown、二十元素、旋转帽舌精确。

## 测试与零案例对账

- 测试数：check1 51 / check2 69 / check3 293 / check4 132 / kicad 473，函数合计 1230（AST 顶层定义逐脚本实测，分项求和与合计一致），coverage audit 72 真跑。全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）。
- 零案例改前/改后同法 CLI demo fixture 序列化逐字一致（cmp 通过、sha256 相同）：check1 53B sha256 `4fd4646145d1…`、check2 1158B `0e0b2e859096…`、check3 304B `ed022bd6c443…`、check4 6167B `183684306f47…`，无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 60066b0` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，树已清理。

## ACM 提案（step 370，实质面）

model 路径段首苗文（Miao）形态完整性披露复核（合成证明先行，真洞修+pin，防双计与 Unicode 版本分档口径同前）；dimension 内 gr_text effects 重复 font 节点内部完整性披露复核；check3 anchor circle 与 gr_circle SE 偏移舌形 gap 精确 pin（旋转变体强化面）。零案例逐字一致门不变，含「无既有断言删除」行。
