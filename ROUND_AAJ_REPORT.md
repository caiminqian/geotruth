# Round AAJ 报告（queue H step 315）

基线 `7648723`，代码+测试+README 提交
`e067f57`（4 文件 +576/−2），本报告与
残留 pin 为末提交。提交版树为
`git archive e067f57`。

## 1. footprint model 路径段首卡纳达文形态

合成探针复核结论：段首卡纳达文本身无静
默洞，本轮为 sound pin 锁定。段首卡纳达
文（字母/独立元音/卡纳达数字）为标识符
字面形态合法零计（`ಕನ್ನಡ.step`、
`dir/ಕನ್ನಡ/c.step`、单字基名 `ಕ.step`、
`${FOO}/ಕನ್ನಡ.step`），virama/元音符号
后置合法；不设段首字符账、不与段首合并
账双计（口径同 YZ..AAI），段首连字符/竖
线/裸 $ 各入本账一不因卡纳达文漂移，卡
纳达文组合记号（Mn/Mc，含 visarga
U+0C83 为 Mc、元音符号 i U+0CBF 为
Mn）段首照孤儿账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空白
账计一。基名无扩展名账计一、尾随空格/
首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/
内部点段/上跳/8.3 别名逐项叠加（8.3 前
缀恰六字计一、七字合法零计对照，五码点
词 `ಕನ್ನಡ~1.step` 照计一），重复 model
逐个判。只入披露账、非 finding。README
账目枚举补段首卡纳达文口径，测试计数行
同步更新（见 §4）。

残留处置（Discovery XJ–XK Kimi 席
NEEDS_WORK，chat/4066652，探针裁决）：
① 重复 format `(units bogus)` 计数口径
一致、无真修——`(format (units bogus))`
单挂计六 = 缺五槽（prefix/suffix/
units_format/precision/suppress_zeroes）
五 + bogus units 值一，与单槽合法 units
缺五槽计五、全槽 bogus units 计一同口径
叠加，非兼计缺失；重复另计一共七、首畸
形不救共七，pin 注明；空 format 计一为
空节点口径、不按缺六槽计。② 盘符相对形
态 `C:relative.step` 照盘符账计一（与
`C:/` 绝对同计一，单字冒号不豁免），小
写盘符/双字/数字冒号/中段盘符相对同计
一，上跳/保留名逐项叠加共二，pin 锁定。
`_run_all` 指控为 diff 外依赖、历轮证伪，
不强制。

## 2. 板框标注 dimension 重复 format 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（XK/XL format 必备槽口
径的类型/内部畸形扩展面）。四类型
aligned/orthogonal/radial/diameter 单挂
合法零计、重复一、重复畸形共二、三节点
共二、缺失一；leader/center 非专属槽单
基线一上同口径（单挂一、重复共二、重复
畸形共三、三节点共三、缺失共二）。重复
内部畸形逐项叠加：units 负/超界/字符
串、units_format 超界、precision 负/超
界/小数、suppress_zeroes 非布尔、prefix
嵌套/多 token/空、override_value 嵌套/
多 token、空 format、内部重复槽、未知子
节点、多余 token 单挂一、重复共二、首畸
形重复合法不救共二；单槽缺五槽单挂五、
重复共六；override_value 合法单挂零计、
重复一。非 Edge.Cuts dimension 重复
format 不计条数不计数。gr_text/fp_text/
gr_text_box/fp_text_box 直挂逐个计一、重
复共二不深核内部，property 直挂重复共二
入 footprint 账。无代码改动，pin 防仲裁
判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_line SE 偏移舌

几何精确 pin（AAE 同几何起终点逆序归一强
化面，文件分支同 mm 几何）：锚圆短边半径
5 + SE 偏移水平描边线段逆序
(25,-12.5)-(5,-12.5) 宽 2（矩
x5..25/y-13.5..-11.5、两端帽 r1，端帽序
随逆序为 (25,-12.5) 先）。线顶/线底/左
端帽/右端帽/对角舌与锚圆顶/底/左/右/对
角舌精确 0.5 为 circle 判别探针，线心与
锚心精确 -2；宽描边 4 外移舌 0.5、原舌
心精确 -0.5，零宽只剩锚圆锚顶舌 0.5，旋
转 180° 线转至 NW 北/南/两端帽舌 0.5、
线心 -2。元素 type 序四元素与矩外廓/端
帽心半径逐项断言。文件解析逆序
start/end 同 mm 几何零 unknown，四元素
并补矩外廓/端帽序/南东舌精确断言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同，cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 238→239 / check4 132 /
kicad 334→336，总函数 1036→1039。结案门：
提交版树 `git archive e067f57` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清
理。残留 pin 随本报告提交，AAJ 两测复跑
全绿。

## 5. AAK 提案

KiCad footprint model 路径段首古吉拉特文
形态（古吉拉特文标识符式段首，段首合并
账口径）完整性披露 + 板框标注 dimension
重复 type 节点内部完整性披露 + check3
anchor circle 与 gr_rect SE 偏移舌形 gap
精确 pin，三面实质复核。
