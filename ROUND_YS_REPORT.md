# Round YS 报告（queue H step 272）

基线 `bf284a7`，代码提交 `d7411ed`（4 文件
+566/−12，含 Discovery Qwen YF–YG 批与 YR
交叉验证窄残留处置），本报告为第二提交。
提交版树为 `git archive d7411ed`。

## 1. footprint model 路径历史替换段内形态

合成探针证明真洞并修复：段内 `!^`
（`a!^b.step`、`dir/a!^b.step`、
`echo!^.step`）此前与合法段内单 `^`/单感叹
号同零计数静默（YR 只扩 `!!`）——`!^` 为历
史首参记号、段内出现同样被展开改写。现与
`!!` 同一非重叠扫描逐处计一入
`footprint_unknown_count`：`a!^!^` 两处、
`a!^^` 一处，`a!!^` 只计 `!!` 一处不双计
（扫描逐字消耗）；段首 `!^`/`!!^` 只入段首
账不双计（仍一），段首连字符后 `!^` 照计段
内一（`-!^.step` 共二）；段内单 `^`、全角感
叹号合法。与盘符/变量邻接/扩展名/混合分隔
符/尾随空格逐项叠加，重复 model 逐个判。只
入披露账、非 finding。既有期望无更新（无既
有用例含段内 `!^`）。README 账目枚举补历史
替换口径。

## 2. 板框标注 font 内重复 italic 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的
italic 重复第二起逐个计一入
`board_edge_unknown_count`，值域照核叠加：
重复合法一、三重复二、重复畸形 token/多余
token/数值/嵌套 token 共二；裸
`(italic)`/`(bold)` 为 KiCad 合法标志写出
（WB fixture 明示）零计、重复裸标志只计重复
一；缺 italic 必备性计一对照；重复 font 与
重复 italic 叠加照计（两 font 均重复 italic
共三）。直挂 font 非合法子节点逐个计一、内
部不深核。跨 gr_text/fp_text/gr_text_box/
fp_text_box/dimension 嵌套 gr_text 同账，
footprint property 入 footprint 账，非
Edge.Cuts 不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，font 内 italic 面已
计、无代码改动，pin 防重复判定漂移（同 YO
重复 font/YP 重复 size/YQ 重复 thickness/
YR 重复 bold 面对照）。既有期望无更新。

## 3. anchor rect × gr_poly NW 偏移

几何 sound pin 锁定（XS NE、XA SW、YR SE，
本轮 NW 镜像防方向符号漂移，rect×gr_poly
四向闭合；YP 为 oval 锚同图元 NW 面对照）：
矩锚 30x10 + NW 偏移方块 gr_poly 四点
(-26.5,6.5)..(-16.5,16.5) 描边宽 2 fill
solid。实心外廓 -27.5..-15.5/5.5..17.5，舌
探针半径 2：北/西舌心与矩锚底/东舌心精确
0.5；块心实心精确 -2（fill none 腔心舌
2.0 对照）；宽描边 4 北舌外移、原舌心精确
-0.5，零宽 solid 仍成块，旋转 90° 块随转至
SW、矩锚转 10x30。矩判别探针锚角舌心
(-15,5) 精确 -2（oval 锚则正小量）。元素
type 有序断言（十元素），文件解析零
unknown、十元素并补 type 序与整体 bbox
-27.5..15/-5..17.5 几何断言，文件尺寸与内
存口径同 mm 值。

## 4. 追加窄残留

Discovery Qwen 席 YF–YG 批两项与 YR 交叉验
证两项全落地：YG check3 文件解析元素数
`>2` 弱断言改精确计数+类型序（文件三十元
素、内存二十元素），扇区 `els[3:]` 空真空
断言一并修（内存全类型序断言）；fill 重复
分支经核已显式 isinstance 判定（YH 落地、
首/重复两分支同口径，不靠 str() 强转），补
重复数值 token `(fill none) (fill 42)` 共二
pin 锁定；YR 表补段首空格+`!!` 组合 pin
（` !!.step` 段首空格一与段内 `!!` 一共
二）；`!!!!x` 段首连串整串口径注释明示
（四连整串只入段首账一、不按两处 `!!` 计，
段内扫描自连串末起）并补 pin。

## 5. 零案例对账与测试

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
check2 69 / check3 195→196 / check4 132 /
kicad 241→243，总函数 900→903。结案门：
提交版树 `git archive d7411ed` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（首试 53 字符路径 report_html 确定性字节
假 FAIL、改 52 字符后全绿，属已知等长口
径）。

## 6. YT 提案

KiCad footprint model 路径快速替换段首形态
（`^old^new` 式段首）完整性披露 + 板框标注
font 内重复 line_spacing 节点内部完整性披露
+ check3 anchor rect 与 gr_circle NW 偏移舌
形 gap，三面实质复核。
