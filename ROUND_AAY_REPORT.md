# Round AAY 报告（queue H step 330）

基线 `4585e96`，代码+测试+README 提交
`7a836e9`（4 文件 +675/−2），本报告为
末提交。提交版树为 `git archive 7a836e9`。

## 1. footprint model 路径段首古南阿拉伯文形态

合成探针复核结论：段首古南阿拉伯文
本身无静默洞，本轮为 sound pin 锁定。
段首古南阿拉伯文（字母
U+10A60..U+10A7C、数字 No
U+10A7D..U+10A7E、数字指示符 Po
U+10A7F，无本族组合记号、块内无未分
配码点）为标识符字面形态合法零计（四
码点词 U+10A60 U+10A61 U+10A6B
U+10A60 基名、内部段、单字基名、末字
母、数字/指示符段首、保留名邻接、变
量段后）；不设段首字符账、不与段首合
并账双计（口径同 YZ..AAX），段首连字
符/竖线/裸 $ 各入本账一不因古南阿拉
伯文漂移，通用组合记号 U+0301 段首
照孤儿账计一，块外未分配码点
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
README 账目枚举补段首古南阿拉伯文口
径，测试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（AAR 同面强化：
裸原子邻接/空节点重复/数值与引号值/
未知子节点）。aligned 单挂 hide
yes/no/裸声明/引号 "no" 零计条数一，
重复同值/异值/空+空/空+好/好+空逐个
计一；裸 hide 原子与好节点邻接只计未
知一（好节点救必备性，两序同）。重复
节点内部畸形逐个判：数值 42 单挂一、
重复另计一共二，嵌套 (hide (hide no))
单挂一、重复共二，多余 token 后再重
复三节点共三，未知子节点计一。仅
hide 缺 justify 重复共二。
leader/center/radial 单基线一/二/二上
同口径（空重复另计一、数值另计一、缺
失另计一）。非 Edge.Cuts 的 dimension
内 gr_text 重复空 hide 零计（板框层门
控）。gr_text/fp_text 直挂重复空 hide
逐个计一，property 重复空 hide 入
footprint 账一。无判定改动，pin 防仲
裁判定漂移。既有期望无更新。

## 3. anchor circle 与 gr_arc SE 精确 pin

几何精确 pin（AAP 同几何正序起终点+
旋转 180° 强化面，文件分支同 mm 几
何）：锚圆短边半径 5 + SE 偏移四分之
一弧 center (30,-20) r10 描边宽 2，实
心扇区在圆心 SW 象限，正序 start
(20,-20) mid 对角 end (30,-30)。内存
元素精确二十（锚圆 Circle + 两端帽
Circle + 扇区十七 Polygon，扇区填腔
多边形十八点），西/南端帽舌心、对角
外壁舌心、锚圆顶/西/东/底舌心精确
0.5，锚圆对角舌心精确 0.5 为 circle
判别探针，圆心/扇区内舌精确 -2，包围
盒 -5..31/-31..5；fill none 精确十九
元素、圆心舌距弧带内缘约 6.99 区间对
照；宽描边 4 西舌外移精确二十元素、
零宽 solid 二元素，旋转 180° 精确二
十元素、弧随转至 NW 东/北端帽舌与
西/南外壁舌精确 0.5、圆心转
(-30,20) 舌精确 -2、包围盒
-31..5/-5..31。元素 type 序/端帽/锚
圆逐项断言，文件解析正序 start/end 同
mm 几何（size 0.762x0.254、弧三点与
描边宽 0.0508）零 unknown、精确二十
元素并补包围盒与端帽/舌几何断言。

## 4. 残留处置

Discovery WX-WY 批 DeepSeek PASS 附带
风险 + Qwen NEEDS_WORK，实测均 sound，
pin 锁定：(zone_connect nan)/(zone_connect
inf) 经 _signed_mm isfinite 拒非有限，
footprint/pad 两处 nan/inf/-inf/1e999/
NaN/Infinity 逐个计一不崩溃、焊盘照
绑，重复 nan 共二；(zone_connect (1))/
(zone_connect True) 列表/布尔槽两处逐
个计一；gr_rect/gr_line start 多余
token 逐个计同板框账、几何照绑，缺槽
计一无段；gr_curve xy 数口径现状恰四
只计几何不猜一，三/五/六/七/八另计
pts 必备性一共二（非四即畸形，不按超
出个数逐个计）。无代码改动。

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
check3 253→254 / check4 132 /
kicad 372→376，总函数 1089→1094，
coverage audit 72 真跑。结案门：提
交版树 `git archive 7a836e9` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. AAZ 提案

KiCad footprint model 路径段首摩尼文形
态（摩尼文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension
内 gr_text effects 重复 font 节点内部
完整性披露 + check3 anchor circle 与
gr_circle SE 偏移舌形 gap 精确 pin，
三面实质复核。
