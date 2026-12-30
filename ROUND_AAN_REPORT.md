# Round AAN 报告（queue H step 319）

基线 `162c017`，代码+测试+README 提交
`bd5c3c0`（4 文件 +473/−2），本报告为末
提交。提交版树为 `git archive bd5c3c0`。

## 1. footprint model 路径段首奥里亚文形态

合成探针复核结论：段首奥里亚文本身无静
默洞，本轮为 sound pin 锁定。段首奥里亚
文（字母/独立元音/奥里亚数字）为标识符
字面形态合法零计（五码点词 U+0B13
U+0B21 U+0B3C U+0B3F U+0B06 基名、内部
段、单字基名、保留名邻接、变量段后），
杀音符/元音符号后置合法；不设段首字符
账、不与段首合并账双计（口径同
YZ..AAM），段首连字符/竖线/裸 $ 各入本账
一不因奥里亚文漂移，奥里亚文组合记号
（Mn/Mc，含 visarga U+0B03 为 Mc、元音
符号 i U+0B3F 为 Mn、元音符号 u U+0B41
为 Mn）段首照孤儿账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空白账
计一。基名无扩展名账计一、尾随空格/首空
格/尾随点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点段/
上跳/8.3 别名逐项叠加（8.3 前缀恰六字计
一、七字合法零计对照，五码点词照计一），
重复 model 逐个判。只入披露账、非
finding。README 账目枚举补段首奥里亚文
口径，测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 gr_text 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。aligned 单挂 gr_text
零计条数一，重复同值/异值逐个计一、三节
点共二；缺失一、裸 gr_text 原子未知+缺失
共二、空节点五（文本/at/uuid/layer/
effects 必备槽逐个计）、重复空/首空共六
不救。重复节点内部畸形逐个判：重复缺
uuid 共二、空串文本一、嵌套文本二、多余
token/双值一，数值/裸词文本合法零计口径
锁定。leader/center/radial 单基线一/二/
二上同口径（重复另计一、缺失另计一）。非
Edge.Cuts 重复 gr_text 仍逐个计一入板框
账。gr_text/fp_text 直挂重复各为独立标注
零计（与 dimension 内重复计一不对称，口
径锁定），property 无 gr_text 槽零计。无
gr_text 判定改动，pin 防仲裁判定漂移。既
有期望无更新。

## 3. check3 anchor circle 与 gr_poly SE 偏移舌

几何精确 pin（AAB/AAI 同几何点列轮换起点
归一强化面，文件分支同 mm 几何）：锚圆短
边半径 5 + SE 偏移方块四点轮换
(26.5,-16.5) 起描边宽 2 fill solid，实心
外廓 15.5..27.5/-17.5..-5.5 与正序逐项
相同。南/东舌心与锚圆顶/西/对角舌心精确
0.5 为 circle 判别探针，块心与锚心实心精
确 -2，整体包围盒 -5..27.5/-17.5..5；fill
none 九元素腔心舌 2.0 对照；宽描边 4 南
舌外移精确 0.5、原舌心精确 -0.5，零宽
solid 二元素仍成块南舌 1.5、块心 -2，旋
转 180° 块随转至 NW 北/西舌 0.5、块心
-2、包围盒 -27.5..5/-5..17.5。元素 type
序十元素逐项断言。文件解析轮换点列同 mm
几何零 unknown，十元素并补南/东舌与文件
分支包围盒精确断言。

## 4. 零案例对账与测试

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
check2 69 / check3 242→243 / check4 132 /
kicad 342→344，总函数 1048→1051。结案门：
提交版树 `git archive bd5c3c0` 解包 52 字
符等长路径复跑全套全 rc=0（首跑 50 字符
路径致 report_html 确定性断言假 FAIL，已
等长重跑全绿），验证树已清理。

## 5. AAO 提案

KiCad footprint model 路径段首阿萨姆文形
态（阿萨姆文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 内
gr_text 重复 effects 节点内部完整性披露 +
check3 anchor circle 与 gr_rect SE 偏移舌形
gap 精确 pin，三面实质复核。
