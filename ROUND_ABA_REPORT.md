# Round ABA 报告（queue H step 332）

基线 `c6e72b5`，代码+测试+README 提交
`7db0416`（4 文件 +730/−5），本报告为
末提交。提交版树为 `git archive 7db0416`。

## 1. footprint model 路径段首阿维斯陀文形态

合成探针复核结论：段首阿维斯陀文本身
无静默洞，本轮为 sound pin 锁定。段首
阿维斯陀文（字母 U+10B00..U+10B35、标
点 Po U+10B39..U+10B3F，无本族数字/组
合记号，块内未分配 U+10B36..U+10B38）
为标识符字面形态合法零计（四码点词
U+10B00 U+10B01 U+10B10 U+10B00 基
名、内部段、单字基名、末字母、标点段
首、词尾标点、保留名邻接、变量段
后）；不设段首字符账、不与段首合并账
双计（口径同 YZ..AAZ），段首连字符/竖
线/裸 $ 各入本账一不因阿维斯陀文漂
移，通用组合记号 U+0301 段首照孤儿账
计一，块内未分配码点 U+10B36 与
U+10B38（Cn）照未分配账计一，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无扩
展名账计一、尾随空格/首空格/尾随点照
计一，与绝对/UNC/盘符/scheme/%VAR%/
glob/保留名/空段/扩展名/内部点段/上跳
/8.3 别名逐项叠加（8.3 前缀恰六字计
一、七字合法零计对照，四码点词照计
一），重复 model 逐个判。只入披露账、
非 finding。无判定改动（仅口径注释），
既有期望无更新。README 账目枚举补段首
阿维斯陀文口径，测试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（AAX 同面强化：
mirror 组合/引号 token/三节点空与裸原
子邻接/font 与 hide 交互）。aligned 单
挂 bottom/right bottom/mirror left/
left mirror/mirror top/top mirror/left
top mirror 与引号 "left"/"left" "top"
零计条数一；mirror mirror/left left/
top bottom/bottom top 单挂一；重复同
值/异值/mirror 重复/双向组合重复逐个
计一，好+空+好共三、三空共五，双裸原
子+好节点只计未知二（好节点救必备性，
两序同）。重复节点内部畸形逐个判：嵌
套 (bogus)/三 token/mirror bogus 单挂
一、重复另计一共二。缺 hide 单挂一、
重复 justify 共二；缺 font 重复共二；
hide bogus 重复共二；justify 与 hide
双重复共二。leader/center/radial 单基
线一/二/二上同口径（mirror left 单挂
同基线、重复另计一、双空另计三、引号
同基线）。非 Edge.Cuts 的 dimension 内
gr_text 重复 justify 零计（板框层门
控）。gr_text/fp_text 直挂重复逐个计
一，property 重复入 footprint 账一。
无判定改动，pin 防仲裁判定漂移。既有
期望无更新。

## 3. anchor circle 与 gr_poly SE 精确 pin

几何精确 pin（AAV 同几何点列轮换两位
归一+旋转 90° 强化面，文件分支同 mm
几何）：锚圆短边半径 5 + SE 偏移方块
四点轮换两位描边宽 2 fill solid，实心
外廓 15.5..27.5/-17.5..-5.5 与正序逐
项相同。南/东舌心与锚圆顶/西舌心精确
0.5，SE/SW/NE 三角对角舌心精确
sqrt(2)-0.5（角帽 r1 判别探针），块心
与锚心实心精确 -2；fill none 九元素腔
心舌 2.0，宽描边 4 南舌外移精确
0.5、原舌心精确 -0.5，零宽 solid 二元
素南舌 1.5、块心 -2，旋转 90° 块随转
至 NE 北/东舌精确 0.5、块心 -2、包围
盒 -5..17.5/-5..27.5。整体包围盒
-5..27.5/-17.5..5 与元素 type 序十元
素逐项断言。文件解析点列轮换两位同
mm 几何零 unknown、精确十元素并补包
围盒与南/东舌几何断言。

## 4. 残留处置

Discovery WU-WW 批 Qwen NEEDS_WORK
实测裁决：footprint 仅 (margins) 四槽
全缺计四、(margins 0 0 0 0)(margins
bogus) 重复一+畸形槽与缺三槽四共五
（skip-list 非死代码，隔离 pin 非 WU
组合账），双空共九，sound pin；
(margins inf/nan/1e999 0 0 0) 有限性
逐槽计一，sound pin。pad primitive 空
节点为真洞：(stroke)/(stroke (type
solid)) 此前零计，stroke 在场无 width
声明、描边宽按零猜无信号，与板框无
width 声明计一口径不一致；现修为非
gr_line 无 width 声明（直挂与 stroke
内皆无）计一，(width) 空直挂计一、
(stroke (width) (type solid)) 计一不叠
加必备性，合法 stroke/直挂 width 零
计，全缺 stroke+width 计一不变。
dimension (format (units)) 空槽计一非
双计（缺失同计一），重复空/好+空/空+
好逐项计三/二/二，sound pin。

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
check3 255→256 / check4 132 /
kicad 380→383，总函数 1099→1103，
coverage audit 72 真跑。结案门：提
交版树 `git archive 7db0416` 解包 52
字符等长路径复跑全套全 rc=0（首跑
49 字符致 report_html 假 FAIL，已等
长重跑全绿），验证树已清理。

## 6. ABB 提案

KiCad footprint model 路径段首铭文巴列
维文形态（铭文巴列维文标识符式段首，
段首合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 hide
节点内部完整性披露 + check3 anchor
circle 与 gr_line SE 偏移舌形 gap 精确
pin，三面实质复核。
