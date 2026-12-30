# Round ABK 报告（queue H step 342）

基线 `bd00e45`，代码+测试+README 提交
`fd4e7ec`（4 文件 +500/−2），本报告为末
提交。提交版树为 `git archive fd4e7ec`。

## 1. footprint model 路径段首腓尼基文形态

合成探针复核结论：段首腓尼基文本身无
静默洞，本轮为 sound pin 锁定。段首腓
尼基文（字母 Lo U+10900..U+10915、数
字记号 No U+10916..U+1091B、词分隔符
Po U+1091F，无本族组合记号，块内未分
配 U+1091C..U+1091E）为标识符字面形
态合法零计（四码点词
U+10900 U+10901 U+1090A U+10900 基
名、内部段、单字基名、末字母、数字记
号段首、词分隔符段首/词尾、保留名邻
接、变量段后）；不设段首字符账、不与
段首合并账双计（口径同 YZ..ABJ），段
首连字符/竖线/裸 $ 各入本账一不因腓
尼基文漂移，通用组合记号 U+0301 段首
照孤儿账计一，块内未分配码点
U+1091C/U+1091D/U+1091E（Cn）照未分
配账计一，ZWJ/ZWNJ 照 Cf 账计一，全
角空格 U+3000 与 NBSP 照空白账计一。
基名无扩展名账计一、尾随空格/首空格/
尾随点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点
段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照，四码点词
照计一），重复 model 逐个判。只入披露
账、非 finding。无判定改动（仅口径注
释），既有期望无更新。README 账目枚举
补段首腓尼基文口径，测试计数行同步更
新。

## 2. dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABH 同面强化：
六节点重复/空好交替六节点/五裸原子邻
接/四仅 bogus/多余 token 四节点叠加/
justify 双畸形交互/数值+引号双畸形）。
aligned 单挂引号 "no" 零计；六节点重
复共五，空+好三组与好+空三组共五，五
裸 hide 原子与好节点邻接只计未知五
（两序同）。重复内部畸形逐个判：四仅
bogus 共七，多余 token 四节点共十，数
值+引号共二。justify 双畸形与 hide 四
重复共六，缺 justify/font 四重复共四。
leader/center/radial 单基线一/二/二上
同口径（六节点重复、空好交替、四仅
bogus、五裸原子逐项计）。非 Edge.Cuts
重复零计（板框层门控）。gr_text/fp_text
直挂重复逐个计一，property 重复入
footprint 账一。无判定改动。

## 3. anchor circle 与 gr_poly SE 精确 pin

几何精确 pin（ABF 同几何点列轮换二位
归一+旋转 90° 强化面，文件分支同 mm
几何）：锚圆短边半径 5 + SE 偏移方块
四点轮换二位描边宽 2 fill solid，实心
外廓 15.5..27.5/-17.5..-5.5 与正序逐
项相同。南/东舌心、锚圆顶/西舌心精确
0.5，SE/SW/NE 三角对角舌心精确
sqrt(2)-0.5，块心/锚心精确 −2，整体
包围盒 -5..27.5/-17.5..5，十元素 type
序逐项断言；fill none 九元素腔心舌
2.0，宽描边 4 南舌外移精确 0.5、原舌
心精确 −0.5，零宽 solid 二元素仍成块
南舌 1.5、块心 −2；旋转 90° 块随转至
NE，北/东舌精确 0.5、块心精确 −2、包
围盒 -5..17.5/-5..27.5。文件解析点列
轮换二位同 mm 几何零 unknown，十元素
并补南/东舌与文件分支包围盒精确断言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps(
sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 265→266 /
check4 132 / kicad 407→409，总函数
1136→1139，coverage audit 72 真跑。结
案门：提交版树 `git archive fd4e7ec`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 5. ABL 提案

KiCad footprint model 路径段首佉卢文
形态（佉卢文标识符式段首，段首合并账
口径）完整性披露 + 板框标注 dimension
内 gr_text effects 重复 font 节点内部
完整性披露 + check3 anchor circle 与
gr_rect SE 偏移舌形 gap 精确 pin，三
面实质复核。
