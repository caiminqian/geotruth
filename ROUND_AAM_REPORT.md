# Round AAM 报告（queue H step 318）

基线 `27892f1`，代码+测试+README 提交
`38f3ec1`（4 文件 +481/−2），本报告为末
提交。提交版树为 `git archive 38f3ec1`。

## 1. footprint model 路径段首孟加拉文形态

合成探针复核结论：段首孟加拉文本身无静
默洞，本轮为 sound pin 锁定。段首孟加拉
文（字母/独立元音/孟加拉数字）为标识符
字面形态合法零计（五码点词 U+09AC
U+09BE U+0982 U+09B2 U+09BE 基名、内部
段、单字基名、保留名邻接、变量段后），
杀音符/元音符号后置合法；不设段首字符
账、不与段首合并账双计（口径同
YZ..AAL），段首连字符/竖线/裸 $ 各入本账
一不因孟加拉文漂移，孟加拉文组合记号
（Mn/Mc，含 visarga U+0983 为 Mc、元音
符号 i U+09BF 为 Mc、元音符号 u U+09C1
为 Mn）段首照孤儿账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空白账
计一。基名无扩展名账计一、尾随空格/首空
格/尾随点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点段/
上跳/8.3 别名逐项叠加（8.3 前缀恰六字计
一、七字合法零计对照，五码点词照计一），
重复 model 逐个判。只入披露账、非
finding。README 账目枚举补段首孟加拉文
口径，测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 uuid 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。aligned 单挂 uuid（引
号/裸值同）零计条数一，重复同值/异值逐
个计一、三节点共二；缺失一、空 uuid 一、
数值一、嵌套一、空串一、多余 token/双值
一，裸 uuid 原子未知+缺失共二，重复空/数
值共二、首空重复合法不救共二。
leader/center/radial 单基线一/二/二上同
口径（重复另计一、缺失另计一）。dimension
内 gr_text 重复 uuid 计一、缺失计一；
gr_text 直挂重复计一、缺失计一，fp_text
直挂重复计一，property 重复入 footprint
账一。无 uuid 判定改动，pin 防仲裁判定漂
移。既有期望无更新。

## 3. check3 anchor circle 与 gr_circle SE 偏移舌

几何精确 pin（AAH 同几何终点西向半径方向
归一强化面，文件分支同 mm 几何）：锚圆短
边半径 5 + SE 偏移圆盘 center
(21.5,-11.5) r5 描边宽 2 fill solid，实心
外缘 r6。南/东舌心与锚圆顶/西舌心精确
0.5，锚圆对角舌心与盘对角舌心精确 0.5 为
circle 判别探针，盘心与锚心实心精确 -2，
包围盒锚圆 -5..5/-5..5、盘
15.5..27.5/-17.5..-5.5；fill none 环心舌
2.0 对照；宽描边 4 南舌外移精确 0.5、原
舌心精确 -0.5，零宽 solid 仍成盘 r5 南舌
1.5、盘心 -2，旋转 180° 盘随转至 NW
北/西舌 0.5、盘心 -2、包围盒
-27.5..-15.5/5.5..17.5。元素 type 序/锚
圆逐项断言。文件解析终点西向同 mm 几何
零 unknown，精确二元素并补包围盒与南/东
舌几何断言。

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
check2 69 / check3 241→242 / check4 132 /
kicad 340→342，总函数 1045→1048。结案门：
提交版树 `git archive 38f3ec1` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清
理。

## 5. AAN 提案

KiCad footprint model 路径段首奥里亚文形
态（奥里亚文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
gr_text 节点内部完整性披露 + check3 anchor
circle 与 gr_poly SE 偏移舌形 gap 精确
pin，三面实质复核。
