# Round ABJ 报告（queue H step 341）

基线 `53e6fee`，代码+测试+README 提交
`03eb3de`（4 文件 +507/−2），本报告为末
提交。提交版树为 `git archive 03eb3de`。

## 1. footprint model 路径段首卡里亚文形态

合成探针复核结论：段首卡里亚文本身无
静默洞，本轮为 sound pin 锁定。段首卡
里亚文（字母 Lo U+102A0..U+102D0，无
本族标点/数字/组合记号，块内未分配
U+102D1..U+102DF）为标识符字面形态
合法零计（四码点词
U+102A0 U+102A1 U+102AA U+102A0 基
名、内部段、单字基名、末字母、保留名
邻接、变量段后）；不设段首字符账、不
与段首合并账双计（口径同 YZ..ABI），
段首连字符/竖线/裸 $ 各入本账一不因
卡里亚文漂移，通用组合记号 U+0301 段
首照孤儿账计一，块内未分配码点
U+102D1/U+102D2/U+102DF（Cn）照未分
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
补段首卡里亚文口径，测试计数行同步更
新。

## 2. dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABG 同面强化：
五节点重复/空好交替六节点/四裸原子邻
接/四仅 bogus/数值+引号双畸形交互）。
aligned 单挂 right bottom mirror 零计；
五节点重复共四，空+好三组与好+空三
组共八，四裸原子与好节点邻接共四（两
序同）；四仅 bogus 共七，三双畸形组合
共五，数值+引号共二。justify 三重复与
hide 双畸形交互共五，缺 hide 三/四重
复共三/四，缺 font 四重复共四。
leader/center/radial 单基线一/二/二上
同口径（五节点重复、空好交替、四仅
bogus、四裸原子逐项计）。非 Edge.Cuts
重复零计（板框层门控）。gr_text/fp_text
直挂重复逐个计一，property 重复入
footprint 账一。无判定改动。

## 3. anchor circle 与 gr_circle SE 精确 pin

几何精确 pin（ABE 同几何终点西北对角
半径方向归一+旋转 90° 强化面）：锚圆
短边半径 5 + SE 偏移圆盘 center
(21.5,-11.5) r5 描边宽 2 fill solid，
实心外缘 r6。南/东/北/西四舌心、锚圆
顶/西舌心、对角舌心精确 0.5，盘心/锚
心精确 −2，包围盒锚圆 -5..5/-5..5、
盘 15.5..27.5/-17.5..-5.5；fill none
环心舌 2.0，宽描边 4 南舌外移精确
0.5、原舌心精确 −0.5，零宽 solid 仍
成盘 r5 南舌 1.5、盘心 −2；旋转 90°
盘随转至 NE center (11.5,21.5)，四舌
精确 0.5、盘心精确 −2、包围盒
5.5..17.5/15.5..27.5。文件解析终点西
北对角同 mm 几何零 unknown，二元素
type 序与锚圆半径/包围盒/南东舌精确
断言（对角终点十位小数截断，文件分支
容差 1e-6）。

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
check1 51 / check2 69 / check3 264→265 /
check4 132 / kicad 405→407，总函数
1133→1136，coverage audit 72 真跑。结
案门：提交版树 `git archive 03eb3de`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 5. ABK 提案

KiCad footprint model 路径段首腓尼基文
形态（腓尼基文标识符式段首，段首合并
账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 hide
节点内部完整性披露 + check3 anchor
circle 与 gr_poly SE 偏移舌形 gap 精确
pin，三面实质复核。
