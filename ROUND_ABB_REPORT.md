# Round ABB 报告（queue H step 333）

基线 `31343b0`，代码+测试+README 提交
`5cee6b6`（4 文件 +520/−2），残留提交
`eab3b92`（+125/−1）、`4369852`
（+99/−1）、`acedeb8`（+96/−5），本报
告为末提交。提交版树为 `git archive
acedeb8`。

## 1. footprint model 路径段首铭文巴列维文形态

合成探针复核结论：段首铭文巴列维文本
身无静默洞，本轮为 sound pin 锁定。段
首铭文巴列维文（字母
U+10B60..U+10B72、数字 No
U+10B78..U+10B7F，无本族标点/组合记
号，块内未分配 U+10B73..U+10B77）为
标识符字面形态合法零计（四码点词
U+10B60 U+10B61 U+10B6A U+10B60 基
名、内部段、单字基名、末字母、数字段
首、词尾数字、保留名邻接、变量段
后）；不设段首字符账、不与段首合并账
双计（口径同 YZ..ABA），段首连字符/竖
线/裸 $ 各入本账一不因铭文巴列维文漂
移，通用组合记号 U+0301 段首照孤儿账
计一，块内未分配码点 U+10B73 与
U+10B77（Cn）照未分配账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无
扩展名账计一、尾随空格/首空格/尾随点
照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点
段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照，四码点词
照计一），重复 model 逐个判。只入披
露账、非 finding。无判定改动（仅口径
注释），既有期望无更新。README 账目枚
举补段首铭文巴列维文口径，测试计数行
同步更新。

## 2. dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（AAY 同面强化：
三节点重复/双裸原子邻接/多余 token
逐个计/justify 与 font 交互）。aligned
单挂 hide yes/引号 "yes" 零计条数一；
三节点重复同异值/三空/好+空+好逐个计
一共二，双裸 hide 原子与好节点邻接只
计未知二（好节点救必备性，两序同）。
重复节点内部畸形逐个判：bogus 单挂
一、重复共二，嵌套 (bogus) 单挂一、重
复共二，多余 token 逐个计（no extra
extra 单挂二），三节点含一多余 token
共三。缺 justify 单挂一、重复 hide 共
二；缺 font 重复共二；justify 双重复与
hide 双重复共二。leader/center/radial
单基线一/二/二上同口径（重复另计一、
空重复另计一、数值另计一、缺失另计
一）。非 Edge.Cuts 的 dimension 内
gr_text 重复 hide 零计（板框层门控）。
gr_text/fp_text 直挂重复逐个计一，
property 重复入 footprint 账一。无判
定改动，pin 防仲裁判定漂移。既有期望
无更新。

## 3. anchor circle 与 gr_line SE 精确 pin

几何精确 pin（AAW 同面斜线强化面，文
件分支同 mm 几何）：锚圆短边半径 5 +
SE 对角描边线段 (12.5,-25)-(22.5,-15)
宽 2，矩外廓 x12.5−√2/2..22.5+√2/2/
y−25−√2/2..−15+√2/2，两端帽 r1 序随
起终点、逆序互换外廓不变。线 SE 侧/
NW 侧/两端帽对角舌与锚圆顶/左舌精确
0.5，线心与锚心精确 −2；宽描边 4 两侧
外移舌精确 0.5、原端帽舌精确 −0.5，零
宽只剩锚圆锚顶舌 0.5；旋转 90° 线转至
NE 端帽心 (25,12.5)/(15,22.5)、矩外廓
x15−√2/2..25+√2/2/y12.5−√2/2..
22.5+√2/2。元素 type 序四元素逐项断
言。文件解析斜线 start/end 同 mm 几何
零 unknown、精确四元素并补端帽心半径
与 SE/NW 侧舌几何断言。

## 4. 残留处置

Discovery WR-WT 批 DeepSeek
NEEDS_WORK 实测裁决：非 text_box
margins 逐个计未知一（fp_text/gr_text
直挂 (margins ...) 合法四槽/畸形/空节
点同计一不逐槽，重复逐个计共二；
fp_text_box 合法 margins 零计、负槽计
一对照），sound pin；opacity 负值计一
（0/1 合法零计、−0.5/−1/1.5 逐个计
一），footprint thermal_width/
thermal_gap 负值计一（0/正合法零计），
pad thermal_width 负值入 pad 账一，
sound pin。

Discovery WR-WT 批 Kimi NEEDS_WORK
实测裁决：列表 token 不崩溃逐个计一
——footprint (thermal_width
(bogus))/(thermal_gap (bogus))/
(zone_connect (bogus)) 入 footprint 账
一，pad 同名入 pad 账一，model
(opacity (bogus)) 入 footprint 账一，
offset (xyz (a) 0 0) 三槽位逐个计一，
scale 同形态三槽位计三（畸形一+非正/
缺省回退二，既有口径）；footprint
clearance 列表 token 入独立
footprint_clearance_unknown 账一不入
footprint 账（bogus/空/负同账，0/正合
法绑定计数一）。sound pin。

Step 5 席 WR-WT NEEDS_WORK 实测裁
决：component_classes 嵌套形态为真洞
已修——KiCad 写出 (component_classes
(class "power") ...) 此前列表槽逐个计
一、合法反计未知；现 (class "名") 单非
空字符串合法零计（双 class 零计、与裸
字符串类名混排零计），(class)/空串计
一、多余 token 逐个计、非 class 列表
计一，空节点计一。裸 (embedded_
fonts)/(duplicate_pad_numbers_are_
jumpers) 无 yes/no 为裸声明合法零计
（同 locked 口径，yes/no 同零计），
sound pin。private_layers 未定义层名
"Bogus.Layer" 零计（私有层名由
footprint 自行声明、不与板层表核对，
F.Cu/User.1 同零计，空节点计一），
sound pin。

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
check3 256→257 / check4 132 /
kicad 383→388，总函数 1103→1109，
coverage audit 72 真跑。结案门：提
交版树 `git archive acedeb8` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. ABC 提案

KiCad footprint model 路径段首铭文帕提
亚文形态（铭文帕提亚文标识符式段首，
段首合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 font
节点内部完整性披露 + check3 anchor
circle 与 gr_rect SE 偏移舌形 gap 精确
pin，三面实质复核。
