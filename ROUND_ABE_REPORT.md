# Round ABE 报告（queue H step 336）

基线 `752ef11`，代码+测试+README 提交
`5f341f0`（4 文件 +513/−2），残留提交
`0193852`（4 文件 +144/−17），本报告为末
提交。提交版树为 `git archive 0193852`。

## 1. footprint model 路径段首古匈牙利文形态

合成探针复核结论：段首古匈牙利文本身
无静默洞，本轮为 sound pin 锁定。段首
古匈牙利文（大写字母 Lu
U+10C80..U+10CB2、小写字母 Ll
U+10CC0..U+10CF2、数字 No
U+10CFA..U+10CFF，无本族标点/组合记
号，块内未分配 U+10CB3..U+10CBF 与
U+10CF3..U+10CF9）为标识符字面形态
合法零计（四码点词 U+10C80 U+10C81
U+10C8A U+10C80 基名、内部段、单字基
名、末小写字母、数字段首、词尾数字、
保留名邻接、变量段后）；不设段首字符
账、不与段首合并账双计（口径同
YZ..ABD），段首连字符/竖线/裸 $ 各入
本账一不因古匈牙利文漂移，通用组合记
号 U+0301 段首照孤儿账计一，块内未分
配码点 U+10CB3 与 U+10CF9（Cn）照未
分配账计一，ZWJ/ZWNJ 照 Cf 账计一，
全角空格 U+3000 与 NBSP 照空白账计
一。基名无扩展名账计一、尾随空格/首
空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展
名/内部点段/上跳/8.3 别名逐项叠加
（8.3 前缀恰六字计一、七字合法零计对
照，四码点词照计一），重复 model 逐个
判。只入披露账、非 finding。无判定改
动（仅口径注释），既有期望无更新。
README 账目枚举补段首古匈牙利文口径，
测试计数行同步更新。

## 2. dimension 内 gr_text effects 重复 hide

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定（ABB 同面强化：
四节点重复/空好空交替/三裸原子邻接/
bogus 双重复/多余 token 叠加/justify
畸形与缺失交互）。aligned 单挂引号
"no" 零计；四节点重复共三，空+好+空
共二，三裸 hide 原子与好节点邻接只计
未知三（两序同）。重复内部畸形逐个
判：bogus 双重复共三，多余 token 逐
个计（no extra 与 yes extra extra 重
复共四）。justify 畸形与 hide 双重复共
二，缺 justify/font 双重复共二。
leader/center/radial 单基线一/二/二上
同口径（三节点重复、bogus、三空、数值
双重复、缺失逐项计）。非 Edge.Cuts 的
dimension 内 gr_text 重复 hide 零计
（板框层门控）。gr_text/fp_text 直挂重
复逐个计一，property 重复入 footprint
账一。无判定改动，pin 防仲裁判定漂
移。既有期望无更新。

## 3. anchor circle 与 gr_circle SE 精确 pin

几何精确 pin（AAZ 同面终点西向半径方
向归一+旋转 180° 强化面，文件分支同
mm 几何）：锚圆短边半径 5 + SE 偏移圆
盘 center (21.5,-11.5) r5 描边宽 2
fill solid，实心外缘 r6。内存元素精确
二（锚圆 Circle + 圆盘 Circle），
南/东/北/西舌心、锚圆顶/西舌心与对角
舌心精确 0.5，盘心/锚心精确 -2，包围
盒锚圆 -5..5/-5..5、盘
15.5..27.5/-17.5..-5.5；fill none 环
心舌 2.0 对照；宽描边 4 南舌外移精确
0.5、原舌心精确 -0.5，零宽 solid 仍成
盘 r5 南舌 1.5、盘心 -2，旋转 180°
盘随转至 NW center (-21.5,11.5)（西/
北舌 0.5、盘心 -2、包围盒
-27.5..-15.5/5.5..17.5）。元素 type
序/半径/包围盒逐项断言，文件解析终点
西向同 mm 几何（size 0.762x0.254、圆
心 0.5461/-0.2921、终点
0.4191/-0.2921、描边宽 0.0508）零
unknown、精确二元素并补包围盒与南/东
舌几何断言。

## 4. 残留处置（AAZ-ABC 网页批）

Step 5 残留实测 sound，补 scan 断言
pin：offset/scale 畸形（xyz 缺槽计一、
裸 bogus 计二）与 margins（合法零计、
bogus/空计四）逐项断言
footprint_unknown_count 键值或缺席、
board_edge_unknown_count 缺席；合法
clearance 断言 scan
footprint_clearance_count 为一、畸形
clearance 该键缺席。Qwen 残留实测真洞
已修：多 stroke 此前 any() 只判任一
stroke 有 width，(stroke (width
0.2))(stroke (type solid)) 只计重复
一、第二 stroke 无 width 声明被首
stroke 洗白；现逐 stroke 节点判 width
声明、无声明逐个计一与重复计数叠加
（好+型/型+好/空+好/好+空皆共二、双
空共三、好+好只计重复一不变），无
stroke 且无直挂 width 仍计一不变。
ABD 重复 stroke pin 与 VP 多 stroke
内部畸形 pin 期望随口径更新（空+好/
好+空一→二，VP 四→五），注释口径同步
小修。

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
check3 259→260 / check4 132 /
kicad 393→396，总函数 1116→1120，
coverage audit 72 真跑。结案门：提
交版树 `git archive 0193852` 解包 52
字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. ABF 提案

KiCad footprint model 路径段首古波斯楔
形文形态（古波斯楔形文标识符式段首，
段首合并账口径）完整性披露 + 板框标注
dimension 内 gr_text effects 重复 font
节点内部完整性披露 + check3 anchor
circle 与 gr_poly SE 偏移舌形 gap 精确
pin，三面实质复核。
