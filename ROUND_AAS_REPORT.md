# Round AAS 报告（queue H step 324）

基线 `4c9c823`，代码+测试+README 提交
`ac46670`（4 文件 +654/−2），本报告为末
提交。提交版树为 `git archive ac46670`。

## 1. footprint model 路径段首曼达文形态

合成探针复核结论：段首曼达文本身无静默
洞，本轮为 sound pin 锁定。段首曼达文
（字母 U+0840..U+0858，无本族数字）为标
识符字面形态合法零计（四码点词 U+0840
U+0841 U+084B U+0840 基名、内部段、单
字基名、保留名邻接、变量段后），记号后
置合法；不设段首字符账、不与段首合并账
双计（口径同 YZ..AAR），段首连字符/竖
线/裸 $ 各入本账一不因曼达文漂移，曼达
文组合记号（Mn U+0859 affrication/
U+085A vocalization/U+085B
gemination）段首照孤儿账计一，未分配码
点 U+085C/U+085D/U+085F（Cn）段首照未
分配账计一，段首标点 U+085E（Po）合法
零计，ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无扩展
名账计一、尾随空格/首空格/尾随点照计
一，与绝对/UNC/盘符/scheme/%VAR%/
glob/保留名/空段/扩展名/内部点段/上跳/
8.3 别名逐项叠加（8.3 前缀恰六字计一、
七字合法零计对照，四码点词照计一），重
复 model 逐个判。只入披露账、非
finding。README 账目枚举补段首曼达文口
径，测试计数行同步更新（见 §5）。

## 2. 板框标注 dimension 内 gr_text 重复 render_cache

合成探针复核结论：现行口径无静默洞，本
轮为 sound pin 锁定。aligned 单挂零计条
数一，重复同值/异值逐个计一、三节点共
二；缺失一、裸 render_cache 原子未知+
缺失共二，空节点二（文本/角度两槽缺
失），重复空共五、首空共三不救。重复节
点内部畸形逐个判：重复/首 bogus 角度各
另计一共二，多余 token 单挂一、重复共
二，嵌套文本一；数值/空串文本与
90/-90/360/361 角度合法零计。
leader/center/radial 单基线一/二/二上同
口径（重复另计一、缺失另计一）。非
Edge.Cuts 的 dimension 内 gr_text 重复/
缺失 render_cache 零计（板框层门控，同
AAO..AAR 口径）。gr_text/fp_text 直挂重
复逐个计一，property 重复入 footprint
账二。无判定改动，pin 防仲裁判定漂移。
既有期望无更新。

## 3. check3 anchor circle 与 gr_rect SE 偏移舌

几何精确 pin（AAO 同几何另一对角起终点
+旋转 180° 强化面，文件分支同 mm 几
何）：锚圆短边半径 5 + SE 偏移矩 start
(26.5,-16.5) end (16.5,-6.5) 另一对
角、描边宽 2 fill solid，归一后实心外
廓与 AAO 逐项相同
15.5..27.5/-17.5..-5.5。南/东/北/西四
舌与锚圆顶/对角舌精确 0.5，SE 角外判
别探针 (29.5,-19.5) 精确 3√2-3，块心实
心精确 -2，fill none 九元素腔心舌
2.0，宽描边 4 南舌外移精确 0.5、原舌
心精确 -0.5，零宽 solid 二元素仍成块南
舌 1.5、块心 -2，旋转 180° 块随转至
NW 北/西舌精确 0.5、块心 -2、包围盒
-27.5..-15.5/5.5..17.5。元素 type 序二
元素/锚圆半径/包围盒逐项断言，文件解析
另一对角 start/end 同 mm 几何零
unknown，二元素并补南/东舌与包围盒几何
断言。

## 4. Discovery XD-XE Qwen 残留裁决

Qwen NEEDS_WORK 两项实测均无崩溃、计数
正确，pin 锁定（同提交 `ac46670`）：畸
形焊盘 x drill 矩阵——at+size 双畸形时
圆形/oval/oval+offset drill 均焊盘丢弃
（pads 零、malformed_footprint_pad_count
一），drill 披露账零、oval 计数零不虚
构；裸标量 drill 带未知子节点计一（好
焊盘与双畸形焊盘同），(drill oval) 空
dims 计一（同），(drill) 空/(drill oval
0.8) 单维/oval bogus dims/多余标量
(drill 0.6 0.7) 各计一；at 或 size 单畸
形 oval 焊盘丢弃 oval 计数零；好
oval+offset 计数一且 drill_oval/
drill_offset 双坐标绑定，scan 键与 board
同值、零计不虚构。height/leader_length
深嵌套——(height ((5)))/(height (5)) 各
计一，(height 5 6 (7)) 共二（多余 token
与嵌套逐个计），(height 5 6) 一，引号非
数值一，((0)) 一，深嵌套重复另计一共
二；radial 以 leader_length 节点替换
height 后 ((5))/(5) 各计一，
(leader_length 5 6 (7)) 共二，引号一，
scan 键与 board 同值。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 247→248 / check4 132 /
kicad 354→358，总函数 1065→1070。结案
门：提交版树 `git archive ac46670` 解包
52 字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. AAT 提案

KiCad footprint model 路径段首帝国阿拉米
文形态（帝国阿拉米文标识符式段首，段首
合并账口径）完整性披露 + 板框标注
dimension 内 gr_text 重复 uuid 节点内部
完整性披露 + check3 anchor circle 与
gr_arc SE 偏移舌形 gap 精确 pin，三面实
质复核。
