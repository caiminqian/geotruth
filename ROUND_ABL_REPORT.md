# Round ABL 报告（queue H step 343）

基线 `50fd1a6`，代码+测试+README 提交
`2ccb06f`（4 文件 +483/−2），残留提交
`e2e1ff0`（4 文件 +45/−2），本报告为末
提交。提交版树为 `git archive e2e1ff0`。

## 1. footprint model 路径段首佉卢文形态

合成探针复核结论：段首佉卢文本身无
静默洞，本轮为 sound pin 锁定。段首佉
卢文（字母 Lo、组合记号 Mn、数字记号
No U+10A40..U+10A48、标点 Po
U+10A50..U+10A58，块内未分配多段）
字母/数字/标点为标识符字面形态合法零
计（四码点词 U+10A10 U+10A13
U+10A1F U+10A10 基名、内部段、单字
基名、末字母、数字记号段首、标点段
首/词尾、组合记号词内、保留名邻接、
变量段后）；不设段首字符账、不与段首
合并账双计（口径同 YZ..ABK），段首连
字符/竖线/裸 $ 各入本账一不因佉卢文
漂移，本族组合记号 U+10A01/U+10A3F
与通用组合记号 U+0301 段首照孤儿账计
一，块内未分配码点 U+10A04/U+10A59
（Cn）照未分配账计一，ZWJ/ZWNJ 照
Cf 账计一，全角空格 U+3000 与 NBSP
照空白账计一。基名无扩展名账计一、尾
随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/
空段/扩展名/内部点段/上跳/8.3 别名逐
项叠加（8.3 前缀恰六字计一、七字合法
零计对照，四码点词照计一），重复
model 逐个判。只入披露账、非
finding。无判定改动（仅口径注释），既
有期望无更新。README 账目枚举补段首佉
卢文口径，测试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 font

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABI 同面强化：
六节点重复/空好交替八节点/五裸原子邻
接/四仅 face/数值+引号+bogus 三畸形
交互）。aligned 六节点重复共五，空+好
四组与好+空四组共十一，五裸原子与好
节点邻接共五（两序同）；四仅 face 共
二十七，好+数值+引号+bogus 共二十
七。font 四重复与 justify/hide 双畸形
交互共五，四重复缺尾共五。
leader/center/radial 单基线一/二/二上
同口径（六节点重复、空好交替、四仅
face 逐项计）。非 Edge.Cuts 重复零计
（板框层门控）。gr_text/fp_text 直挂
重复逐个计一，property 重复入
footprint 账一。无判定改动。

## 3. anchor circle 与 gr_rect SE 精确 pin

几何精确 pin（ABH 同几何另一对角起终
点+旋转 270° 强化面，文件分支同 mm
几何）：锚圆短边半径 5 + SE 偏移矩
start (26.5,-16.5) end (16.5,-6.5)
另一对角、描边宽 2 fill solid，实心外
廓 15.5..27.5/-17.5..-5.5 与 ABH 正
对角逐项相同。南/东/北/西四舌与锚圆
顶/对角舌精确 0.5，SE 角外判别探针
(29.5,-19.5) 精确 3√2-3，块心/锚心
精确 −2；fill none 九元素腔心舌
2.0，宽描边 4 南舌外移、原舌精确
−0.5，零宽 solid 二元素南舌 1.5；旋
转 270° 块随转至 SW，南/西/北/东舌
精确 0.5、块心 −2、SW 角外探针精确
3√2-3、包围盒 -17.5..-5.5/
-27.5..-15.5。文件解析另一对角同 mm
几何零 unknown，二元素 type 序与锚圆
半径/包围盒/南东舌精确断言。

## 4. 残留处置（ABH-ABK 网页批）

Step 5：裸根节点 (gr_arc)/(gr_rect)/
(gr_circle)/(gr_poly)/(gr_text_box)
探针证实此前零信号真洞，现逐个入
board_edge_unknown 账一，与既有裸
(gr_line)/(gr_text)/(dimension) 同账
叠加共八，(zone) 仍入 zone 账。
玻尔：XP 测试西端帽舌 (-33.5,30) 断
言为 ABI 无说明删除，实测 gap 0.5 成
立，已恢复并注明；ABJ 文件分支补锚圆
type 序/center (0,0)/radius 5 断言。

## 5. 零案例对账与测试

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
check1 51 / check2 69 / check3 266→267 /
check4 132 / kicad 409→412，总函数
1139→1143，coverage audit 72 真跑。结
案门：提交版树 `git archive e2e1ff0`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. ABM 提案

KiCad footprint model 路径段首婆罗米文
形态（婆罗米文标识符式段首，段首合并
账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复
justify 节点内部完整性披露 + check3
anchor circle 与 gr_arc SE 偏移舌形
gap 精确 pin，三面实质复核。
