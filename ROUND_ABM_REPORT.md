# Round ABM 报告（queue H step 344）

基线 `cab62e4`，代码+测试+README 提交
`be49c6f`（4 文件 +578/−2），本报告为末
提交。提交版树为 `git archive be49c6f`。

## 1. footprint model 路径段首婆罗米文形态

合成探针复核结论：段首婆罗米文本身无
静默洞，本轮为 sound pin 锁定。段首婆
罗米文（字母 Lo U+11003..U+11037/
U+11071..U+11072/U+11075、组合记号
Mc U+11000/U+11002 与 Mn U+11001/
U+11038..U+11046/U+11070/
U+11073..U+11074/U+1107F、标点 Po
U+11047..U+1104D、数字记号 No
U+11052..U+11065、十进制数字 Nd
U+11066..U+1106F，块内未分配
U+1104E..U+11051/U+11076..U+1107E）
字母/数字/标点为标识符字面形态合法零
计（四码点词 U+11013 U+11024 U+1102E
U+11013 基名、内部段、单字基名、末字
母、数字记号与十进制数字段首、标点段
首/词尾、组合记号词内、保留名邻接、
变量段后）；不设段首字符账、不与段首
合并账双计（口径同 YZ..ABL），段首连
字符/竖线/裸 $ 各入本账一不因婆罗米文
漂移，本族组合记号 Mc U+11000/U+11002
与 Mn U+11001/U+11038/U+11046/
U+11070/U+1107F 及通用组合记号
U+0301 段首照孤儿账计一，块内未分配
码点 U+1104E/U+11076（Cn）照未分配账
计一，ZWJ/ZWNJ 照 Cf 账计一，全角空
格 U+3000 与 NBSP 照空白账计一。基名
无扩展名账计一、尾随空格/首空格/尾随
点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点
段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照，四码点词
照计一），重复 model 逐个判。只入披露
账、非 finding。无判定改动（仅口径注
释），既有期望无更新。README 账目枚举
补段首婆罗米文口径，测试计数行同步更
新。

## 2. dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABJ 同面强化：
六节点重复/空好交替八节点/五裸原子邻
接/五仅 bogus/四双畸形组合/数值+引号
+bogus 三畸形交互）。aligned 单挂 left
top mirror 零计；六节点重复共五，空+好
四组与好+空四组共十一，五裸原子与好
节点邻接共五（两序同）；五仅 bogus 共
九，四双畸形组合共七，数值+引号+bogus
共四。justify 四重复与 hide 双畸形交互
共六，缺 hide 四/五重复共四/五，缺
font 五重复共五。leader/center/radial
单基线一/二/二上同口径（六节点重复、
空好交替、五仅 bogus、五裸原子逐项
计）。非 Edge.Cuts 重复零计（板框层门
控）。gr_text/fp_text 直挂重复逐个计
一，property 重复入 footprint 账一。无
判定改动。

## 3. anchor circle 与 gr_arc SE 精确 pin

几何精确 pin（ABI 同几何旋转 90° 强化
面，文件分支同 mm 几何）：锚圆短边半径
5 + SE 偏移四分之一弧 center (30,-20)
r10 描边宽 2 逆序起终点，二十元素（锚
圆+两端帽+十七 Polygon），西/南端帽
舌、对角外壁舌、锚圆四舌与对角舌精确
0.5，圆心/扇区内 −2，包围盒
-5..31/-31..5；fill none 十九元素圆心
舌约 6.99，宽描边西舌外移，零宽二元素
南舌 1.5；旋转 90° 弧转 NE 象限，南/东
端帽舌与对角外壁舌 0.5，圆心转 (20,30)
舌 −2，包围盒 -5..31/-5..31；文件解析
逆序同 mm 几何零 unknown 二十元素。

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
check1 51 / check2 69 / check3 267→268 /
check4 132 / kicad 412→414，总函数
1143→1146，coverage audit 72 真跑。结
案门：提交版树 `git archive be49c6f`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 5. ABN 提案

KiCad footprint model 路径段首悉昙文形
态（悉昙文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 内
gr_text effects 重复 hide 节点内部完整
性披露 + check3 anchor circle 与
gr_circle SE 偏移舌形 gap 精确 pin，三
面实质复核。
