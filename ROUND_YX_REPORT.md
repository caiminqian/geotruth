# Round YX 报告（queue H step 277）

基线 `c350bd5`，代码提交 `981cbd0`（4 文件
+510/−7），残留提交 `8e9430f`（2 文件
+11/−5，YW 交叉验证窄残留），本报告为第三
提交。提交版树为 `git archive 8e9430f`。

## 1. footprint model 路径段首 & 形态

合成探针证明真洞并修复：段首 &
（`&a.step`、`dir/&a/b.step`、`&model.step`）
此前与合法段内 &（`a&b.step`、
`dir/a&b.step`、`a&&b.step`）同零计数静默
（YW 只扩段首分号）——段首 & 在 shell/构建
工具链中为后台执行/命令分隔记号、易被解析
截断改写。现并入段首字符合并账逐段计一入
`footprint_unknown_count`：多 & 仍一、目录
段/尾段同口径、两段段首共二；段内/全角 &
合法，段首连字符后 & 只入段首账不双计
（`-&a.step` 仍一），路径首空白与段首 & 两
账叠加共二。与盘符/变量邻接/扩展名/混合分
隔符/`%VAR%` 本体与前邻接逐项叠加，重复
model 逐个判。只入披露账、非 finding。既有
期望无更新（无既有用例段首 &）。README 账
目枚举补 & 口径（段内 & 合法明示）。

## 2. 板框标注重复 uuid 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。gr_text 的 uuid 重复第二
起逐个计一入 `board_edge_unknown_count`，内
部照核叠加：重复合法一、三重复二、重复空
uuid 共二、重复空串共二、重复数值 token 共
二、重复多余 token 共二、重复嵌套 token 共
二；单畸形计一、缺 uuid 必备性计一对照。跨
fp_text/dimension 嵌套 gr_text 同账，
gr_text_box/dimension 直挂 uuid 重复逐个计
一（dimension 重复畸形共二），footprint
property 入 footprint 账（重复畸形共二），非
Edge.Cuts 不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，重复 uuid 面已计、无
代码改动，pin 防重复判定漂移。既有期望无
更新。

## 3. anchor oval × gr_arc NW 偏移

几何精确 pin（几何同 YK 面：横长胶囊 30x10
+ NW 偏移四分之一弧 center (-30,20) r10 描
边宽 2 fill solid，实心扇区在圆心 NE 象
限；本轮同 YV/YW 精确口径补 YK 弱断言）：
内存元素精确二十（胶囊 Polygon + 两端帽
Circle + 扇区十七 Polygon，非 `els[3:]` 空
真空断言），东/北端帽舌心、对角外壁舌心、
胶囊东/西/北/南舌心精确 0.5，圆心/扇区内
舌精确 -2，oval 判别探针锚角舌心 (-15,5)
正小量（rect 锚则精确 -2）；fill none 精确
十九元素、圆心舌距弧带内缘约 6.99 区间对
照；宽描边 4 东舌外移精确二十元素、零宽
solid 二元素，旋转 90° 精确二十元素、弧随
转至 SW。元素 type 序/端帽/胶囊外廓逐项断
言，文件解析同 mm 几何（size 0.762x0.254、
弧三点与描边宽 0.0508）零 unknown、精确二
十元素并补包围盒 -31..15/-5..31 与端帽几
何断言（非只计数烟雾断言）。

## 4. 追加窄残留

YW 交叉验证窄残留两项全落地（残留提交
`8e9430f`）：%VAR% 前邻接 % 豁免正则预编译
为模块常量 `_MODEL_ENV_VAR_CLOSED_RE`（名字
字符集与本体共用 `_MODEL_ENV_VAR_NAME` 不漂
移，行为不变）；`(";a", 2)` 注释明示第二项
为无扩展名账。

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
check2 69 / check3 200→201 / check4 132 /
kicad 251→253，总函数 915→918。结案门：
提交版树 `git archive 8e9430f` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YY 提案

KiCad footprint model 路径段首右括号形态
（子 shell 闭合式段首）完整性披露 + 板框标
注重重复 layer 节点内部完整性披露 + check3
anchor oval 与 gr_arc SW 偏移舌形 gap 精确
pin（同 YV/YW/YX 精确口径补 YJ 弱断言），
三面实质复核。
