# Round YQ 报告（queue H step 270）

基线 `9ca9627`，代码提交 `9f24ba3`（4 文件
+528/−17，含 YP 交叉验证与 Discovery Kimi
席 YH–YI 批窄残留处置），本报告为第二提
交。提交版树为 `git archive 9f24ba3`。

## 1. footprint model 路径旧式算术段形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。`$[...]` 的 `$` 非
`${NAME}` 形态、由 XJ 裸 `$` 账逐个计一，
闭合 `[...]` 段内另由 YJ glob 字符类账逐
类计一，两账叠加共二（与 YP `$((...))`
括号字面合法只计裸 `$` 一相对照，方括号
另有字符类账不合并）；段首/中间段/扩展名
前同账，扩展名非白名单另计一叠加，全角
`$` 只计字符类一。未闭合/空类/类内分隔符
跨段不成类只计裸 `$` 一（字符类未成类字
面合法，YJ 口径）；并列共四、嵌套外层类
一 + 裸 `$` 二共三，内含裸变量另计一、合
法 `${NAME}` 不计但邻接账照计
（`$[ ${FOO} ]` 共四）。与盘符/段首/变量
邻接/内部制表/首尾空白/混合分隔符逐项叠
加，重复 model 逐个判。只入披露账、非
finding。既有期望无更新。README 账目枚举
补旧式算术口径，kicad.py 裸 `$` 注释就近
固化。

## 2. 板框标注 font 内重复 thickness 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的
thickness 重复第二起逐个计一入
`board_edge_unknown_count`，单槽值域照核
叠加：重复合法一、三重复二、重复零合法只
计重复一（thickness 非负零合法，与 size
双正数区分）、重复负值/文本/空/多余 token
共二；缺 thickness 必备性计一对照；重复
font 与重复 thickness 叠加照计（两 font
均重复 thickness 共三）。直挂 font 非合法
子节点逐个计一、内部不深核。跨 gr_text/
fp_text/gr_text_box/fp_text_box/dimension
嵌套 gr_text 同账，footprint property 入
footprint 账，非 Edge.Cuts 不计数不计条
数。对照 YI 重复 stroke 曾整段静默真洞，
font 内 thickness 面已计、无代码改动，pin
防重复判定漂移（同 YO 重复 font/YP 重复
size 面对照）。既有期望无更新。

## 3. anchor oval × gr_poly SE 偏移

几何 sound pin 锁定（XJ NE、XC SW、YP
NW，本轮 SE 闭合 oval×gr_poly 四向）：横
胶囊 30x10 + SE 偏移方块 gr_poly 四点
(16.5,-16.5)..(26.5,-6.5) 描边宽 2 fill
solid。实心外廓 15.5..27.5/-17.5..-5.5，
舌探针半径 2：南/东舌心与胶囊顶/西端帽
舌心精确 0.5；块心实心负 gap（fill none
腔心舌 2.0 对照）；宽描边 4 南舌外移、零
宽 solid 仍成块，旋转 90° 块随转至 NE。
oval 判别探针舌心 (15,5) 正小量区间（矩
锚则 -2）。元素 type 有序断言（十元素），
文件解析零 unknown、十元素并补 type 序与
整体 bbox -15..27.5/-17.5..5 几何断言，
文件尺寸与内存口径同 mm 值。

## 4. YP 交叉与 Kimi YH–YI 批窄残留

YP 交叉验证两项：YP 重复 model 分支补
scan 键一致 + `len(board.pads)==1` 断言
（YQ 重复分支同口径补齐）；YP 文件探针补
元素 type 序与整体 bbox -27.5..15/
-5..17.5 几何断言。Discovery Kimi 席
YH–YI 批两项：ROUND_YI_REPORT.md kicad
计数经核已为 221→223（与 YH 219→221、
总函数 870→873 一致，指控所指 219→221
不在该文件，无需更正）；YH/YI check3 十处
负 gap 断言改精确值（圆心/扇区内/宽描边/
零宽/旋转舌心实测均为 -2.0，舌探针全落
实心内，断言 `abs(gap + 2.0) < 1e-9`）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 193→194 / check4 132 /
kicad 237→239，总函数 894→897。结案门：
提交版树 `git archive 9f24ba3` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YR 提案

KiCad footprint model 路径历史展开段
（`!!`/`!$` 式段内形态）完整性披露 + 板框
标注 font 内重复 bold 节点内部完整性披露
+ check3 anchor rect 与 gr_poly SE 偏移舌
形 gap，三面实质复核。
