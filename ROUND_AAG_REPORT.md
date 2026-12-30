# Round AAG 报告（queue H step 312）

基线 `9425269`，代码+测试+README 提交
`809e884`（4 文件 +676/−2），本报告为末
提交。提交版树为 `git archive 809e884`。

## 1. footprint model 路径段首马拉雅拉姆文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首马拉雅拉姆文（字母/
独立元音/小节记号/马拉雅拉姆数字）为标识
符字面形态合法零计（`മലയാളം.step`、
`dir/മലയാളം/c.step`、单字基名 `ക.step`、
`${FOO}/മലയാളം.step`），独立元音/小节记
号/马拉雅拉姆数字字面合法，杀音符/元音符
号后置合法；不设段首字符账、不与段首合并
账双计（口径同 YZ..AAF），段首连字符/竖
线/裸 $ 各入本账一不因马拉雅拉姆文漂移，
马拉雅拉姆文组合记号（Mn/Mc）段首照孤儿
账计一，ZWJ/ZWNJ 照 Cf 账计一，全角空格
U+3000 与 NBSP 照空白账计一。基名
`മലയാളം`/`ക` 无扩展名账计一、尾随空格/
首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照，五字词
`മലയാളം~1.step` 照计一），重复 model 逐
个判。只入披露账、非 finding。无代码改动
（仅混合分隔账处口径注释），既有期望无更
新。README 账目枚举补段首马拉雅拉姆文口
径，测试计数行同步更新（见 §4）。

Discovery XL–XM Qwen 席残留（chat/4066142）
同测 pin：全空白 model 路径 `" "`/`"  "`/
`"\t\t"` 只计一（空白账形态一计、不按字符
数叠加、无扩展名账不另叠）；scheme 残余
`http:///`/`https:///`/`http://` 空主机加
空段共二，`http:///a.step`/
`https:///a.step` 空主机只计 scheme 一，
`C:////h/a.step` 盘符剥离后空段只计一。H1
`__main__` 调用表指控为 diff 外依赖
（`_run_all()` 自动收集，历轮证伪），H2 语
料披露账 delta、M2/M3 完整性级，注明不强
制。

## 2. 板框标注 dimension 重复 leader_length 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（AAC 必备槽内部值/ZY 类
型错挂口径的非专属槽内部扩展面）。
diameter/aligned/orthogonal 非专属槽
leader_length 逐节点计一、重复另计一（单
挂一、重复共三），重复内部畸形（零值/负
值/畸形值/inf/空/多余 token）另计一共
四，重复字符串数值只计节点与重复共三，首
畸形重复合法不救共四，三节点末畸形共六；
radial 必备槽重复只计重复一、重复畸形共
二、首畸形重复合法不救共二；leader/center
在各自单基线一上同口径（leader 单挂总一、
重复共三、重复畸形共四；center 单挂共二、
重复共四、重复畸形共五）。非 Edge.Cuts
dimension 重复 leader_length 不计条数不计
数。gr_text/fp_text/gr_text_box/
fp_text_box 直挂逐个计一入板框账、重复共
二（直挂零值只计节点一、不核值域），
property 直挂入 footprint 账一。无代码改
动，pin 防仲裁判定漂移。既有期望无更新。

Discovery XL–XM Qwen 席残留同测 pin：
effects/font 中间形态 `(effects 42)`/
`(effects (size 1 1))` 计四、`(effects
(font 42))` 计十、`(effects (font))` 计
三、`(effects (font (size 1 1)))` 计八，
空 `(effects)` 计一与缺 effects 同数（在
场不叠加缺失）；gr_text/fp_text 与
dimension 内 gr_text 同口径同数。

## 3. check3 anchor circle 与 gr_arc SE 偏移舌

几何精确 pin（ZD 同几何起终点逆序归一强化
面，文件分支同 mm 几何）：锚圆短边半径 5 +
SE 偏移四分之一弧 center (30,-20) r10 描
边宽 2 fill solid，实心扇区在圆心 SW 象
限，起终点逆序（start (30,-30) mid 对角
end (20,-20)）归一后与正序逐项相同。内存
元素精确二十（锚圆 Circle + 两端帽 Circle
+ 扇区十七 Polygon，扇区填腔多边形十八
点、弧带分段十六个四边形），西/南端帽舌
心、对角外壁舌心、锚圆顶/西/东/底舌心精
确 0.5，锚圆对角舌心精确 0.5 为 circle
判别探针，圆心/扇区内舌精确 -2，包围盒
-5..31/-31..5；fill none 逆序精确十九元
素、圆心舌距弧带内缘约 6.99 区间对照、包
围盒同 solid；宽描边 4 西舌外移精确二十元
素、零宽 solid 二元素西舌 1.5，旋转 180°
精确二十元素、弧随转至 NW 北/西舌精确
0.5、包围盒 -31..5/-5..31。元素 type 序/
端帽/锚圆逐项断言，文件解析逆序 start/end
同 mm 几何（size 0.762x0.254、弧三点与描
边宽 0.0508）零 unknown，精确二十元素，包
围盒 -5..31/-31..5 与端帽/西/南舌精确断
言。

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
check2 69 / check3 235→236 / check4 132 /
kicad 328→330，总函数 1027→1030。结案门：
提交版树 `git archive 809e884` 解包 52 字
符等长路径复跑全套全 rc=0（首跑误用 50 字
符路径致 report_html 确定性断言假 FAIL，
已按等长路径重跑全绿），验证树已清理。

## 5. AAH 提案

KiCad footprint model 路径段首泰米尔文形
态（泰米尔文标识符式段首，段首合并账口
径）完整性披露 + 板框标注 dimension 重复
pts 节点内部完整性披露 + check3 anchor
circle 与 gr_circle SE 偏移舌形 gap 精确
pin，三面实质复核。
