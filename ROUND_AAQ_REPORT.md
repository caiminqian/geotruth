# Round AAQ 报告（queue H step 322）

基线 `3f9c70b`，代码+测试+README 提交
`812b2c8`（4 文件 +526/−2），本报告为末
提交。提交版树为 `git archive 812b2c8`。

## 1. footprint model 路径段首叙利亚文形态

合成探针复核结论：段首叙利亚文本身无静
默洞，本轮为 sound pin 锁定。段首叙利亚
文（字母 U+0710..U+072F 与
U+074D..U+074F，无本族数字）为标识符字
面形态合法零计（四码点词 U+072B U+0720
U+0721 U+0710 基名、内部段、单字基名、
保留名邻接、变量段后），元音记号后置合
法；不设段首字符账、不与段首合并账双计
（口径同 YZ..AAP），段首连字符/竖线/裸
$ 各入本账一不因叙利亚文漂移，叙利亚文
组合记号（Mn U+0711 与
U+0730..U+074A，含 pthaha U+0730、
zqapha U+0733、qushshaya U+0741）段首
照孤儿账计一，缩略记号 U+070F（Cf）段
首/段内照 Cf 账计一，段首标点 U+0700
（Po）合法零计，ZWJ/ZWNJ 照 Cf 账计
一，全角空格 U+3000 与 NBSP 照空白账计
一。基名无扩展名账计一、尾随空格/首空
格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/
内部点段/上跳/8.3 别名逐项叠加（8.3 前
缀恰六字计一、七字合法零计对照，四码点
词照计一），重复 model 逐个判。只入披露
账、非 finding。README 账目枚举补段首叙
利亚文口径，测试计数行同步更新（见
§4）。

## 2. 板框标注 dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。aligned 单挂 justify
零计条数一，重复逐个计一、三节点共二；
缺失一、裸 justify 原子未知+缺失共二、
空节点一、重复空/首空共二不救。重复节点
内部畸形逐个判：重复 bogus/首 bogus 各
另计一共二，双值 (left right) 单挂一、
重复共二，(top bottom) 对立双值一；
mirror 单挂与 (left mirror) 合法零计、
重复 mirror 只计重复一。仅 justify 缺
hide 单挂一、重复共二。leader/center/
radial 单基线一/二/二上同口径（重复另计
一、缺失另计一）。非 Edge.Cuts 的
dimension 内 gr_text 重复 justify 零计
（effects 校验按板框层门控，同 AAO/AAP
口径）。gr_text/fp_text 直挂重复 justify
逐个计一，property 重复 justify 入
footprint 账一。无 effects 判定改动，pin
防仲裁判定漂移。既有期望无更新。

## 3. check3 anchor circle 与 gr_circle SE 偏移舌

几何精确 pin（AAM 同几何终点北向半径方
向归一+旋转 90° 强化面，文件分支同 mm
几何）：锚圆短边半径 5 + SE 偏移圆盘
center (21.5,-11.5) r5 描边宽 2 fill
solid。内存元素精确二（锚圆 Circle + 圆
盘 Circle），南/东舌心与锚圆顶/西/对角
舌心、盘对角舌心精确 0.5，盘心/锚心精
确 -2，fill none 环心舌 2.0 对照，宽描
边 4 南舌外移精确 0.5、原舌心精确
-0.5，零宽 solid 成盘 r5 南舌 1.5、盘心
-2，旋转 90° 盘随转至 NE 北/东舌精确
0.5、盘心 -2、包围盒
5.5..17.5/15.5..27.5。元素 type 序/包围
盒逐项断言，文件解析终点北向同 mm 几何
（size 0.762x0.254、圆心
0.5461/-0.2921、终点 0.5461/-0.1651、
描边宽 0.0508）零 unknown，精确二元素并
补包围盒与南/东舌几何断言。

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
check2 69 / check3 245→246 / check4 132 /
kicad 349→351，总函数 1058→1061。结案门：
提交版树 `git archive 812b2c8` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清
理。

## 5. AAR 提案

KiCad footprint model 路径段首撒马利亚文
形态（撒马利亚文标识符式段首，段首合并
账口径）完整性披露 + 板框标注 dimension
内 gr_text effects 重复 hide 节点内部完整
性披露 + check3 anchor circle 与 gr_poly
SE 偏移舌形 gap 精确 pin，三面实质复核。
