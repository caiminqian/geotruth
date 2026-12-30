# Round YT 报告（queue H step 273）

基线 `fb83ed1`，代码提交 `dabeff8`（4 文件
+510/−8，含 YS 交叉验证窄残留处置），本报
告为第二提交。提交版树为
`git archive dabeff8`。

## 1. footprint model 路径快速替换段首形态

合成探针证明真洞并修复：段首脱字符
（`^old^new.step`、`dir/^old^new/a.step`、
`^model.step`）此前与合法段内脱字符
（`a^b.step`、`dir/a^b.step`）同零计数静默
（YS 只扩段内 `!^`）——段首脱字符在交互
shell 中为快速替换记号、脚本工具链中易被展
开改写。现并入段首字符合并账逐段计一入
`footprint_unknown_count`：多脱字符仍一、
目录段/尾段同口径、两段段首共二；段内/全
角脱字符合法，段首连字符后脱字符只入段首
账不双计（`-^a.step` 仍一），路径首空白与
段首脱字符两账叠加共二。与盘符/变量邻接/
扩展名/混合分隔符/`%VAR%` 本体与前邻接逐
项叠加，重复 model 逐个判。只入披露账、非
finding。既有期望无更新（无既有用例段首脱
字符）。README 账目枚举补快速替换口径。

## 2. 板框标注 font 内重复 line_spacing 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的
line_spacing 重复第二起逐个计一入
`board_edge_unknown_count`，值域照核叠加：
重复合法一、三重复二、重复零/负值/文本/多
余 token/空/嵌套 token 共二；缺
line_spacing 必备性计一、单零/单负值计一
对照；重复 font 与重复 line_spacing 叠加
照计（两 font 均重复共三）。直挂 font 非合
法子节点逐个计一、内部不深核。跨
gr_text/fp_text/gr_text_box/fp_text_box/
dimension 嵌套 gr_text 同账，footprint
property 入 footprint 账，非 Edge.Cuts 不
计数不计条数。对照 YI 重复 stroke 曾整段静
默真洞，font 内 line_spacing 面已计、无代
码改动，pin 防重复判定漂移（同 YO 重复
font/YP 重复 size/YQ 重复 thickness/YR
重复 bold/YS 重复 italic 面对照）。既有期
望无更新。

## 3. anchor rect × gr_circle NW 偏移

几何 sound pin 锁定（XO 为同锚同图元 NE
面、YL 为 oval 锚同图元 NW 面、YS 为同锚
gr_poly NW 面，本轮 NW 镜像防方向符号漂
移）：矩锚 30x10 + NW 偏移圆盘 center
(-21.5,11.5) r5 描边宽 2 fill solid。实心
外缘 r6，舌探针半径 2：北/西/NW 对角舌心
与矩锚底/东舌心精确 0.5；盘心实心精确 -2
（fill none 环心舌 2.0 对照）；宽描边 4 北
舌外移、原舌心精确 -0.5，零宽 solid 仍成
盘 r5，旋转 90° 盘随转至 SW、矩锚转
10x30。矩判别探针锚角舌心 (-15,5) 精确
-2（oval 锚则正小量）。元素 type/盘心/半
径/包围盒逐项断言，文件解析零 unknown、二
元素并补包围盒/盘心/半径几何断言，文件尺
寸与内存口径同 mm 值。

## 4. 追加窄残留

YS 交叉验证两项全落地：`("a!^",2)` 注释明
示第二项为无扩展名账（非 `!^` 双计）；
`!^!^.step` 段首一与段内一共二口径注释明
示并补 pin（探针实测共二）。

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
check2 69 / check3 196→197 / check4 132 /
kicad 243→245，总函数 903→906。结案门：
提交版树 `git archive dabeff8` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YU 提案

KiCad footprint model 路径等号展开段首形态
（`=cmd` 式段首）完整性披露 + 板框标注
font 内重复 color 节点内部完整性披露 +
check3 anchor rect 与 gr_circle SE 偏移舌
形 gap（四向闭合），三面实质复核。
