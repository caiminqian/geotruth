# Round YO 报告（queue H step 268）

基线 `175e472`，代码提交 `742ec14`（5 文件
+482/−9，含 Discovery Qwen 席 YJ–YK 批与
YN 交叉验证窄残留处置），本报告为第二提
交。提交版树为 `git archive 742ec14`。

## 1. footprint model 路径本地化翻译引号段形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。`$"..."` 的 `$` 非
`${NAME}` 形态、由 XJ 裸 `$` 账计一，双
引号为 Windows 非法字符、由 XS 非法字符
账逐字计（`a"b.step` 计一、`""a.step`
计二）；闭合引号落在扩展名后时 `step"` 非
白名单扩展名另计一（`$"a.step"` 共四 =
裸 `$` 一 + 双引号二 + 扩展名一），引号在
扩展名前共三（`$"a".step`/`$"dir"/a.step`）。
未闭合/空引号同账，转义序列字面形态不认
本地化引号转义语义（反斜杠为分隔符、段界
与扩展名账照计），引号内单引号字面合法，
全角 `$`/全角引号字面合法对照，并列/嵌套
逐个裸 `$` 计，与盘符/段首/变量邻接/内部
非普通空白/首尾空白逐项叠加，重复 model
逐个判。与 YL `$(...)`/YM `<(...)`/YN
`$'...'` 同理不双计形态账。只入披露账、非
finding。既有期望无更新。README 账目枚举
补本地化翻译引号口径，kicad.py 裸 `$` 注
释就近固化。

## 2. 板框标注重复 font 节点内部

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 重复第
二起逐个计一入 `board_edge_unknown_count`，
内部必备槽/值域照核叠加（WB effects 重复
内部照核既有口径）：重复合法一、三重复二、
重复畸形 face 共二、重复畸形 size 共三
（两槽逐槽计）、空 font 重复叠加必备一、
重复嵌套 face 内部必备槽全缺共八；直挂
font 非合法子节点逐个计一、内部不深核；缺
font 必备性计一对照。跨 gr_text/fp_text/
gr_text_box/fp_text_box/dimension 嵌套
gr_text 同账，footprint property 入
footprint 账，非 Edge.Cuts 不计数不计条
数。对照 YI 重复 stroke 曾整段静默真洞，
font 面已计、无代码改动，pin 防重复判定漂
移。既有期望无更新。

## 3. anchor oval × gr_rect NW 偏移

几何 sound pin 锁定（XK NE、XF SW、YN
SE，本轮 NW 闭合 oval×gr_rect 四向、防方
向符号漂移）：横胶囊 30x10 + NW 偏移矩
(-26.5,6.5)..(-16.5,16.5) 描边宽 2 fill
solid。实心外廓 -27.5..-15.5/5.5..17.5，
舌探针半径 2：北/西舌心与胶囊底/东端帽
舌心精确 0.5；块心实心负 gap（fill none
腔心舌 2.0 对照）；宽描边 4 北舌外移、零
宽 solid 仍成块，旋转 90° 块随转至 SW、
胶囊转竖。元素 type/包围盒逐项断言，文件
解析零 unknown、二元素，文件尺寸与内存口
径同 mm 值，文件探针元素按包围盒宽定位不
依赖顺序。

## 4. Qwen YJ–YK 批与 YN 交叉验证窄残留

Qwen 批三项：check3 oval 锚判别探针舌心
(15,5) 补入 YI/YJ/YK 同类用例与本轮 NW
用例（解析 gap sqrt(50)-7=0.071068，胶
囊多边形采样实测约 0.090，断言正小量区
间；矩锚则 -2，正负判别锚形）；YK 注释扇
区 SE→NE 修正（弧端点东/北、扇区在圆心
NE 象限）、旋转端帽南/西标签核对修正为
北/西（旋转后帽心 (-20,-20)/(-30,-30)
相对圆心 (-20,-30) 为北/西）；coverage
audit 72 对账表述降为计数对账（只核收集
数、不核名字集，注释明示）。BUG1 未闭合
break 已 YL 修、BUG2 f-string 转义误读不
成立、BUG6 README 索引已 YL 补，均不在本
轮重开。YN 残留三项：新增测试前三空行收
敛两空行（YN/YO 两文件四处）；README
ANSI-C 枚举补中间段 `$'dir'/a.step` 同计
一口径；文件探针 fels 按包围盒宽定位加固。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无 malformed/
unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 191→192 / check4 132 /
kicad 233→235，总函数 888→891。结案门：
提交版树 `git archive 742ec14` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YP 提案

KiCad footprint model 路径算术展开段
（`$((...))` 式段）形态完整性披露 + 板框
标注 font 内重复 size 节点内部完整性披露 +
check3 anchor oval 与 gr_poly NW 偏移舌形
gap，三面实质复核。
