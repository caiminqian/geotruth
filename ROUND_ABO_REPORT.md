# Round ABO 报告（queue H step 346）

基线 `4f81ddd`，代码+测试+README 提交
`8996f2c`（4 文件 +510/−2），本报告为末
提交。提交版树为 `git archive 8996f2c`。

## 1. footprint model 路径段首格兰塔文形态

合成探针复核结论：段首格兰塔文本身无
静默洞，本轮为 sound pin 锁定。段首格
兰塔文（字母 Lo U+11305..U+11339 散
布/U+1133D/U+11350/U+1135D..U+11361、
组合记号 Mc U+11302..U+11303/
U+1133E..U+1133F/U+11341..U+11344/
U+11347..U+11348/U+1134B..U+1134D/
U+11357/U+11362..U+11363 与 Mn
U+11300..U+11301/U+1133B..U+1133C/
U+11340/U+11366..U+1136C/
U+11370..U+11374，无本族标点/数字
（组合数字为 Mn），块内未分配
U+11304/U+1130D..U+1130E 等）字母为
标识符字面形态合法零计（四码点词
U+11315 U+11324 U+1132E U+11315 基
名、内部段、单字基名、末字母、
avagraha/pluta 段首/词尾、组合记号
词内、保留名邻接、变量段后）；不设段
首字符账、不与段首合并账双计（口径同
YZ..ABN），段首连字符/竖线/裸 $ 各入
本账一不因格兰塔文漂移，本族组合记号
Mc U+11302/U+11357 与 Mn U+11300/
U+1133B/U+11340/U+11366/U+11370 及
通用组合记号 U+0301 段首照孤儿账计
一，块内未分配码点 U+11304/U+1134E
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
README 账目枚举补段首格兰塔文口径，测
试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 font

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABL 同面强化：
七节点重复/空好交替十节点/六裸原子邻
接/五仅 face/数值+引号+双 bogus 四畸
形交互）。aligned 七节点重复共六，空+
好五组与好+空五组共十四，六裸原子与
好节点邻接共六（两序同）；五仅 face
共三十四，好+数值+引号+双 bogus 共
三十六。font 五重复与 justify/hide 双
畸形交互共六，五重复缺尾共六。
leader/center/radial 单基线一/二/二上
同口径（七节点重复、空好交替、五仅
face 逐项计）。非 Edge.Cuts 重复零计
（板框层门控）。gr_text/fp_text 直挂重
复逐个计一，property 重复入 footprint
账一。无判定改动。

## 3. anchor circle 与 gr_poly SE 精确 pin

几何精确 pin（ABK 同几何点列轮换三位
归一+旋转 180° 强化面）：锚圆短边半径
5 + SE 偏移方块四点轮换三位描边宽 2
fill solid，实心外廓
15.5..27.5/-17.5..-5.5 与正序逐项相
同，南/东舌心与锚圆顶/西舌心精确
0.5，SE/SW/NE/NW 四角对角舌心精确
sqrt(2)-0.5，块心与锚心实心精确 -2；
fill none 九元素腔心舌 2.0，宽描边 4
南舌外移 0.5/原舌 -0.5，零宽 solid 二
元素仍成块南舌 1.5、块心 -2；旋转
180° 块随转至 NW 北/西舌 0.5、块心
-2、包围盒 -27.5..5/-5..17.5。整体包
围盒 -5..27.5/-17.5..5 与元素 type 序
十元素逐项断言，文件解析点列轮换三位
同 mm 几何零 unknown 十元素并补锚圆
type 序/center/radius 与南/东舌、文件
分支包围盒精确断言。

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
check1 51 / check2 69 / check3 269→270 /
check4 132 / kicad 416→418，总函数
1149→1152，coverage audit 72 真跑。结
案门：提交版树 `git archive 8996f2c`
解包 52 字符等长路径复跑全套全 rc=0，
验证树已清理。

## 5. ABP 提案

KiCad footprint model 路径段首沙拉达文
形态（沙拉达文标识符式段首，段首合并
账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 justify
节点内部完整性披露 + check3 anchor
circle 与 gr_rect SE 偏移舌形 gap 精确
pin，三面实质复核。
