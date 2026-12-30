# Round ZA 报告（queue H step 280）

基线 `61cea5c`，代码提交 `393d410`（5 文件
+658/−8），本报告为第二提交。提交版树为
`git archive 393d410`。

## 1. footprint model 路径段首右方括号形态

合成探针证明真洞并修复：段首右方括号
（`]a.step`、`dir/]a/b.step`、`]model.step`）
此前零计数静默（YY 只扩段首右括号、YZ 段首
竖线已由 XS 非法字符账逐字计）；现并入段首
字符合并账逐段计一（多右方括号仍一、两段段
首共二），段内/全角右方括号合法，段首空格/
连字符后右方括号只入既有段首账不双计，段首
竖线后右方括号只入 XS 非法字符账
（`|]a.step` 一）、右方括号后竖线两账叠加
共二（防双计口径同 YZ）。与盘符/变量邻接/
扩展名/混合分隔符/`%VAR%`/glob 字符类逐项
叠加（`[]].step` 字符类一、`]a[bc].step`
两账共二），重复 model 逐个判。只入披露账、
非 finding。既有期望无更新。README 账目枚
举补右方括号口径，YJ glob 注释孤 `]` 口径
同步收窄为段内孤 `]` 合法。

## 2. 板框标注重复 render_cache 节点

合成探针复核结论：现行口径无静默洞，本轮为
sound pin 锁定。gr_text 的 render_cache 重
复第二起逐个计一入 `board_edge_unknown_count`，
内部照核叠加：重复合法一、三重复二、重复空
render_cache 共三、重复缺角度/多余 token/
角度畸形共二、重复数值/空串文本合法只计重
复一；单空 render_cache 二（文本/角度槽各
一）、缺 render_cache 必备性一对照。跨
fp_text/fp_text_box/dimension 嵌套 gr_text
同账，gr_text_box 直挂重复逐个计一，
dimension 直挂 render_cache 本身计一（无
直挂槽口径）、直挂重复共二，footprint
property 无 render_cache 槽逐个计一入
footprint 账（单/空一、重复二，内部不深
核），非 Edge.Cuts 重复不计数不计条数。对
照 YI 重复 stroke 曾整段静默真洞，重复
render_cache 面已计、无代码改动，pin 防重
复判定漂移。既有期望无更新。

## 3. anchor rect × gr_arc NE 偏移

几何精确 pin（几何同 XP 面：矩锚 30x10 +
NE 偏移四分之一弧 center (30,20) r10 描边
宽 2 fill solid，实心扇区在圆心 NW 象限；
本轮同 YV/YW/YX/YY/YZ 精确口径补 XP 弱断
言）：内存元素精确二十（矩 Polygon + 两端
帽 Circle + 扇区十七 Polygon，非 `els[3:]`
空真空断言），西/北端帽舌心、对角外壁舌
心、矩东/西/北/南舌心精确 0.5，圆心/扇区
内舌精确 -2，rect 判别探针锚角舌心 (15,5)
精确 -2（oval 锚则正小量，见 YZ）；fill
none 精确十九元素、圆心舌距弧带内缘约
6.99 区间对照；宽描边 4 西舌外移精确二十
元素、零宽 solid 二元素，旋转 90° 精确二
十元素、弧随转至 NW。元素 type 序/端帽/矩
外廓逐项断言，文件解析同 mm 几何（size
0.762x0.254、弧三点与描边宽 0.0508）零
unknown、精确二十元素并补包围盒
-15..31/-5..31 与端帽几何断言。

## 4. 追加残留与附注处置

YZ 交叉验证窄残留一项落地：README 测试计
数补实测日期/口径注一句（2026-12-30 逐脚
本 plain runner 实测、计数按 test_ 函数定
义口径与各脚本 __main__ 调用表一致）。
Discovery DeepSeek 席 XZ–YA 批三指控先在
现行 HEAD 探针核实、均不成立、固化 pin 防
漂移（随代码提交）：fp_text 零 scalar 只计
一不双计（类型/文本双缺仍一）、gr_text_box
零 scalar 已披露计一、非字符串文本 scalar
不存在于 sexpr 原子（42 与引号 "42" 同为字
符串、纯数值文本合法零计，值域核照跑、零宽
字符计一）。YZ 附注处置：
test_pad_hole_geometry 定义 9 个 test_ 函
数、__main__ 调用表此前只跑 8 个，现补跑
test_line_envelope_crossing_inner_copper_ring_is_a_short
（单独探针先行通过），打印改 9，计数口径与
定义一致。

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
coverage audit 72 真跑、pad_hole_geometry
9 自本轮全跑）：check1 51 / check2 69 /
check3 203→204 / check4 132 / kicad
257→259，总函数 924→927。结案门：提交版
树 `git archive 393d410` 解包 52 字符等长
路径复跑全套全 rc=0，验证树已清理。

## 6. ZB 提案

KiCad footprint model 路径段首单引号形态
（引号式段首）完整性披露 + 板框标注重复
hide 节点内部完整性披露 + check3 anchor
rect 与 gr_arc NW 偏移舌形 gap 精确 pin
（同 YV/YW/YX/YY/YZ/ZA 精确口径补弱断
言），三面实质复核。
