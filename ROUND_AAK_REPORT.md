# Round AAK 报告（queue H step 316）

基线 `86df30a`，代码+测试+README 提交
`91d2804`（4 文件 +542/−2），本报告为末
提交。提交版树为 `git archive 91d2804`。

## 1. footprint model 路径段首古吉拉特文形态

合成探针复核结论：段首古吉拉特文本身无静
默洞，本轮为 sound pin 锁定。段首古吉拉特
文（字母/独立元音/古吉拉特数字）为标识符
字面形态合法零计（六码点词 `.step` 基名、
`dir/` 内部段、单字基名、`${FOO}/` 变量
段后），杀音符/元音符号后置合法；不设段
首字符账、不与段首合并账双计（口径同
YZ..AAJ），段首连字符/竖线/裸 $ 各入本账
一不因古吉拉特文漂移，古吉拉特文组合记号
（Mn/Mc，含 visarga U+0A83 为 Mc、元音
符号 i U+0ABF 为 Mc、元音符号 u U+0AC1
为 Mn）段首照孤儿账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空白账
计一。基名无扩展名账计一、尾随空格/首空
格/尾随点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点段/
上跳/8.3 别名逐项叠加（8.3 前缀恰六字计
一、七字合法零计对照，六码点词 `~1.step`
照计一），重复 model 逐个判。只入披露账、
非 finding。README 账目枚举补段首古吉拉特
文口径，测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 type 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（WL type 必备槽口径的重
复/内部畸形扩展面）。五类型 aligned/
orthogonal/radial/diameter/leader 单挂合
法零计（各带本型专属槽口径）、重复一、重
复畸形共二、三节点共二、缺失一；center
单基线一上同口径（单挂一、重复共二、重复
畸形共三、三节点共三、缺失一）。重复内部
畸形逐项叠加：bogus 值/空 type/多 token/
嵌套/数值/大写单挂一、重复共二、首畸形重
复合法不救共二；引号值合法零计、重复一。
type 与专属槽错配逐项计：radial 带 height
共二、重复 aligned 不救共三，aligned 带
leader_length 共二，orthogonal 缺
orientation 一、重复 aligned 不救共二，
diameter 带 height 一，leader 带
leader_length 一，center 带 height 共二，
aligned 缺 height 一、重复共二。非
Edge.Cuts dimension 重复 type 不计条数不
计数。gr_text/fp_text/gr_text_box/
fp_text_box 直挂逐个计一、重复共二不深核
内部，property 直挂重复共二入 footprint
账。无代码改动，pin 防仲裁判定漂移。既有
期望无更新。

## 3. check3 anchor circle 与 gr_rect SE 偏移舌

几何精确 pin（AAF 同几何另一对角起终点归
一强化面，文件分支同 mm 几何）：锚圆短边
半径 5 + SE 偏移矩 start (16.5,-6.5) end
(26.5,-16.5) 另一对角、描边宽 2 fill
solid，归一后实心外廓与正序逐项相同
15.5..27.5/-17.5..-5.5。南/东/北/西四舌
与锚圆顶/对角舌精确 0.5 为 circle 判别探
针，SE 角外判别探针 (29.5,-19.5) 精确
3√2-3，块心实心精确 -2；fill none 另一对
角九元素腔心舌 2.0，宽描边 4 南舌外移、
原舌心精确 -0.5，零宽 solid 仍成二元素南
舌 1.5，旋转 270° 块随转至 SW 南/西舌
0.5、块心 -2、包围盒
-17.5..-5.5/-27.5..-15.5。元素 type 序二
元素与锚圆半径/包围盒逐项断言。文件解析
另一对角 start/end 同 mm 几何零 unknown，
二元素并补包围盒/南东舌精确断言。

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
check2 69 / check3 239→240 / check4 132 /
kicad 336→338，总函数 1039→1042。结案门：
提交版树 `git archive 91d2804` 解包 52 字
符等长路径复跑全套全 rc=0（首跑误用 53
字符路径致 report_html 确定性断言假 FAIL，
已按等长路径重跑全绿），验证树已清理。

## 5. AAL 提案

KiCad footprint model 路径段首旁遮普文形
态（旁遮普文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
layer 节点内部完整性披露 + check3 anchor
circle 与 gr_arc SE 偏移舌形 gap 精确
pin，三面实质复核。
