# Round ABD 报告（queue H step 335）

基线 `36a4324`，代码+测试+README 提交
`cc57788`（4 文件 +617/−2），残留提交
`0aefc13`（3 文件 +95/−3），本报告为末
提交。提交版树为 `git archive 0aefc13`。

## 1. footprint model 路径段首古意大利文形态

合成探针复核结论：段首古意大利文本身
无静默洞，本轮为 sound pin 锁定。段首
古意大利文（字母 U+10300..U+1031F 与
U+1032D..U+1032F、数字 No
U+10320..U+10323，无本族标点/组合记
号，块内未分配 U+10324..U+1032C）为
标识符字面形态合法零计（四码点词
U+10300 U+10301 U+1030A U+10300 基
名、内部段、单字基名、末字母、数字段
首、词尾数字、保留名邻接、变量段
后）；不设段首字符账、不与段首合并账
双计（口径同 YZ..ABC），段首连字符/竖
线/裸 $ 各入本账一不因古意大利文漂
移，通用组合记号 U+0301 段首照孤儿账
计一，块内未分配码点 U+10324 与
U+1032C（Cn）照未分配账计一，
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
举补段首古意大利文口径，测试计数行同
步更新。

## 2. dimension 内 gr_text effects 重复 justify

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABA 同面强化：
right/top mirror 组合/三节点重复/空好
交替/font 与 hide 交互）。aligned 单挂
right top mirror/mirror right bottom/
top right 与引号组合零计；right right/
mirror mirror/top bottom/bottom top 单
挂一；重复逐个计一、三节点重复共二、
好+空+好共三、三空共五，双裸原子+好
节点只计未知二（好节点救必备性，两序
同）。重复节点内部畸形逐个判：嵌套
(bogus)/三 token/mirror bogus 单挂一、
重复另计一共二。缺 hide/font、hide
bogus、justify 与 hide 双重复逐项计。
leader/center/radial 单基线一/二/二上
同口径（重复另计一、双空另计三、引号
同基线）。非 Edge.Cuts 的 dimension 内
gr_text 重复 justify 零计（板框层门
控）。gr_text/fp_text 直挂重复逐个计
一，property 重复入 footprint 账一。
无判定改动，pin 防仲裁判定漂移。既有
期望无更新。

## 3. anchor circle 与 gr_arc SE 精确 pin

几何精确 pin（AAY 同面逆序起终点+旋转
90° 强化面，文件分支同 mm 几何）：锚
圆短边半径 5 + SE 偏移四分之一弧
center (30,-20) r10 描边宽 2，实心扇
区在圆心 SW 象限，逆序 start (30,-30)
mid 对角 end (20,-20)。内存元素精确二
十（锚圆 Circle + 两端帽 Circle + 扇
区十七 Polygon，扇区填腔多边形十八
点），西/南端帽舌心、对角外壁舌心、锚
圆顶/西/东/底舌心与对角舌心精确
0.5，圆心/扇区内舌精确 -2，包围盒
-5..31/-31..5；fill none 精确十九元
素、圆心舌距弧带内缘约 6.99 区间对
照；宽描边 4 西舌外移精确二十元素、零
宽 solid 二元素，旋转 90° 精确二十元
素、弧随转至 NE 西/北端帽舌与对角外
壁舌精确 0.5、圆心转 (20,30) 舌精确
-2、包围盒 -5..31/-5..31。元素 type
序/端帽/锚圆逐项断言，文件解析逆序
start/end 同 mm 几何（size
0.762x0.254、弧三点与描边宽 0.0508）
零 unknown、精确二十元素并补包围盒与
端帽/舌几何断言。

## 4. 残留处置（AAZ-ABC 网页批）

Kimi 残留实测真洞已修：
(component_classes 42) 裸数字此前 token
为字符串 "42"、strip 非空零计静默；现
裸 token 与嵌套 (class 42) 纯数字类名
逐个计一（同 private_layers/uuid 数值
名口径），非字符串槽计一不崩溃，合法
类名零计不变。DeepSeek 残留实测
sound：pad primitive (stroke bogus) 裸
原子计二（未知一+无 width 声明一）、好
stroke 内裸原子计一，重复 stroke 逐个
计一（空+好/好+好/好+空皆一），裸
stroke 原子计二，重复直挂 width 计
一，pin 防漂移。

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
check3 258→259 / check4 132 /
kicad 390→393，总函数 1112→1116，
coverage audit 72 真跑。结案门：提
交版树 `git archive 0aefc13` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. ABE 提案

KiCad footprint model 路径段首古匈牙利
文形态（古匈牙利文标识符式段首，段首
合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 hide
节点内部完整性披露 + check3 anchor
circle 与 gr_circle SE 偏移舌形 gap
精确 pin，三面实质复核。
