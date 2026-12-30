# Round AAZ 报告（queue H step 331）

基线 `fed4b38`，代码+测试+README 提交
`debf8c6`（4 文件 +519/−2），残留提交
`19c9b87`、`2ae4146`，本报告为末提交。
提交版树为 `git archive 2ae4146`。

## 1. footprint model 路径段首摩尼文形态

合成探针复核结论：段首摩尼文本身无静
默洞，本轮为 sound pin 锁定。段首摩尼
文（字母 U+10AC0..U+10AE4 含符号 So
U+10AC8、组合记号 Mn
U+10AE5..U+10AE6、数字 No
U+10AEB..U+10AEF、标点 Po
U+10AF0..U+10AF6，块内未分配
U+10AE7..U+10AEA 与
U+10AF7..U+10AFF）为标识符字面形态
合法零计（四码点词 U+10AC0 U+10AC1
U+10ACB U+10AC0 基名、内部段、单字
基名、末字母、符号/数字/标点段首、词
尾标点、词后组合记号、保留名邻接、变
量段后）；不设段首字符账、不与段首合
并账双计（口径同 YZ..AAY），段首连字
符/竖线/裸 $ 各入本账一不因摩尼文漂
移，本族组合记号与通用组合记号
U+0301 段首照孤儿账计一，块内未分配
码点 U+10AE7 与 U+10AF7（Cn）照未
分配账计一，ZWJ/ZWNJ 照 Cf 账计一，
全角空格 U+3000 与 NBSP 照空白账计
一。基名无扩展名账计一、尾随空格/首
空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展
名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字计一、七字合法零计对
照，四码点词照计一），重复 model 逐
个判。只入披露账、非 finding。无代码
改动（仅口径注释），既有期望无更新。
README 账目枚举补段首摩尼文口径，测
试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 font

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（AAP 同面强化：
裸原子邻接/空节点重复/数值与引号值/
未知子节点）。aligned 单挂 font 零计条
数一，重复逐个计一、三节点共二；缺失
一、裸 font 原子未知+缺失共二、裸原
子与好节点邻接只计未知一（两序同）、
空节点一、空+空共三/空+好与好+空共
二。重复节点内部畸形逐个判：重复/首
face 畸形各另计一共二，重复仅 face 缺
六槽共七，数值 (font 42)/引号
(font "X") 单挂八、重复共九，未知子
节点单挂一、重复共二。justify 畸形单
挂一、重复 font 共二；仅 font 缺
justify/hide 单挂二、重复共三。
leader/center/radial 单基线一/二/二上
同口径（重复另计一、缺失另计一、空重
复另计二）。非 Edge.Cuts 的 dimension
内 gr_text 重复 font 零计（板框层门
控）。gr_text/fp_text 直挂重复 font 逐
个计一，property 重复 font 入
footprint 账一。无判定改动，pin 防仲
裁判定漂移。既有期望无更新。

## 3. anchor circle 与 gr_circle SE 精确 pin

几何精确 pin（AAU 同几何终点北向半径
方向归一+旋转 90° 强化面，文件分支同
mm 几何）：锚圆短边半径 5 + SE 偏移
圆盘 center (21.5,-11.5) r5 描边宽 2
fill solid，实心外缘 r6。南/东舌心、
锚圆顶/西舌心、锚圆对角与盘对角舌心
精确 0.5，盘心/锚心精确 -2，包围盒
锚圆 -5..5/-5..5、盘
15.5..27.5/-17.5..-5.5；fill none 环
心舌 2.0，宽描边 4 南舌外移精确
0.5、原舌心精确 -0.5，零宽 solid 二
元素南舌 1.5、盘心 -2，旋转 90° 盘
随转至 NE center (11.5,21.5) 北/东舌
精确 0.5、盘心 -2、包围盒
5.5..17.5/15.5..27.5。元素 type 序/
锚圆逐项断言，文件解析终点北向同 mm
几何（size 0.762x0.254、圆心
0.5461/-0.2921、终点
0.5461/-0.1651、描边宽 0.0508）零
unknown、精确二元素并补包围盒与南/东
舌几何断言。

## 4. 残留处置

Discovery WU-WW 批 Kimi NEEDS_WORK
实测 sound，pin 锁定：重复 (options)
含合法 clearance 只计重复一+节点一共
二无三计，bogus 另计一共三，重复
options 内 clearance 重复共四；首
options (anchor bogus) 计一回退 rect
不静默，含合法 clearance 同一，多余
token 集体计一。DeepSeek NEEDS_WORK
实测 sound，pin 锁定：padstack
(layer (bogus 1) (shape rect)
(size 1 1)) 计一不绑层无漏计，仅
(layer (bogus 1)) 缺名/shape/size 共
三，数值名 42 照未识别层账计一；
margins 负值合法绑定声明计数一、零声
明计数一，clearance 负值 unknown 一
不绑、零合法绑定。无代码改动。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化
（CLI 直调 demo fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2
1158 B、check3 304 B、check4
6167 B，四文件 sha256 改前改后相
同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0
（先 `rm -rf /tmp/gtverify`，TMPDIR
指定）：check1 51 / check2 69 /
check3 254→255 / check4 132 /
kicad 376→380，总函数 1094→1099，
coverage audit 72 真跑。结案门：提
交版树 `git archive 2ae4146` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. ABA 提案

KiCad footprint model 路径段首阿维斯
陀文形态（阿维斯陀文标识符式段首，段
首合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复
justify 节点内部完整性披露 + check3
anchor circle 与 gr_poly SE 偏移舌形
gap 精确 pin，三面实质复核。
