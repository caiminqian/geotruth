# Round AAV 报告（queue H step 327）

基线 `c46ed4b`，代码+测试+README 提交
`5d3f4e3`（4 文件 +461/−2），本报告为
末提交。提交版树为 `git archive 5d3f4e3`。

## 1. footprint model 路径段首纳巴泰文形态

合成探针复核结论：段首纳巴泰文本身无
静默洞，本轮为 sound pin 锁定。段首纳
巴泰文（字母 U+10880..U+1089E，无本族
数字/组合记号）为标识符字面形态合法零
计（四码点词 U+10880 U+10881 U+10891
U+10880 基名、内部段、单字基名、末字
母、保留名邻接、变量段后）；不设段首
字符账、不与段首合并账双计（口径同
YZ..AAU），段首连字符/竖线/裸 $ 各入
本账一不因纳巴泰文漂移，通用组合记号
U+0301 段首照孤儿账计一，未分配码点
U+1089F（Cn）照未分配账计一，ZWJ/ZWNJ
照 Cf 账计一，全角空格 U+3000 与 NBSP
照空白账计一。基名无扩展名账计一、尾
随空格/首空格/尾随点照计一，与绝对/
UNC/盘符/scheme/%VAR%/glob/保留名/空
段/扩展名/内部点段/上跳/8.3 别名逐项
叠加（8.3 前缀恰六字计一、七字合法零
计对照，四码点词照计一），重复 model
逐个判。只入披露账、非 finding。无代
码改动（仅口径注释），既有期望无更新。
README 账目枚举补段首纳巴泰文口径，测
试计数行同步更新。

## 2. dimension 内 gr_text 重复 layer

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。aligned 单挂零
计条数一，重复同值/异值逐个计一、三
节点共二；缺失零计（layer 非必备槽，
同现行口径），裸 layer 原子未知计一，
空节点 (layer) 计一，重复空共三、首
空/重复空不救共二。重复节点内部畸形
逐个判：数值层号一、多余 token 一、
嵌套一，重复空/首空各另计一共二；未
知层名与无引号层名合法零计。
leader/center/radial 单基线一/二/二上
同口径（重复另计一）。gr_text 首
layer 非 Edge.Cuts 时重复 layer 零计
（板框层门控，同 AAO..AAU 口径）。
gr_text/fp_text 直挂重复逐个计一，
property 重复入 footprint 账二。无判
定改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. anchor circle 与 gr_poly SE 精确 pin

几何精确 pin（AAR 同几何点列轮换归一+
旋转 180° 强化面，文件分支同 mm 几
何）：锚圆短边半径 5 + SE 偏移方块四
点逆序描边宽 2 fill solid。实心外廓
15.5..27.5/-17.5..-5.5 与正序逐项相
同，南/东舌心与锚圆顶/西/对角舌心精
确 0.5 为 circle 判别探针，块心与锚
心实心精确 -2；fill none 九元素腔心
舌 2.0 对照；宽描边 4 南舌外移精确
0.5、原舌心精确 -0.5，零宽 solid 二
元素仍成块南舌 1.5、块心 -2，旋转
180° 块随转至 NW 北/西舌 0.5、块心
-2、包围盒 -27.5..5/-5..17.5。整体
包围盒 -5..27.5/-17.5..5 与元素
type 序十元素逐项断言。文件解析点列
轮换（xy mm 值同 AAR 轮换一位）零
unknown，十元素并补南/东舌与文件分
支包围盒精确断言。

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
250→251 / check4 132 / kicad
366→368，总函数 1080→1083，coverage
audit 72 真跑。结案门：提交版树
`git archive 5d3f4e3` 解包 52 字符等长
路径复跑全套全 rc=0（首跑 51 字符致
report_html 假 FAIL，已等长重跑全绿），
验证树已清理。

## 6. AAW 提案

KiCad footprint model 路径段首哈特拉文
形态（哈特拉文标识符式段首，段首合并
账口径）完整性披露 + 板框标注
dimension 内 gr_text 重复 effects 节点
内部完整性披露 + check3 anchor circle
与 gr_line SE 偏移舌形 gap 精确 pin，
三面实质复核。
