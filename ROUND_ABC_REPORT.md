# Round ABC 报告（queue H step 334）

基线 `91a3ad3`，代码+测试+README 提交
`9baae32`（4 文件 +487/−2），本报告为
末提交。提交版树为 `git archive
9baae32`。

## 1. footprint model 路径段首铭文帕提亚文形态

合成探针复核结论：段首铭文帕提亚文本
身无静默洞，本轮为 sound pin 锁定。段
首铭文帕提亚文（字母
U+10B40..U+10B55、数字 No
U+10B58..U+10B5F，无本族标点/组合记
号，块内未分配 U+10B56..U+10B57）为
标识符字面形态合法零计（四码点词
U+10B40 U+10B41 U+10B4A U+10B40 基
名、内部段、单字基名、末字母、数字段
首、词尾数字、保留名邻接、变量段
后）；不设段首字符账、不与段首合并账
双计（口径同 YZ..ABB），段首连字符/竖
线/裸 $ 各入本账一不因铭文帕提亚文漂
移，通用组合记号 U+0301 段首照孤儿账
计一，块内未分配码点 U+10B56 与
U+10B57（Cn）照未分配账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无
扩展名账计一、尾随空格/首空格/尾随点
照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点
段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照，四码点词
照计一），重复 model 逐个判。只入披
露账、非 finding。无判定改动（仅口径
注释），既有期望无更新。README 账目枚
举补段首铭文帕提亚文口径，测试计数行
同步更新。

## 2. dimension 内 gr_text effects 重复 font

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（AAZ 同面强化：
三裸原子/好空交替/双畸形重复/justify
与 hide 双重复交互）。aligned 单挂
font 零计、重复逐个计一共一、三节点共
二；缺失一、裸 font 原子未知+缺失共
二、三裸原子共四、裸原子与好节点邻接
只计未知一（好节点救必备性，两序
同）。空节点一、三空共五、好+空+好共
三、空+好+空共四。重复节点内部畸形逐
个判：重复仅 face 双节点缺六槽共十四，
双数值 (font 42)(font 43) 共十七，好+
双引号 (font "X")(font "Y") 共十八。
font 双重复与 hide 双重复、justify 双
重复交互共二；缺 justify/hide 双重复共
二。leader/center/radial 单基线一/
二/二上同口径（重复另计一、双裸原子另
计三）。非 Edge.Cuts 的 dimension 内
gr_text 重复 font 零计（板框层门控）。
gr_text/fp_text 直挂重复逐个计一，
property 重复入 footprint 账一。无判
定改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. anchor circle 与 gr_rect SE 精确 pin

几何精确 pin（AAX 同面另一对角起终点+
旋转 180° 强化面，文件分支同 mm 几
何）：锚圆短边半径 5 + SE 偏移矩
start (26.5,-16.5) end (16.5,-6.5)
另一对角、描边宽 2 fill solid，归一后
实心外廓与 AAX 正对角逐项相同
15.5..27.5/-17.5..-5.5。南/东/北/西
四舌与锚圆顶/对角舌精确 0.5，SE 角外
判别探针 (29.5,-19.5) 精确 3√2-3，块
心与锚心实心精确 -2；fill none 九元素
腔心舌 2.0，宽描边 4 南舌外移、原舌精
确 -0.5，零宽 solid 仍成二元素南舌
1.5；旋转 180° 块随转至 NW 北/西/南/
东舌精确 0.5、NW 角外探针精确
3√2-3、块心 -2、包围盒
-27.5..-15.5/5.5..17.5。元素 type 序
二元素逐项断言。文件解析另一对角
start/end 同 mm 几何零 unknown、二元
素 type 序与锚圆半径/包围盒/南东舌精
确断言。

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
check3 257→258 / check4 132 /
kicad 388→390，总函数 1109→1112，
coverage audit 72 真跑。结案门：提
交版树 `git archive 9baae32` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 5. ABD 提案

KiCad footprint model 路径段首古意大利
文形态（古意大利文标识符式段首，段首
合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复
justify 节点内部完整性披露 + check3
anchor circle 与 gr_arc SE 偏移舌形
gap 精确 pin，三面实质复核。
