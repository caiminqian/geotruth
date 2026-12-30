# Round YN 报告（queue H step 267）

基线 `d026cf2`，代码提交 `97d9dd5`（4 文件
+446/−5，含 YM 交叉验证窄残留处置），
本报告为第二提交。提交版树为
`git archive 97d9dd5`。

## 1. footprint model 路径 ANSI-C 引号段形态

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。`$'...'` 的 `$`
非 `${NAME}` 形态、此前已由 XJ 裸 `$`
账逐个计一，单引号本身为合法文件名字符
不另设引号账（`a'b.step`/`'a.step` 字面
合法零计）；闭合引号落在扩展名后时
`step'` 非白名单扩展名另计一
（`$'a.step'` 共二 = 裸 `$` 一 + 扩展名
一），引号在扩展名前只计裸 `$` 一
（`$'a'.step`/`$'dir'/a.step`）。未闭合/
空引号同账，转义序列字面形态不认
ANSI-C 转义语义（反斜杠为分隔符、段界
与扩展名账照计），并列/嵌套逐个裸 `$`
计，与盘符/段首/变量邻接/内部非普通空
白/首尾空白逐项叠加，重复 model 逐个
判。与 YL `$(...)`/YM `<(...)` 同理不
双计形态账。只入披露账、非 finding。既
有期望无更新。README 账目枚举补 ANSI-C
引号口径，kicad.py 裸 `$` 注释就近固化。

## 2. 板框标注重复 justify 节点内部

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。effects 内
justify 重复第二起逐个计一入
`board_edge_unknown_count`，内部 token
照核叠加（WB effects 重复内部照核既有
口径）：重复合法一、三重复二、重复畸形
共二、空 justify 重复叠加必备一、重复
嵌套 token 共二；对向 token 跨节点只计
重复一不另计对向（对向判定限单节点
内、重复账已覆盖，单节点内重复/对向
token 各计一对照）；直挂 justify 非合法
子节点逐个计一、内部不深核（与直挂
hide 合法声明不同口径）；缺 justify 必
备性计一对照。跨 gr_text/fp_text/
gr_text_box/fp_text_box/dimension 嵌套
gr_text 同账，footprint property 入
footprint 账，非 Edge.Cuts 不计数不计条
数。对照 YI 重复 stroke 曾整段静默真
洞，justify 面已计、无代码改动，pin 防
重复判定漂移。既有期望无更新。

## 3. anchor oval × gr_rect SE 偏移

几何 sound pin 锁定（XK 为同锚同图元
NE 面、XF 为 SW 面，本轮 SE 镜像防方
向符号漂移）：横胶囊 30x10 + SE 偏移矩
(16.5,-16.5)..(26.5,-6.5) 描边宽 2
fill solid。实心外廓 15.5..27.5/
-17.5..-5.5，舌探针半径 2：南/东舌心
与胶囊顶/西端帽舌心精确 0.5；块心实心
负 gap（fill none 腔心舌 2.0 对照）；
宽描边 4 南舌外移、零宽 solid 仍成块，
旋转 90° 块随转至 NE、胶囊转竖。元素
type/包围盒逐项断言，文件解析零
unknown、二元素，文件尺寸与内存口径同
mm 值。

## 4. YM 交叉验证窄残留

三项落地：零步长 `{a..z..0}`/
`{1..9..0}`/`{a..z..+0}`/`{a..z..-0}`
pin（bash 实测按步长 1 展开、现行口径
同计一，src 注释就近固化）；YL 文件探
针数值断言补齐（胶囊包围盒 ±15/±5、
盘心 (-21.5,11.5)、半径 6，同内存口
径）；README 进程替换枚举补
`<(...)/>(...)` 两形态明示。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps
(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同；无 malformed/unclosed/
discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；
限定：coverage audit 72 真跑）：check1
51 / check2 69 / check3 190→191 /
check4 132 / kicad 231→233，总函数
885→888。结案门：提交版树
`git archive 97d9dd5` 解包 52 字符等长
路径复跑全套全 rc=0，验证树已清理。

## 6. YO 提案

KiCad footprint model 路径本地化翻译引
号段（`$"..."` 式段）形态完整性披露 +
板框标注重复 font 节点内部完整性披露 +
check3 anchor oval 与 gr_rect NW 偏移舌
形 gap（oval×gr_rect 四向闭合），三面
实质复核。
