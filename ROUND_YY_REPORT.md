# Round YY 报告（queue H step 278）

基线 `235c50f`，代码提交 `5daa1f3`（4 文件
+530/−7），残留提交 `ae95da7`（2 文件
+2/−4，YX 交叉验证窄残留），本报告为第三
提交。提交版树为 `git archive 5daa1f3`。

## 1. footprint model 路径段首右括号形态

合成探针证明真洞并修复：段首右括号
（`)a.step`、`dir/)a/b.step`、`)model.step`）
此前与合法段内右括号（`a)b.step`、
`dir/a)b.step`）同零计数静默（YX 只扩段首
&）——段首右括号在 shell/构建工具链中为子
shell/分组闭合记号、易被解析截断改写。现
并入段首字符合并账逐段计一入
`footprint_unknown_count`：多右括号仍一、
目录段/尾段同口径、两段段首共二；段内/全
角右括号合法，段首连字符后右括号只入段首
账不双计（`-)a.step` 仍一），路径首空白与
段首右括号两账叠加共二。与盘符/变量邻接/
扩展名/混合分隔符/`%VAR%` 本体与前邻接逐
项叠加，重复 model 逐个判。只入披露账、非
finding。既有期望无更新（无既有用例段首右
括号）。README 账目枚举补右括号口径（段内
右括号合法明示）。

## 2. 板框标注重复 layer 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。gr_text 的 layer 重复第
二起逐个计一入 `board_edge_unknown_count`，
内部照核叠加：重复合法一、三重复二、重复
空 layer 共二、重复空串共二、重复数值
token 共二、重复多余 token 共二、重复嵌套
token 共二；单畸形/缺 layer 不入板框账不计
条数（layer 门口径对照），非 Edge.Cuts 首
层后重复 Edge.Cuts 照计一。跨 fp_text/
dimension 嵌套 gr_text 同账，gr_text_box/
dimension 直挂 layer 重复逐个计一（dimension
重复畸形共二），footprint property 入
footprint 账（重复畸形共二），非 Edge.Cuts
重复不计数不计条数。对照 YI 重复 stroke 曾
整段静默真洞，重复 layer 面已计、无代码改
动，pin 防重复判定漂移。既有期望无更新。

## 3. anchor oval × gr_arc SW 偏移

几何精确 pin（几何同 YJ 面：横长胶囊 30x10
+ SW 偏移四分之一弧 center (-30,-20) r10 描
边宽 2 fill solid，实心扇区在圆心 SE 象
限；本轮同 YV/YW/YX 精确口径补 YJ 弱断
言）：内存元素精确二十（胶囊 Polygon + 两
端帽 Circle + 扇区十七 Polygon，非 `els[3:]`
空真空断言），东/南端帽舌心、对角外壁舌
心、胶囊东/西/北/南舌心精确 0.5，圆心/扇
区内舌精确 -2，oval 判别探针锚角舌心
(-15,-5) 正小量（rect 锚则精确 -2）；fill
none 精确十九元素、圆心舌距弧带内缘约
6.99 区间对照；宽描边 4 东舌外移精确二十
元素、零宽 solid 二元素，旋转 90° 精确二
十元素、弧随转至 SE。元素 type 序/端帽/胶
囊外廓逐项断言，文件解析同 mm 几何（size
0.762x0.254、弧三点与描边宽 0.0508）零
unknown、精确二十元素并补包围盒
-31..15/-31..5 与端帽几何断言（非只计数烟
雾断言）。

## 4. 追加窄残留

YX 交叉验证窄残留两项全落地（残留提交
`ae95da7`）：ROUND_YX_REPORT.md L97 乱码字
修为「重复」（板框标注重复 layer）；段首 &
注释重复尾句（计数循环合并句）删一处。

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
check2 69 / check3 201→202 / check4 132 /
kicad 253→255，总函数 918→921。结案门：
提交版树 `git archive 5daa1f3` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（首试 51 字符路径 report_html 确定性假
FAIL、改 52 后全绿，已知等长口径）。

## 6. YZ 提案

KiCad footprint model 路径段首竖线形态（管
道式段首）完整性披露 + 板框标注重复
effects 节点内部完整性披露 + check3 anchor
oval 与 gr_arc NE 偏移舌形 gap 精确 pin
（同 YV/YW/YX/YY 精确口径补 XR 弱断言），
三面实质复核。
