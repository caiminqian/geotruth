# Round ABH 报告（queue H step 339）

基线 `1d84a99`，代码+测试+README 提交
`2687778`（4 文件 +505/−2），残留
`d15c87d`、`359df9c`、`ed29984`，本报告
为末提交。提交版树为 `git archive
ed29984`。

## 1. footprint model 路径段首吕基亚文形态

合成探针复核结论：段首吕基亚文本身无
静默洞，本轮为 sound pin 锁定。段首吕
基亚文（字母 Lo U+10280..U+1029C，无
本族标点/数字/组合记号，块内未分配
U+1029D..U+1029F）为标识符字面形态合
法零计（四码点词 U+10280 U+10281
U+1028A U+10280 基名、内部段、单字基
名、末字母、保留名邻接、变量段后）；
不设段首字符账、不与段首合并账双计
（口径同 YZ..ABG），段首连字符/竖线/
裸 $ 各入本账一不因吕基亚文漂移，通用
组合记号 U+0301 段首照孤儿账计一，块
内未分配码点 U+1029D/U+1029E/U+1029F
（Cn）照未分配账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空
白账计一。基名无扩展名账计一、尾随空
格/首空格/尾随点照计一，与绝对/UNC/
盘符/scheme/%VAR%/glob/保留名/空段/扩
展名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字计一、七字合法零计对
照，四码点词照计一），重复 model 逐个
判。只入披露账、非 finding。无判定改
动（仅口径注释），既有期望无更新。
README 账目枚举补段首吕基亚文口径，测
试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABE 同面强化：
五节点重复/空好交替四节点/四裸原子邻
接/三仅 bogus/多余 token 三节点叠加/
justify 双畸形交互）。aligned 单挂引号
"yes" 零计；五节点重复共四，空+好+空
+好与好+空+好+空共三，四裸原子与好节
点邻接只计未知四（两序同）；三仅
bogus 共五，多余 token 逐个计（no
extra/yes extra/no extra extra 三节点
共六）；justify 双畸形与 hide 三重复共
五，缺 justify/font 三重复共三。
leader/center/radial 单基线一/二/二上
同口径（五节点重复、空好交替、三仅
bogus、四裸原子逐项计）。非 Edge.Cuts
重复零计（板框层门控）。gr_text/
fp_text 直挂重复逐个计一，property 重
复入 footprint 账一。无判定改动。

## 3. anchor circle 与 gr_rect SE 精确 pin

几何精确 pin（ABC 同几何正对角起终点+
旋转 90° 强化面）：锚圆短边半径 5 + SE
偏移矩 start (16.5,-16.5) end
(26.5,-6.5) 正对角、描边宽 2 fill
solid，实心外廓 15.5..27.5/
-17.5..-5.5 与 ABC 另一对角逐项相同。
南/东/北/西四舌与锚圆顶/对角舌精确
0.5，SE 角外探针 (29.5,-19.5) 精确
3√2−3，块心与锚心精确 −2；fill none
九元素腔心舌 2.0，宽描边 4 南舌外移、
原舌精确 −0.5，零宽 solid 二元素南舌
1.5；旋转 90° 块随转至 NE，北/东/南/
西舌精确 0.5、块心 −2、NE 角外探针精
确 3√2−3、包围盒 5.5..17.5/
15.5..27.5。文件解析正对角 start/end
同 mm 几何零 unknown，二元素 type 序与
锚圆半径/包围盒/南东舌精确断言。

## 4. 残留处置

ABD-ABG 网页批 DeepSeek/Step 5、WR-WT
批 Qwen 迟到、ABD-ABG 网页批 Qwen 残留
实测裁决：pad primitive 直挂
(width 0.1) 与无 width stroke 并存共
二、直挂 width 不洗白（单独无 width
stroke 亦共二），直挂 width 与好
stroke 并存只计并存一，空/畸形直挂
width 共三，pin；component_classes 引
号数字类名 "42" 直挂/嵌套与数字首槽
(42)/(42 "power")/("power") 逐个计
一，合法 "power" 两形态零计，pin；
(clearance bogus) 入
footprint_clearance_unknown 账一且
scan 披露，合法 clearance 绑定计数入
scan，合法残留行补 pads 存活断言；
**裸根节点真洞已修**——(gr_line)/
(gr_text)/(dimension)/(zone) 此前被
len>=2 门整段跳过零信号，现前三入
board_edge_unknown 账一、zone 入
zone_unknown_net_layer 账一，scan 披露
逐项断言；(layer "Edge.Cuts" 123) 多余
token 只计一不双计，pin；Edge.Cuts
gr_line 无 width 声明计一（带 width 基
线一、无 width 共二、stroke 无 width 同
二，段表照入一），非 Edge.Cuts 零计，
pin；arc 包围盒注释 −5..41 更正为
−5..31（与断言一致）。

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
check1 51 / check2 69 / check3 262→263 /
check4 132 / kicad 400→403，总函数
1126→1130，coverage audit 72 真跑。结
案门：提交版树 `git archive ed29984`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 6. ABI 提案

KiCad footprint model 路径段首吕底亚文
形态（吕底亚文标识符式段首，段首合并
账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 font
节点内部完整性披露 + check3 anchor
circle 与 gr_arc SE 偏移舌形 gap 精确
pin，三面实质复核。
