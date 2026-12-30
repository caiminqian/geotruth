# Round YV 报告（queue H step 275）

基线 `74dbe6c`，代码提交 `50142fb`（4 文件
+562/−11，含 YU 交叉验证窄残留处置），本
报告为第二提交。提交版树为
`git archive 50142fb`。

## 1. footprint model 路径段首左括号形态

合成探针证明真洞并修复：段首左括号
（`(a.step`、`dir/(a/b.step`、
`(model.step`）此前与合法段内左括号
（`a(b.step`、`dir/a(b.step`）同零计数静默
（YU 只扩段首等号）——段首左括号在 shell
中为子 shell/数组记号、脚本工具链中易被解
析改写。现并入段首字符合并账逐段计一入
`footprint_unknown_count`：多左括号仍一、目
录段/尾段同口径、两段段首共二；段内/全角
左括号合法，段首连字符后左括号只入段首账
不双计（`-(a.step` 仍一），路径首空白与段
首左括号两账叠加共二。与盘符/变量邻接/扩
展名/混合分隔符/`%VAR%` 本体与前邻接逐项
叠加，重复 model 逐个判。只入披露账、非
finding。既有期望一处更新：YP
`((1)).step` 原零计（括号字面合法口径），
现段首左括号入账计一，行移入计数表并注
明。README 账目枚举补左括号口径。

## 2. 板框标注 font 内重复 face 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。effects 内 font 的 face
重复第二起逐个计一入
`board_edge_unknown_count`，值域照核叠加：
重复合法一、三重复二、重复空串/裸 face/数
值/嵌套 token/多余 token 共二；缺 face 必
备性计一、单空串计一对照；重复 font 与重
复 face 叠加照计（两 font 均重复共三）。直
挂 font 非合法子节点逐个计一、内部不深
核。跨 gr_text/fp_text/gr_text_box/
fp_text_box/dimension 嵌套 gr_text 同账，
footprint property 入 footprint 账，非
Edge.Cuts 不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，font 内 face 面已
计、无代码改动，pin 防重复判定漂移（同 YO
重复 font/YP 重复 size/YQ 重复
thickness/YR 重复 bold/YS 重复 italic/YT
重复 line_spacing/YU 重复 color 面对照；
font 内七槽重复面至此闭合）。既有期望无更
新。

## 3. anchor rect × gr_arc SE 偏移

几何精确 pin（几何同 YH 面：矩锚 30x10 +
SE 偏移四分之一弧 center (30,-20) r10 描
边宽 2 fill solid，实心扇区在圆心 SW 象
限；本轮补 YH 弱断言）：内存元素精确二十
（锚 Polygon + 两端帽 Circle + 扇区十七
Polygon，非 `els[3:]` 空真空断言），西/南
端帽舌心、对角外壁舌心、锚西/北舌心精确
0.5，圆心/扇区内舌精确 -2，矩判别探针锚
角舌心 (15,-5) 精确 -2（oval 锚则正小
量）；fill none 精确十九元素、圆心舌距弧带
内缘约 6.99 区间对照；宽描边 4 西舌外移
精确二十元素、零宽 solid 二元素，旋转 90°
精确二十元素、弧随转至 NE。元素 type 序/
端帽/矩外廓逐项断言，文件解析同 mm 几何
（size 0.762x0.254、弧三点与描边宽
0.0508）零 unknown、精确二十元素并补包围
盒 -15..31/-31..5 与端帽几何断言（非 >2
烟雾断言）。

## 4. 追加窄残留

YU 交叉验证三项全落地（随代码提交
`50142fb`）：scheme/UNC 段首等号 pin
（`https://=a.step` scheme 一与段首一共二、
`//server/share/=a.step` UNC 二与段首一共
三）；段首等号保守披露口径注释明示（非等
号展开形态的段首等号亦同计一、不按 =cmd
命令名形态收窄）；YU SE 旋转后盘心/半径/
锚包围盒逐项断言（盘心 (11.5,21.5)、半径
6、包围盒 x-5..5/y-15..15）。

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
check2 69 / check3 198→199 / check4 132 /
kicad 247→249，总函数 909→912。结案门：
提交版树 `git archive 50142fb` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. YW 提案

KiCad footprint model 路径段首分号形态（命
令分隔式段首）完整性披露 + 板框标注重复
at 节点内部完整性披露 + check3 anchor
oval 与 gr_arc SE 偏移舌形 gap 精确 pin
（同 YV 精确口径补 YI 弱断言），三面实质
复核。
