# Round ABN 报告（queue H step 345）

基线 `ae5e014`，代码+测试+README 提交
`74e7383`（4 文件 +546/−2），本报告为末
提交。提交版树为 `git archive 74e7383`。

## 1. footprint model 路径段首悉昙文形态

合成探针复核结论：段首悉昙文本身无
静默洞，本轮为 sound pin 锁定。段首悉
昙文（字母 Lo U+11580..U+115AE/
U+115D8..U+115DB、组合记号 Mc
U+115AF..U+115B1/U+115B8..U+115BB/
U+115BE 与 Mn U+115B2..U+115B5/
U+115BC..U+115BD/U+115BF..U+115C0/
U+115DC..U+115DD、标点 Po
U+115C1..U+115D7，无本族数字，块内未
分配 U+115B6..U+115B7/
U+115DE..U+115DF）字母/标点为标识符
字面形态合法零计（四码点词 U+1158E
U+1159D U+115A8 U+1158E 基名、内部
段、单字基名、末字母、标点段首/词
尾、组合记号词内、保留名邻接、变量段
后）；不设段首字符账、不与段首合并账
双计（口径同 YZ..ABM），段首连字符/
竖线/裸 $ 各入本账一不因悉昙文漂移，
本族组合记号 Mc U+115AF/U+115BE 与
Mn U+115B2/U+115BC/U+115BF/U+115C0
及通用组合记号 U+0301 段首照孤儿账计
一，块内未分配码点 U+115B6/U+115DE
（Cn）照未分配账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空
白账计一。基名无扩展名账计一、尾随空
格/首空格/尾随点照计一，与绝对/UNC/
盘符/scheme/%VAR%/glob/保留名/空段/
扩展名/内部点段/上跳/8.3 别名逐项叠
加（8.3 前缀恰六字计一、七字合法零计
对照，四码点词照计一），重复 model 逐
个判。只入披露账、非 finding。无判定改
动（仅口径注释），既有期望无更新。
README 账目枚举补段首悉昙文口径，测试
计数行同步更新。

## 2. dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABK 同面强化：
七节点重复/空好交替八节点/六裸原子邻
接/五仅 bogus/多余 token 五节点叠加/
justify 双畸形交互/数值+引号+bogus 三
畸形）。aligned 单挂引号 "yes" 零计；
七节点重复共六，空+好四组与好+空四组
共七，六裸 hide 原子与好节点邻接只计
未知六（两序同）。重复内部畸形逐个
判：五仅 bogus 共九，多余 token 逐个
计（no extra/yes extra/no extra
extra/yes extra extra extra/no extra
extra extra extra 五节点共十五），数值
+引号+bogus 共四。justify 双畸形与
hide 五重复共七，缺 justify/font 五重
复共五。leader/center/radial 单基线
一/二/二上同口径（七节点重复、空好交
替、五仅 bogus、六裸原子逐项计）。非
Edge.Cuts 重复零计（板框层门控）。
gr_text/fp_text 直挂重复逐个计一，
property 重复入 footprint 账一。无判定
改动。

## 3. anchor circle 与 gr_circle SE 精确 pin

几何精确 pin（ABJ 同几何旋转 180°+文
件终点东南对角强化面）：锚圆短边半径
5 + SE 偏移圆盘 center (21.5,-11.5)
r5 描边宽 2 fill solid，外缘 r6，包围
盒 15.5..27.5/-17.5..-5.5，四舌/锚
顶/锚西/对角舌精确 0.5，盘心/锚心
−2，fill none 环心舌 2.0，宽描边 4
南舌外移 0.5/原舌 −0.5，零宽仍成盘
南舌 1.5；旋转 180° 至 NW center
(-21.5,11.5)、包围盒
-27.5..-15.5/5.5..17.5、四舌 0.5，
文件解析东南对角终点同 mm 几何零
unknown 二元素 type 序与锚圆
center/radius/包围盒/南东舌精确断言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps(
sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 268→269 /
check4 132 / kicad 414→416，总函数
1146→1149，coverage audit 72 真跑。结
案门：提交版树 `git archive 74e7383`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 5. ABO 提案

KiCad footprint model 路径段首格兰塔文
形态（格兰塔文标识符式段首，段首合并
账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 font
节点内部完整性披露 + check3 anchor
circle 与 gr_poly SE 偏移舌形 gap 精确
pin，三面实质复核。
