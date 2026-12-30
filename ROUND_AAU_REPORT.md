# Round AAU 报告（queue H step 326）

基线 `07154ca`，代码+测试+README 提交
`f42d7e2`，残留提交 `711efe7`、
`15d8df9`（三提交合计 4 文件
+768/−2），本报告为末提交。提交版树为
`git archive 15d8df9`。

## 1. footprint model 路径段首帕尔米拉文形态

合成探针复核结论：段首帕尔米拉文本身
无静默洞，本轮为 sound pin 锁定。段首
帕尔米拉文（字母 U+10860..U+10876、
数字 U+10879..U+1087F No、饰符
U+10877/U+10878 So）为标识符字面形
态合法零计（四码点词 U+10860 U+10861
U+1086B U+10860 基名、内部段、单字基
名、末字母、数字段首、饰符段首/后置、
保留名邻接、变量段后），记号后置合法；
不设段首字符账、不与段首合并账双计
（口径同 YZ..AAT），段首连字符/竖线/
裸 $ 各入本账一不因帕尔米拉文漂移，
本族无组合记号且块内无未分配码点，通
用组合记号 U+0301 段首照孤儿账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无
扩展名账计一、尾随空格/首空格/尾随点
照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点
段/上跳/8.3 别名逐项叠加（8.3 前缀
恰六字计一、七字合法零计对照，四码点
词照计一），重复 model 逐个判。只入
披露账、非 finding。README 账目枚举
补段首帕尔米拉文口径，测试计数行同步
更新（见 §5）。

## 2. 板框标注 dimension 内 gr_text 重复 at

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。aligned 单挂
零计条数一，重复同值/异值逐个计一、
三节点共二；缺失一、裸 at 原子未知+
缺失共二，空节点 (at) 计二，重复空共
五、首空/重复空不救共三。重复节点内
部畸形逐个判：单维一、bogus/嵌套坐
标一、多余 token 一，重复 bogus/首
bogus/重复单维各另计一共二；角度
90/-90/360 合法零计、361 计一，引号
数值合法零计。leader/center/radial
单基线一/二/二上同口径（重复另计一、
缺失另计一）。非 Edge.Cuts 的
dimension 内 gr_text 重复/缺失 at 零
计（板框层门控，同 AAO..AAT 口径）。
gr_text/fp_text 直挂重复逐个计一，
property 重复入 footprint 账二。无判
定改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. check3 anchor circle 与 gr_circle SE 偏移舌

几何精确 pin（AAQ 同几何终点西向半径
方向归一+旋转 180° 强化面，文件分支
同 mm 几何）：锚圆短边半径 5 + SE 偏
移圆盘 center (21.5,-11.5) r5 描边宽
2 fill solid，实心外缘 r6。南/东舌
心、锚圆顶/西/对角舌心、盘对角舌心
精确 0.5，盘心/锚心精确 -2，包围盒
锚圆 -5..5/-5..5、盘
15.5..27.5/-17.5..-5.5；fill none
环心舌 2.0 对照；宽描边 4 南舌外移精
确 0.5、原舌心 -0.5，零宽 solid 二
元素盘 r5 南舌 1.5，旋转 180° 盘随
转至 NW、北/西舌与锚圆顶舌精确
0.5、盘心 -2、包围盒
-27.5..-15.5/5.5..17.5。元素 type
序/半径/包围盒逐项断言，文件解析终点
西向同 mm 几何零 unknown，二元素并
补包围盒与南/东舌断言。

## 4. Discovery WZ-XA 残留裁决

DeepSeek FAIL 指控假，pin 锁定（同提
交 `f42d7e2`）：pts 审计 isinstance
拼写核实——源码 grep 该误拼零命中、
isinstance 多处，gr_poly/fp_poly
arc-in-pts 合成探针无 NameError，arc
单挂/与 xy 混挂零计，未知子节点/裸
token 各计二，重复 pts 各含 arc 计
一，计数正确。

Kimi NEEDS_WORK 实测 sound，pin 锁定
（提交 `711efe7`）：畸形首 pts+重复
pts 无 seen 守卫双计——畸形首（单维
xy/未知子节点/裸 token/多余 token）
加重复好 pts 共三，好首加畸形重复同
三，arc+bogus 首加重复共二，空 pts
加重复共二，双畸形共四，三好 pts 共
三，gr_poly/fp_poly 同口径；
orthogonal leader_length 无双计——
基线一，双挂共二，仅 leader_length
共三，重复共五，aligned 对照双挂
一/仅二/重复四，radial 专属单挂零计，
nonspecific 元组口径叠加非双计。

Qwen NEEDS_WORK 实测 sound，pin 锁定
（提交 `15d8df9`）：无铜焊盘
(layers F.Paste/F.Mask)+(rect_delta
2 2) 焊盘丢弃仍计
pad_rect_delta_out_of_range_count
一，系 XB 明示口径（仲裁在丢弃判定
之前、声明偏差不随焊盘丢弃消失），非
漂移不门控，范围内零计、负超范围照计
一，F.Cu/B.Cu/混合层同口径；chamfer
跨节点重复角只计重复节点一（同角/异
角/四角后重复同），节点内重复角一，
bogus/空首加合法次共二；clearance
畸形首+合法次 unknown 一 count 一，
合法首+畸形次 unknown 二，双畸形
unknown 二无 count，双合法 unknown
一 count 一，空/负首同畸形首口径。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；
限定：coverage audit 72 真跑）：
check1 51 / check2 69 / check3
249→250 / check4 132 / kicad
361→366，总函数 1074→1080。结案门：
提交版树 `git archive 15d8df9` 解包
52 字符等长路径复跑全套全 rc=0（首跑
48 字符致 report_html 假 FAIL，已等
长重跑全绿），验证树已清理。

## 6. AAV 提案

KiCad footprint model 路径段首纳巴泰
文形态（纳巴泰文标识符式段首，段首合
并账口径）完整性披露 + 板框标注
dimension 内 gr_text 重复 layer 节点
内部完整性披露 + check3 anchor circle
与 gr_poly SE 偏移舌形 gap 精确 pin，
三面实质复核。
