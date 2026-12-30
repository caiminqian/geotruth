# Round AAW 报告（queue H step 328）

基线 `a8214cf`，代码+测试+README 提交
`a4961ea`（4 文件 +514/−2），本报告为
末提交。提交版树为 `git archive a4961ea`。

## 1. footprint model 路径段首哈特拉文形态

合成探针复核结论：段首哈特拉文本身无
静默洞，本轮为 sound pin 锁定。段首哈
特拉文（字母 U+108E0..U+108F2 与
U+108F4/U+108F5、数字 No
U+108FB..U+108FF，无本族组合记号）为
标识符字面形态合法零计（四码点词
U+108E0 U+108E1 U+108EB U+108E0 基
名、内部段、单字基名、末字母、数字段
首、保留名邻接、变量段后）；不设段首
字符账、不与段首合并账双计（口径同
YZ..AAV），段首连字符/竖线/裸 $ 各入
本账一不因哈特拉文漂移，通用组合记号
U+0301 段首照孤儿账计一，未分配码点
U+108F3/U+108F6（Cn）照未分配账计
一，ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无
扩展名账计一、尾随空格/首空格/尾随点
照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部
点段/上跳/8.3 别名逐项叠加（8.3 前缀
恰六字计一、七字合法零计对照，四码点
词照计一），重复 model 逐个判。只入
披露账、非 finding。无代码改动（仅口
径注释），既有期望无更新。README 账目
枚举补段首哈特拉文口径，测试计数行同
步更新。

## 2. dimension 内 gr_text 重复 effects

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（AAO 同面强化：
异值重复、裸原子邻接、嵌套/标量重
复）。aligned 单挂零计条数一，重复同
值/异值（justify/hide 不同）逐个计一、
三节点共二；缺失一、裸 effects 原子未
知+缺失共二，裸原子与好节点邻接只计
未知一（好节点救必备性），空节点一
（空不叠加缺 font）、重复空共三、首
空/重复空共二。重复节点内部畸形逐个
判：嵌套 effects 单挂四、重复共五，标
量 (effects 42) 单挂四、重复共五，重
复缺 font/face 畸形/justify 畸形/hide
畸形/多余 token/未知子节点各另计一共
二。leader/center/radial 单基线一/二/
二上同口径（重复另计一）。非
Edge.Cuts 的 dimension 内 gr_text 重复
effects 零计（板框层门控）。
gr_text/fp_text 直挂重复逐个计一，
property 重复入 footprint 账一。无判
定改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. anchor circle 与 gr_line SE 精确 pin

几何精确 pin（AAJ 同几何竖线转置+起终
点逆序+旋转 90° 强化面，文件分支同
mm 几何）：锚圆短边半径 5 + SE 偏移
竖直描边线段 (12.5,-25)-(12.5,-5) 宽
2，矩 x11.5..13.5/y-25..-5、两端帽
r1，端帽序随起终点、逆序互换外廓不
变。线左/线右/下端帽/上端帽/对角舌与
锚圆顶/底/左/右舌精确 0.5，线心与锚
心精确 -2；宽描边 4 外移舌 0.5、原舌
精确 -0.5，零宽只剩锚圆锚顶舌 0.5，
旋转 90° 线转至 NE 北/南舌与两端帽
0.5、线心 -2、包围盒 x5..25/
y11.5..13.5。元素 type 序四元素逐项
断言。文件解析竖线 start/end 同 mm
几何零 unknown，四元素并补南/东舌与
文件分支矩外廓精确断言。

## 4. 残留处置

无。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3
251→252 / check4 132 / kicad
368→370，总函数 1083→1086，coverage
audit 72 真跑。结案门：提交版树
`git archive a4961ea` 解包 52 字符等长
路径复跑全套全 rc=0，验证树已清理。

## 6. AAX 提案

KiCad footprint model 路径段首古北阿拉
伯文形态（古北阿拉伯文标识符式段首，
段首合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复
justify 节点内部完整性披露 + check3
anchor circle 与 gr_rect SE 偏移舌形
gap 精确 pin，三面实质复核。
