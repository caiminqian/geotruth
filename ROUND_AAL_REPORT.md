# Round AAL 报告（queue H step 317）

基线 `ae19f18`，代码+测试+README 提交
`5136afe`（4 文件 +584/−2），本报告为末
提交。提交版树为 `git archive 5136afe`。

## 1. footprint model 路径段首旁遮普文形态

合成探针复核结论：段首旁遮普文本身无静
默洞，本轮为 sound pin 锁定。段首旁遮普
文（字母/独立元音/旁遮普数字）为标识符
字面形态合法零计（六码点词 U+0A2A
U+0A70 U+0A1C U+0A3E U+0A2C U+0A40 基
名、内部段、单字基名、保留名邻接、变量
段后），杀音符/元音符号后置合法；不设段
首字符账、不与段首合并账双计（口径同
YZ..AAK），段首连字符/竖线/裸 $ 各入本账
一不因旁遮普文漂移，旁遮普文组合记号
（Mn/Mc，含 visarga U+0A03 为 Mc、元音
符号 i U+0A3F 为 Mc、元音符号 u U+0A41
为 Mn）段首照孤儿账计一，ZWJ/ZWNJ 照 Cf
账计一，全角空格 U+3000 与 NBSP 照空白账
计一。基名无扩展名账计一、尾随空格/首空
格/尾随点照计一，与绝对/UNC/盘符/scheme/
%VAR%/glob/保留名/空段/扩展名/内部点段/
上跳/8.3 别名逐项叠加（8.3 前缀恰六字计
一、七字合法零计对照，六码点词照计一），
重复 model 逐个判。只入披露账、非
finding。README 账目枚举补段首旁遮普文
口径，测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 layer 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。单挂 Edge.Cuts（引号/
裸值同）零计条数一，重复同层/异层/小写
异层逐个计一、三节点共二，首异层后
Edge.Cuts 重复一仍入板框账，纯异层/小写/
未知层不入板框账零计条数零；缺失一、空
layer 一、裸 layer 一、数值一、嵌套一均
条数零，多余 token/双值一仍条数一，重复
空 layer 共二。gr_text 直挂重复 layer 计
一、缺失零计不入账（与 dimension 缺失一
不对称，口径锁定），fp_text 直挂重复计
一，property 重复入 footprint 账一。无
layer 判定改动，pin 防仲裁判定漂移。既有
期望无更新。

附 XH–XI Discovery 残留处置：Qwen B2 裸
原子 keep_text_aligned 为真洞已修——KiCad
写出 style 内该槽为裸原子旗标，修前照未知
子节点计一且 seen 未记再计缺槽一共二，比
缺失一更重、真 KiCad 板误计；现 style 内
裸形态认在场零计，裸重复一、裸+括号形态
共一、缺失一、重复 style 裸形态共一，pin
锁定。format 内裸 suppress_zeroes 非写出
形态，照未知+缺槽共二不豁免。Qwen B1
arrow_direction/keep_text_aligned 必备槽
前提与 KiCad 写出可选冲突为口径风险：披露
账非 finding，本轮不擅自改必备集，待协调
方裁决（B3/N 完整性级不强制）。Kimi
arrow_length 0 口径实测一致：全槽零值计
一（XG），XI 期望三为零值一+缺 extension
两槽二，非值域漂移；thickness 0 同计一、
双零共二，pin 注明分解。

## 3. check3 anchor circle 与 gr_arc SE 偏移舌

几何精确 pin（AAG 同几何正序起终点+旋转
90° 强化面，文件分支同 mm 几何）：锚圆短
边半径 5 + SE 偏移四分之一弧 center
(30,-20) r10 描边宽 2 fill solid，正序
start (20,-20) mid 对角 end (30,-30)，实
心扇区在圆心 SW 象限。内存元素精确二十
（锚圆 Circle + 两端帽 Circle + 扇区十七
Polygon，扇区填腔多边形十八点），西/南端
帽舌心、对角外壁舌心、锚圆顶/西/东/底舌
心精确 0.5，锚圆对角舌心精确 0.5 为
circle 判别探针，圆心/扇区内舌精确 -2，
包围盒 -5..31/-31..5；fill none 精确十九
元素、圆心舌距弧带内缘约 6.99 区间对照；
宽描边 4 西舌外移、零宽 solid 二元素，旋
转 90° 弧圆心转 (20,30) 精确二十元素、西/
北端帽舌与锚圆顶舌精确 0.5、包围盒
-5..31/-5..31。元素 type 序/端帽/锚圆逐
项断言。文件解析正序 start/end 同 mm 几
何零 unknown，精确二十元素并补包围盒与
端帽/舌几何断言。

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
check2 69 / check3 240→241 / check4 132 /
kicad 338→340，总函数 1042→1045。结案门：
提交版树 `git archive 5136afe` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清
理。

## 5. AAM 提案

KiCad footprint model 路径段首孟加拉文形
态（孟加拉文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
uuid 节点内部完整性披露 + check3 anchor
circle 与 gr_circle SE 偏移舌形 gap 精确
pin，三面实质复核。
