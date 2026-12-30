# Round YL 报告（queue H step 265）

基线 `1157483`，代码提交 `524fd4e`（4 文件
+516/−9，含 YK 交叉残留处置），
本报告为第二提交。提交版树为
`git archive 524fd4e`。

## 1. footprint model 路径命令替换段形态

合成证明改前真洞：`` `pwd`/a.step ``、
`` model`x`.step ``、`` dir/`cmd`/a.step ``
反引号命令替换形态与合法字面段同零计数
静默（YK 只扩花括号展开）；命令替换在
shell/构建工具链中被执行展开、KiCad 内
不展开，字面反引号文件名跨工具不可复
现。`$(...)` 形态改前已由变量扫描裸 `$`
账逐个计一（`$(pwd)/a.step`、算术
`$((1+2))`、空 `$()`、未闭合
`$(unclosed` 同计一，嵌套逐个 `$` 计），
本轮 pin 不双计。

现剥离 scheme/盘符后的路径逐对反引号
计一入 `footprint_unknown_count`：空对
照计，多对逐项叠加（贪婪配对），对内含
分隔符照计；未闭合单反引号、转义
`` \` `` 字面形态、全角反引号合法不收
紧（shell 同口径不展开，转义形态既有
绝对/混合空段账照计、反引号账不叠
加）。两形态嵌套/并列逐项叠加
（`$(echo `x`)` 裸 `$` 一与反引号一共
二）。与既有各账逐项叠加不合并（盘符/
协议/上跳/UNC/扩展名/段首/变量邻接；
保留名带命令替换主干非保留名只计替换
一）。只入披露账、非 finding。既有期望
无更新（限定：本面无既有反引号用例，
`$(...)` 期望不变）。

## 2. 板框标注重复 render_cache 节点内部

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。重复
render_cache 第二起逐个计一入
`board_edge_unknown_count`，内部畸形/
必备性照核叠加不合并（WI 重复内部照
核、XM 重复逐个判、XQ 必备性既有口
径）：单全形态零计、重复合法一、三重复
二、重复空 render_cache 共三、重复畸
形角度共二、缺 render_cache 必备性计
一；跨 gr_text/fp_text/gr_text_box/
fp_text_box/dimension 嵌套 gr_text 同
账，非 Edge.Cuts 不计数不计条数。
footprint property 的 render_cache 非
合法子节点：单挂计 footprint 账一、重
复共二、坏内部同计一（内部不深核，口
径明示），板框账不计。对照 YI 重复
stroke 曾整段静默真洞，render_cache
面已计、无代码改动，pin 防重复判定漂
移。既有期望无更新。

## 3. anchor oval × gr_circle NW 偏移

几何 sound pin 锁定（XM 为同锚同图元
NE 面、XG 为 SW 面、YK 为同锚 gr_arc
NW 面，本轮 NW 镜像防方向符号漂移）：
横胶囊 30x10 + NW 偏移圆盘 center
(-21.5,11.5) r5 描边宽 2 fill solid。
实心外缘 r6、舌探针半径 2：北/西/NW
对角舌心与胶囊底/东端帽舌心精确 0.5；
盘心实心负 gap（fill none 环心舌 2.0
对照）；宽描边 4 北舌外移、零宽 solid
仍成盘 r5，旋转 90° 盘随转至 SW、胶
囊转竖。元素 type/盘心/半径/包围盒逐
项断言，文件解析零 unknown、二元素。

## 4. YK 交叉验证窄残留

三项落地：未闭合 `{` 改逐字继续扫描
（此前 break 使 `{a,b{c,d}.step`、
`{{a,b}.step` 内层展开组漏计零计，现未
闭合本体字面合法不计、内层闭合组照计
一，pin 入 YK 用例表）；变量体内展开组
口径明示（豁免只限紧跟 `$` 的 `{` 本
体，`${{a,b}}`/`${FOO{a,b}}` 体内组与
畸形变量账叠加各共二，`${FOO,bar}` 无
内组只计一不双计，pin 同入）；范围端点
`+` 前缀口径限定（bash `{+1..9}`/
`{1..+9}`/`{a..z..+2}` 照常展开、整数
端点/步长 `+` 前缀照计一，此前只认
`-` 前缀漏计；字母端点 `{+a..z}` bash
不展开、字面合法零计，`+` 只限整数形
态，pin 同入）。

Discovery DeepSeek 席 YJ–YK 批三条
minor 同轮落地：README 账目枚举补花括
号展开账与直挂 width/stroke 并存账；
花括号范围正则收窄混合端点
`{a..5}`/`{5..a}` 与字母范围步长
`{a..z..2}` 不计（字母范围只认无步长、
步长只认整数范围，`{a..z..2}` 期望一
更新注明，pin 入 YK 用例表）；check3
内存路径补元素数精确断言（YL 本体与
XG 同类用例），glob/花括号 expect-
nonzero 循环补 `pads == 1` 断言。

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
51 / check2 69 / check3 188→189 /
check4 132 / kicad 227→229，总函数
879→882。结案门：提交版树
`git archive 524fd4e` 解包 52 字符等长
路径复跑全套全 rc=0，验证树已清理。

## 6. YM 提案

KiCad footprint model 路径进程替换段
（`<(...)` 式段）形态完整性披露 + 板框
标注重复 hide 节点内部完整性披露 +
check3 anchor oval 与 gr_circle SE 偏
移舌形 gap，三面实质复核。
