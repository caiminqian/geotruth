# Round AAX 报告（queue H step 329）

基线 `12ce6bc`，代码+测试+README 提交
`a439e2c`（4 文件 +529/−2），本报告为
末提交。提交版树为 `git archive a439e2c`。

## 1. footprint model 路径段首古北阿拉伯文形态

合成探针复核结论：段首古北阿拉伯文
本身无静默洞，本轮为 sound pin 锁定。
段首古北阿拉伯文（字母
U+10A80..U+10A9C、数字 No
U+10A9D..U+10A9F，无本族组合记号、
块内无未分配码点）为标识符字面形态
合法零计（四码点词 U+10A80 U+10A81
U+10A8B U+10A80 基名、内部段、单字
基名、末字母、数字段首、保留名邻接、
变量段后）；不设段首字符账、不与段首
合并账双计（口径同 YZ..AAW），段首
连字符/竖线/裸 $ 各入本账一不因古北
阿拉伯文漂移，通用组合记号 U+0301
段首照孤儿账计一，块外未分配码点
U+10AA0（Cn）照未分配账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无
扩展名账计一、尾随空格/首空格/尾随
点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部
点段/上跳/8.3 别名逐项叠加（8.3 前
缀恰六字计一、七字合法零计对照，四
码点词照计一），重复 model 逐个判。
只入披露账、非 finding。无代码改动
（仅口径注释），既有期望无更新。
README 账目枚举补段首古北阿拉伯文口
径，测试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。aligned 单挂
（justify left/mirror/left top）零计
条数一，重复同值/异值逐个计一、三节
点共二；缺失一、裸 justify 原子未知
+缺失共二，裸原子与好节点邻接只计未
知一（好节点救必备性），空节点一、重
复空共三、好+空/空+好共二。重复节点
内部畸形逐个判：bogus/多余 token/
嵌套/数值/双向 token 单挂一、重复另
计一共二（bogus 首同）。未知子节点计
一。leader/center/radial 单基线一/
二/二上同口径（重复另计一、缺失另计
一）。非 Edge.Cuts 的 dimension 内
gr_text 重复 justify 零计（板框层门
控）。gr_text/fp_text（Edge.Cuts）
直挂重复逐个计一，property 重复入
footprint 账一。无判定改动，pin 防
仲裁判定漂移。既有期望无更新。

## 3. anchor circle 与 gr_rect SE 精确 pin

几何精确 pin（AAS 同几何正对角起终
点+旋转 90° 强化面，文件分支同 mm
几何）：锚圆短边半径 5 + SE 偏移矩
start (16.5,-16.5) end (26.5,-6.5)
正对角、描边宽 2 fill solid，归一后
实心外廓与 AAS 另一对角逐项相同
15.5..27.5/-17.5..-5.5。舌探针半径
2：南/东/北/西四舌与锚圆顶/对角舌
精确 0.5，SE 角外判别探针
(29.5,-19.5) 精确 3√2-3，块心与锚
心实心精确 -2；fill none 九元素腔心
舌 2.0，宽描边 4 南舌外移、原舌精确
-0.5，零宽 solid 仍成二元素南舌
1.5，旋转 90° 块随转至 NE 四舌精确
0.5、块心 -2、包围盒
5.5..17.5/15.5..27.5。元素 type
序/锚圆/包围盒逐项断言，文件解析正
对角 start/end 同 mm 几何（size
0.762x0.254、起终点与描边宽
0.0508）零 unknown 二元素 type 序与
锚圆半径/包围盒/南东舌精确断言。

## 4. 残留处置

无。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化
（CLI 直调 demo fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2
1158 B、check3 304 B、check4
6167 B，四文件 sha256 改前改后相
同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0
（先 `rm -rf /tmp/gtverify`，TMPDIR
指定）：check1 51 / check2 69 /
check3 252→253 / check4 132 /
kicad 370→372，总函数 1086→1089，
coverage audit 72 真跑。结案门：提
交版树 `git archive a439e2c` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. AAY 提案

KiCad footprint model 路径段首古南阿
拉伯文形态（古南阿拉伯文标识符式段
首，段首合并账口径）完整性披露 + 板
框标注 dimension 内 gr_text effects
重复 hide 节点内部完整性披露 +
check3 anchor circle 与 gr_arc SE
偏移舌形 gap 精确 pin，三面实质复
核。
