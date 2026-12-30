# Round ZB 报告（queue H step 281）

基线 `6a628d2`，代码提交 `4dccad8`（4 文件
+644/−15），本报告为第二提交。提交版树为
`git archive 4dccad8`。

## 1. footprint model 路径段首单引号形态

合成探针证明真洞并修复：段首单引号
（`'a.step`、`dir/'a/b.step`、`'model.step`）
此前零计数静默（YN 只 pin 裸 $ 账计
$'...'、ZA 只扩段首右方括号）；现并入段首
字符合并账逐段计一（多单引号仍一、两段段
首共二），段内/全角引号合法，段首空格/连
字符后单引号只入既有段首账不双计，段首竖
线后单引号只入 XS 非法字符账（`|'a.step`
一）、单引号后竖线两账叠加共二（`'|a.step`，
防双计口径同 YZ/ZA）。与盘符/变量邻接/扩
展名/混合分隔符/`%VAR%`/glob 字符类/段内
`!!` 逐项叠加，ANSI-C 引号 `$'...'` 段首
为 $、仍只入裸 $ 账不双计（YN 口径不变），
重复 model 逐个判。只入披露账、非 finding。
既有期望二处更新：YN 合法表 `'a.step`/
`''a.step` 原零计、现计一移出合法表（注释
注明）。README 账目枚举补单引号口径。

## 2. 板框标注重复 hide 节点

合成探针复核结论：现行口径无静默洞，本轮为
sound pin 锁定。gr_text effects 内 hide 与
直挂 hide 重复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加：
重复合法一、三重复二、重复畸形值/多余 token
共二、重复裸 hide 合法只计重复一；单畸形
一、裸 hide 零计、effects 缺 hide 必备性一
对照，直挂 hide 不抵 effects 必备性（直挂
一加缺失一共二、直挂重复加缺失共三）。跨
fp_text/fp_text_box/gr_text_box/dimension
嵌套与直挂同账，footprint property effects
内重复畸形入 footprint 账共二、直挂合法零
计、直挂重复计一，非 Edge.Cuts 重复不计数
不计条数。对照 YI 重复 stroke 曾整段静默真
洞，重复 hide 面已计、无代码改动，pin 防重
复判定漂移。既有期望无更新。

## 3. anchor rect × gr_arc NW 偏移

几何精确 pin（几何为 ZA NE 面镜像：矩锚
30x10 + NW 偏移四分之一弧 center (-30,20)
r10 描边宽 2 fill solid，实心扇区在圆心 NE
象限；同 YV/YW/YX/YY/YZ/ZA 精确口径）：
内存元素精确二十（矩 Polygon + 两端帽
Circle + 扇区十七 Polygon，非 `els[3:]` 空
真空断言），东/北端帽舌心、对角外壁舌心、
矩东/西/北/南舌心精确 0.5，圆心/扇区内舌
精确 -2，rect 判别探针锚角舌心 (-15,5) 精
确 -2（oval 锚则正小量）；fill none 精确十
九元素、圆心舌距弧带内缘约 6.99 区间对照；
宽描边 4 东舌外移精确二十元素、零宽 solid
二元素，旋转 90° 精确二十元素、弧随转至
SW。元素 type 序/端帽/矩外廓逐项断言，文
件解析同 mm 几何（size 0.762x0.254、弧三点
与描边宽 0.0508）零 unknown、精确二十元素
并补包围盒 -31..15/-5..31 与端帽几何断言。

## 4. 追加残留处置

ZA 交叉验证窄残留二项落地（随代码提交）：
gr_text_box 零 scalar 注释表述修正为缺文本
scalar、无类型槽；段首互斥注释澄清互斥只
限段首合并账内、跨账照逐项叠加。Discovery
Kimi 席 XZ–YA 批窄残留一项落地：XZ/YA 两
处线心 `min_gap<0` 弱断言收紧为精确值——
探针实测舌心落线矩铜内恒返 -舌半径 -2.0
（非 -1.0），容差 1e-9 断言。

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
check2 69 / check3 204→205 / check4 132 /
kicad 259→261，总函数 927→930。结案门：
提交版树 `git archive 4dccad8` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZC 提案

KiCad footprint model 路径段首右花括号形态
（花括号闭合式段首）完整性披露 + 板框标注
重复 justify 节点内部完整性披露 + check3
anchor rect 与 gr_arc SW 偏移舌形 gap 精确
pin（同 YV/YW/YX/YY/YZ/ZA/ZB 精确口径补
四向闭合），三面实质复核。
