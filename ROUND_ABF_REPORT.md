# Round ABF 报告（queue H step 337）

基线 `4e380db`，代码+测试+README 提交
`9c81129`（4 文件 +493/−2），本报告为末
提交。提交版树为 `git archive 9c81129`。

## 1. footprint model 路径段首古波斯楔形文形态

合成探针复核结论：段首古波斯楔形文本
身无静默洞，本轮为 sound pin 锁定。段
首古波斯楔形文（字母 Lo
U+103A0..U+103C3 与
U+103C8..U+103CF、词分隔符 Po
U+103D0、数字 Nl U+103D1..U+103D5，
无本族组合记号，块内未分配
U+103C4..U+103C7 与
U+103D6..U+103DF）为标识符字面形态
合法零计（四码点词 U+103A0 U+103A1
U+103AA U+103A0 基名、内部段、单字基
名、末字母、词分隔符段首/词尾、数字
段首、词尾数字、保留名邻接、变量段
后）；不设段首字符账、不与段首合并账
双计（口径同 YZ..ABE），段首连字符/
竖线/裸 $ 各入本账一不因古波斯楔形文
漂移，通用组合记号 U+0301 段首照孤儿
账计一，块内未分配码点 U+103C4 与
U+103DF（Cn）照未分配账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无
扩展名账计一、尾随空格/首空格/尾随
点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部
点段/上跳/8.3 别名逐项叠加（8.3 前
缀恰六字计一、七字合法零计对照，四码
点词照计一），重复 model 逐个判。只入
披露账、非 finding。无判定改动（仅口
径注释），既有期望无更新。README 账目
枚举补段首古波斯楔形文口径，测试计数
行同步更新。

## 2. dimension 内 gr_text effects 重复 font

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABC 同面强化：
四节点重复/空好交替四节点/双裸原子邻
接/三仅 face/justify 与 hide 双畸形交
互）。aligned 四节点重复共三，空+好+
空+好与好+空+好+空共五，双裸原子与好
节点邻接共二（两序同）；三仅 face 共
二十，好+数值共九，引号+好共九。font
双重复与 justify/hide 双畸形交互共三，
缺 justify+hide 双重复共三，三重复缺
hide/justify 共三。leader/center/
radial 单基线一/二/二上同口径（四节
点重复、空好交替逐项计）。非
Edge.Cuts 的 dimension 内 gr_text 重
复 font 零计（板框层门控）。gr_text/
fp_text 直挂重复逐个计一，property 重
复入 footprint 账一。无判定改动，pin
防仲裁判定漂移。既有期望无更新。

## 3. anchor circle 与 gr_poly SE 精确 pin

几何精确 pin（ABA 同面点列轮换一位归
一+旋转 180° 强化面，文件分支同 mm
几何）：锚圆短边半径 5 + SE 偏移方块
四点轮换一位描边宽 2 fill solid。实心
外廓 15.5..27.5/-17.5..-5.5 与正序逐
项相同，南/东舌心与锚圆顶/西舌心精确
0.5，SE/SW/NE 三角对角舌心精确
sqrt(2)-0.5，块心与锚心实心精确 -2；
fill none 九元素腔心舌 2.0 对照；宽描
边 4 南舌外移精确 0.5、原舌心精确
-0.5，零宽 solid 二元素仍成块南舌
1.5、块心 -2，旋转 180° 块随转至 NW
（西/北舌 0.5、块心 -2、包围盒
-27.5..5/-5..17.5）。整体包围盒
-5..27.5/-17.5..5 与元素 type 序十元
素逐项断言。文件解析点列轮换一位零
unknown、精确十元素并补包围盒与南/东
舌几何断言。

## 4. 零案例对账与测试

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
check3 260→261 / check4 132 /
kicad 396→398，总函数 1120→1123，
coverage audit 72 真跑。结案门：提
交版树 `git archive 9c81129` 解包 52
字符等长路径复跑全套全 rc=0（首跑
47 字符致 report_html 假 FAIL，已等
长重跑全绿），验证树已清理。

## 5. ABG 提案

KiCad footprint model 路径段首乌加里
特文形态（乌加里特文标识符式段首，段
首合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复
justify 节点内部完整性披露 + check3
anchor circle 与 gr_line SE 偏移舌形
gap 精确 pin，三面实质复核。
