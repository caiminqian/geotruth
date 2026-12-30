# Round AAT 报告（queue H step 325）

基线 `fbd9bba`，代码+测试+README 提交
`ac4083e`（4 文件 +694/−2），本报告为末
提交。提交版树为 `git archive ac4083e`。

## 1. footprint model 路径段首帝国阿拉米文形态

合成探针复核结论：段首帝国阿拉米文本身
无静默洞，本轮为 sound pin 锁定。段首帝
国阿拉米文（字母 U+10840..U+10855、数
字 U+10858..U+1085F No）为标识符字面
形态合法零计（四码点词 U+10840 U+10841
U+1084B U+10840 基名、内部段、单字基
名、末字母、数字段首、保留名邻接、变量
段后），记号后置合法；不设段首字符账、
不与段首合并账双计（口径同 YZ..AAS），
段首连字符/竖线/裸 $ 各入本账一不因帝
国阿拉米文漂移，本族无组合记号，通用组
合记号 U+0301 段首照孤儿账计一，未分配
码点 U+10856（Cn）段首照未分配账计一，
段首标点 U+10857（Po）合法零计，
ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名无扩展
名账计一、尾随空格/首空格/尾随点照计
一，与绝对/UNC/盘符/scheme/%VAR%/
glob/保留名/空段/扩展名/内部点段/上跳/
8.3 别名逐项叠加（8.3 前缀恰六字计一、
七字合法零计对照，四码点词照计一），重
复 model 逐个判。只入披露账、非
finding。README 账目枚举补段首帝国阿拉
米文口径，测试计数行同步更新（见 §5）。

## 2. 板框标注 dimension 内 gr_text 重复 uuid

合成探针复核结论：现行口径无静默洞，本
轮为 sound pin 锁定。aligned 单挂零计条
数一，重复同值/异值逐个计一、三节点共
二；缺失一、裸 uuid 原子未知+缺失共
二，空节点一，重复空共三、首空/重复空
不救共二。重复节点内部畸形逐个判：空串
/数值/嵌套/多余 token/双值单挂各一，
重复空串/首空串/首数值各另计一共二。
leader/center/radial 单基线一/二/二上
同口径（重复另计一、缺失另计一）。非
Edge.Cuts 的 dimension 内 gr_text 重复/
缺失 uuid 零计（板框层门控，同
AAO..AAS 口径）。gr_text/fp_text 直挂重
复逐个计一，property 重复入 footprint
账二。无判定改动，pin 防仲裁判定漂移。
既有期望无更新。

## 3. check3 anchor circle 与 gr_arc SE 偏移舌

几何精确 pin（AAP 同几何起终点互换+旋转
90° 强化面，文件分支同 mm 几何）：锚圆
短边半径 5 + SE 偏移四分之一弧 center
(30,-20) r10 描边宽 2 fill solid，互换
start (30,-30) mid 对角 end (20,-20)，
实心扇区在圆心 SW 象限。内存元素精确二
十（锚圆 Circle + 两端帽 Circle + 扇区
十七 Polygon），西/南端帽舌心、对角外
壁舌心、锚圆顶/西/东/底/对角舌心精确
0.5，圆心/扇区内舌精确 -2，包围盒
-5..31/-31..5；fill none 精确十九元素、
圆心舌距弧带内缘约 6.99 区间对照；宽描
边 4 西舌外移精确 0.5、零宽 solid 二元
素南舌 1.5，旋转 90° 弧随转至 NE、圆
心转 (20,30)、西/南/东/北端帽舌与锚圆
顶舌精确 0.5、圆心 -2、包围盒
-5..31/-5..31。元素 type 序/端帽/锚圆
逐项断言，文件解析互换 start/end 同 mm
几何零 unknown，精确二十元素并补包围盒
与端帽/舌几何断言。

## 4. Discovery XB-XC 残留裁决

DeepSeek NEEDS_WORK 与 Qwen NEEDS_WORK
同批实测均 sound，pin 锁定（同提交
`ac4083e`）：custom_primitive 拼写核实
——board 属性与 scan 键名均为
custom_primitive_unknown_count，非零发
射同值一，无 primititive 误拼属性/键；
format 枚举负值 units/units_format/
precision -1 逐个计一、三负共三，上界
外 4/3/10 各一，边界 0 与 3/2/9 合法零
计，bogus/2.5 各一，列表槽 (units
(2)) 等逐个计一不崩溃、引号数值合法零
计，负值/列表无静默洞不改判定；同
footprint 双 property seen 作用域——单
好零计，双好（异名/同名）重复计一、三
好共二，第二裸 property 照计一，裸+好
一、双裸二，好+空/空+好各一，seen 不
跨节点救场；property 空 (at) 在场计
二、空 (layer) 计一、双空共三，缺失/裸
原子各一，好+空 at 第二 property 共三
（重复一+空 at 二）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；首跑
check3 调用表漏登记新测已补；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 248→249 / check4 132 /
kicad 358→361，总函数 1070→1074。结案
门：提交版树 `git archive ac4083e` 解包
52 字符等长路径复跑全套全 rc=0（首跑 50
字符致 report_html 假 FAIL，已等长重跑
全绿），验证树已清理。

## 6. AAU 提案

KiCad footprint model 路径段首帕尔米拉文
形态（帕尔米拉文标识符式段首，段首合并
账口径）完整性披露 + 板框标注 dimension
内 gr_text 重复 at 节点内部完整性披露 +
check3 anchor circle 与 gr_circle SE 偏
移舌形 gap 精确 pin，三面实质复核。
