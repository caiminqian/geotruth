# Round AAO 报告（queue H step 320）

基线 `4d85175`，代码+测试+README 提交
`bbcaf1b`（4 文件 +479/−2），本报告为末
提交。提交版树为 `git archive bbcaf1b`。

## 1. footprint model 路径段首阿萨姆文形态

合成探针复核结论：段首阿萨姆文本身无静
默洞，本轮为 sound pin 锁定。段首阿萨姆
文（字母/独立元音/阿萨姆数字，含特有字
母 U+09F0/U+09F1）为标识符字面形态合法
零计（六码点词 U+0985 U+09B8 U+09AE
U+09C0 U+09DF U+09BE 基名、内部段、单
字基名、保留名邻接、变量段后），杀音符/
元音符号后置合法；不设段首字符账、不与
段首合并账双计（口径同 YZ..AAN），段首
连字符/竖线/裸 $ 各入本账一不因阿萨姆文
漂移，阿萨姆文组合记号（Mn/Mc，含
visarga U+0983 为 Mc、元音符号 i U+09BF
为 Mc、元音符号 u U+09C1 为 Mn）段首照
孤儿账计一，ZWJ/ZWNJ 照 Cf 账计一，全
角空格 U+3000 与 NBSP 照空白账计一。基
名无扩展名账计一、尾随空格/首空格/尾随
点照计一，与绝对/UNC/盘符/scheme/%VAR%/
glob/保留名/空段/扩展名/内部点段/上跳/
8.3 别名逐项叠加（8.3 前缀恰六字计一、
七字合法零计对照，六码点词照计一），重复
model 逐个判。只入披露账、非 finding。
README 账目枚举补段首阿萨姆文口径，测试
计数行同步更新（见 §4）。

## 2. 板框标注 dimension 内 gr_text 重复 effects

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。aligned 单挂 effects
零计条数一，重复逐个计一、三节点共二；缺
失一、裸 effects 原子未知+缺失共二、空节
点一（空不叠加缺 font）、重复空/首空共二
不救。重复节点内部畸形逐个判：重复缺
font/face 畸形/justify 畸形/hide 畸形/多
余 token/未知子节点各另计一共二，仅 font
缺 justify/hide 单挂二、重复共三。
leader/center/radial 单基线一/二/二上同
口径（重复另计一、缺失另计一）。非
Edge.Cuts 的 dimension 内 gr_text 重复
effects 零计（effects 校验按板框层门控，
与 AAN 重复 gr_text 计一不对称，口径锁
定）。gr_text/fp_text 直挂重复 effects 逐
个计一（与 dimension 内同口径），property
重复 effects 入 footprint 账一。无
effects 判定改动，pin 防仲裁判定漂移。既
有期望无更新。

## 3. check3 anchor circle 与 gr_rect SE 偏移舌

几何精确 pin（AAK 同几何起终点互换归一强
化面，文件分支同 mm 几何）：锚圆短边半径
5 + SE 偏移矩 start (26.5,-6.5) end
(16.5,-16.5) 起终点互换描边宽 2 fill
solid，实心外廓 15.5..27.5/-17.5..-5.5
与正序逐项相同。南/东舌心与锚圆顶/对角
舌心精确 0.5 为 circle 判别探针，SE 角外
判别探针精确 3√2-3，块心与锚心实心精确
-2；fill none 九元素腔心舌 2.0 对照；宽
描边 4 南舌外移精确 0.5、原舌心精确
-0.5，零宽 solid 二元素仍成块南舌 1.5、
块心 -2，旋转 90° 块随转至 NE 北/东舌
0.5、块心 -2、包围盒 5.5..17.5/
15.5..27.5。元素 type 序二元素逐项断言。
文件解析互换 start/end 同 mm 几何零
unknown，二元素并补南/东舌与文件分支包围
盒精确断言。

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
check2 69 / check3 243→244 / check4 132 /
kicad 344→346，总函数 1051→1054。结案门：
提交版树 `git archive bbcaf1b` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清
理。

## 5. AAP 提案

KiCad footprint model 路径段首马尔代夫文
形态（马尔代夫文标识符式段首，段首合并
账口
径）完整性披露 + 板框标注 dimension 内
gr_text effects 重复 font 节点内部完整性
披露 + check3 anchor circle 与 gr_arc SE
偏移舌形 gap 精确 pin，三面实质复核。
