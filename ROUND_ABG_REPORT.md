# Round ABG 报告（queue H step 338）

基线 `d60e544`，代码+测试+README 提交
`8ccd542`（4 文件 +522/−2），本报告为末
提交。提交版树为 `git archive 8ccd542`。

## 1. footprint model 路径段首乌加里特文形态

合成探针复核结论：段首乌加里特文本
身无静默洞，本轮为 sound pin 锁定。段
首乌加里特文（字母 Lo
U+10380..U+1039D、词分隔符 Po
U+1039F，无本族数字/组合记号，块内未
分配 U+1039E）为标识符字面形态合法零
计（四码点词 U+10380 U+10381 U+1038A
U+10380 基名、内部段、单字基名、末字
母、词分隔符段首/词尾、保留名邻接、
变量段后）；不设段首字符账、不与段首
合并账双计（口径同 YZ..ABF），段首连
字符/竖线/裸 $ 各入本账一不因乌加里
特文漂移，通用组合记号 U+0301 段首照
孤儿账计一，块内未分配码点 U+1039E
（Cn）照未分配账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空
白账计一。基名无扩展名账计一、尾随空
格/首空格/尾随点照计一，与绝对/UNC/
盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠
加（8.3 前缀恰六字计一、七字合法零计
对照，四码点词照计一），重复 model 逐
个判。只入披露账、非 finding。无判定
改动（仅口径注释），既有期望无更新。
README 账目枚举补段首乌加里特文口径，
测试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABD 同面强化：
四节点重复/空好交替四节点/三裸原子邻
接/三仅 bogus/hide 双畸形交互）。
aligned 单挂 left top mirror 零计；四
节点重复共三，空+好+空+好与好+空+好
+空共五，三裸原子与好节点邻接共三
（两序同）；三仅 bogus 共五，双畸形组
合 (mirror mirror)+(top bottom) 共
三。justify 双重复与 hide 双畸形交互
共四，缺 hide 双/三重复共二/三，缺
font 三重复共三。leader/center/
radial 单基线一/二/二上同口径（四节
点重复、空好交替、三仅 bogus、三裸原
子逐项计）。非 Edge.Cuts 的 dimension
内 gr_text 重复 justify 零计（板框层门
控）。gr_text/fp_text 直挂重复逐个计
一，property 重复入 footprint 账一。
无判定改动，pin 防仲裁判定漂移。既有
期望无更新。

## 3. anchor circle 与 gr_line SE 精确 pin

几何精确 pin（ABB 同面斜线旋转 180°
强化面，文件分支同 mm 几何）：锚圆短
边半径 5 + SE 对角线段
(12.5,-25)-(22.5,-15) 描边宽 2。矩外
廓 x12.5−√2/2..22.5+√2/2/y−25−√2/2..
−15+√2/2，两端帽 r1 序随起终点、逆
序互换外廓不变；线 SE 侧/NW 侧/两端
帽对角舌与锚圆顶/左舌精确 0.5，线心
与锚心精确 −2；宽描边 4 两侧外移舌
0.5、原端帽舌精确 −0.5，零宽只剩锚
圆锚顶舌 0.5；旋转 180° 线转至 NW，
端帽心 (−12.5,25)/(−22.5,15)、矩外廓
x−22.5−√2/2..−12.5+√2/2/y15−√2/2..
25+√2/2，两侧与端帽对角舌及锚圆底/
右舌精确 0.5、线心 −2，逆序+旋转端
帽序互换外廓不变。元素 type 序四元素
逐项断言。文件解析斜线 start/end 同
mm 几何零 unknown，精确四元素并补端
帽心半径与 SE/NW 侧舌几何断言。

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
check3 261→262 / check4 132 /
kicad 398→400，总函数 1123→1126，
coverage audit 72 真跑。结案门：提
交版树 `git archive 8ccd542` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 5. ABH 提案

KiCad footprint model 路径段首吕基亚
文形态（吕基亚文标识符式段首，段首合
并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复
hide 节点内部完整性披露 + check3
anchor circle 与 gr_rect SE 偏移舌形
gap 精确 pin，三面实质复核。
