# Round YW 报告（queue H step 276）

基线 `6e99765`，代码提交 `8f95ddc`（4 文件
+568/−14，含两批追加残留处置），本报告为
第二提交。提交版树为 `git archive 8f95ddc`。

## 1. footprint model 路径段首分号形态

合成探针证明真洞并修复：段首分号
（`;a.step`、`dir/;a/b.step`、`;model.step`）
此前与合法段内分号（`a;b.step`、
`dir/a;b.step`）同零计数静默（YV 只扩段首
左括号）——段首分号在 shell/构建工具链中为
命令分隔记号、易被解析截断改写。现并入段
首字符合并账逐段计一入
`footprint_unknown_count`：多分号仍一、目录
段/尾段同口径、两段段首共二；段内/全角分
号合法，段首连字符后分号只入段首账不双计
（`-;a.step` 仍一），路径首空白与段首分号
两账叠加共二。与盘符/变量邻接/扩展名/混合
分隔符/`%VAR%` 本体与前邻接逐项叠加，重复
model 逐个判。只入披露账、非 finding。既有
期望无更新（无既有用例段首分号）。README
账目枚举补分号口径（段内分号合法明示）。

## 2. 板框标注重复 at 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。gr_text 的 at 重复第二起
逐个计一入 `board_edge_unknown_count`，内部
照核叠加：重复合法一、三重复二、重复畸形
坐标共三、重复空 at 共三、重复多余 token
共二、重复合法角度一、重复超界角度共二、
重复嵌套 token 共二；单畸形计二、缺 at 必
备性计一对照。跨 fp_text/dimension 嵌套
gr_text 同账，gr_text_box/dimension 直挂 at
非合法子节点逐个计一（重复共二），footprint
property 入 footprint 账（重复畸形共三），非
Edge.Cuts 不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，重复 at 面已计、无
代码改动，pin 防重复判定漂移。既有期望无
更新。

## 3. anchor oval × gr_arc SE 偏移

几何精确 pin（几何同 YI 面：横长胶囊 30x10
+ SE 偏移四分之一弧 center (30,-20) r10 描
边宽 2 fill solid，实心扇区在圆心 SW 象
限；本轮同 YV 精确口径补 YI 弱断言）：内存
元素精确二十（胶囊 Polygon + 两端帽 Circle
+ 扇区十七 Polygon，非 `els[3:]` 空真空断
言），西/南端帽舌心、对角外壁舌心、胶囊
东/西/北/南舌心精确 0.5，圆心/扇区内舌精
确 -2，oval 判别探针锚角舌心 (15,-5) 正小
量（rect 锚则精确 -2）；fill none 精确十九
元素、圆心舌距弧带内缘约 6.99 区间对照；
宽描边 4 西舌外移精确二十元素、零宽 solid
二元素，旋转 90° 精确二十元素、弧随转至
NE。元素 type 序/端帽/胶囊外廓逐项断言，
文件解析同 mm 几何（size 0.762x0.254、弧三
点与描边宽 0.0508）零 unknown、精确二十元
素并补包围盒 -15..31/-31..5 与端帽几何断
言（非只计数烟雾断言）。

## 4. 追加窄残留

Qwen YB–YC 批三项全落地（随代码提交
`8f95ddc`）：%VAR% 前邻接 % 豁免收窄为有效
变量闭合 %（`%%%FOO%/a.step` 空名一与本体
一与前邻接一共三，`50%%FOO%/a.step` 空名
扫描优先、FOO% 孤儿闭合不另认变量只计空
名一，相邻双变量 `%FOO%%BAR%/a.step` 前豁
免不变共三）；device_dot_pos 字符偏移与段索
引混用核实（dir_path 未剥离时 lead 个首部分
隔符恰生 lead 个空段，`////./a.step` 点段
pos=4=lead 豁免共二、次点段照计
`////././a.step` 共三，判别 fixture 入
test）；`${9}` 数字首名口径注释明示（合法变
量形态零计，与 %VAR% 名首须字母/下划线分
账，pin 入表）。

YV 交叉验证窄残留两项全落地（随代码提
交）：test_kicad YV 既有期望注释修正为一处
更新（YP `((1)).step` 原零计、现段首左括号
入账计一）；README 左括号段首/段内区分一
句（段内左括号合法明示，分号同口径）。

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
check2 69 / check3 199→200 / check4 132 /
kicad 249→251，总函数 912→915。结案门：
提交版树 `git archive 8f95ddc` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YX 提案

KiCad footprint model 路径段首 & 形态（后台
执行式段首）完整性披露 + 板框标注重复 uuid
节点内部完整性披露 + check3 anchor oval 与
gr_arc NW 偏移舌形 gap 精确 pin（同 YV/YW
精确口径补 YK 弱断言），三面实质复核。
