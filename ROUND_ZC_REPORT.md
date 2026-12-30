# Round ZC 报告（queue H step 282）

基线 `8c114c0`，代码提交 `1433ae6`（4 文件
+656/−8），本报告为第二提交。提交版树为
`git archive 1433ae6`。

## 1. footprint model 路径段首右花括号形态

合成探针证明真洞并修复：段首右花括号
（`}a.step`、`dir/}a/b.step`、`}model.step`）
此前零计数静默（ZB 只扩段首单引号、YK 花
括号展开只逐组计 `{a,b}` 式展开组、孤右花
括号不设账）；现并入段首字符合并账逐段计一
（多右花括号仍一、两段段首共二），段内/全
角右花括号合法，段首空格/连字符/单引号后
右花括号只入既有段首账不双计，段首竖线后
右花括号只入 XS 非法字符账（`|}a.step`
一）、右花括号后竖线两账叠加共二
（`}|a.step`，防双计口径同 YZ/ZA/ZB）。与
盘符/变量邻接/扩展名/混合分隔符/`%VAR%`/
glob 字符类/段内 `!!`/花括号展开组逐项叠
加，展开组与 `${FOO}` 变量段首非 `}` 不入
本账（`{a,b}.step` 只计展开一、
`${FOO}/a.step` 零计、`${FOO}}a.step` 只计
变量后邻接一），重复 model 逐个判。只入披
露账、非 finding。既有期望一处更新：YB
`}${FOO}/a.step` 原只计变量前邻接一、现段
首账叠加共二。README 账目枚举补右花括号口
径。

## 2. 板框标注重复 justify 节点

合成探针复核结论：现行口径无静默洞，本轮为
sound pin 锁定。gr_text effects 内 justify
重复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加：
重复合法一、三重复二、重复畸形值/多余
token/空 justify/嵌套 token 共二、重复
mirror/双轴合法只计重复一；单畸形一、空
justify 一、effects 缺 justify 必备性一对
照。直挂 justify 非 effects 槽位、逐个计一
入同账且不深核内部（直挂合法/畸形同计一、
直挂重复共二），直挂在场不抵 effects 缺
justify 必备性（缺失一加直挂一共二、缺失加
直挂重复共三）。跨 fp_text/fp_text_box/
gr_text_box/dimension 嵌套与直挂同账，
footprint property effects 内重复畸形入
footprint 账共二、直挂逐个计一，非
Edge.Cuts 重复不计数不计条数。对照 YI 重复
stroke 曾整段静默真洞，重复 justify 面已
计、无代码改动，pin 防重复判定漂移。既有期
望无更新。

## 3. anchor rect × gr_arc SW 偏移

几何精确 pin（几何为 ZB NW 面镜像：矩锚
30x10 + SW 偏移四分之一弧 center (-30,-20)
r10 描边宽 2 fill solid，实心扇区在圆心 SE
象限；同 YV/YW/YX/YY/YZ/ZA/ZB 精确口
径）：内存元素精确二十（矩 Polygon + 两端
帽 Circle + 扇区十七 Polygon，非 `els[3:]`
空真空断言），东/南端帽舌心、对角外壁舌
心、矩东/西/北/南舌心精确 0.5，圆心/扇区
内舌精确 -2，rect 判别探针锚角舌心
(-15,-5) 精确 -2（oval 锚则正小量）；fill
none 精确十九元素、圆心舌距弧带内缘约
6.99 区间对照；宽描边 4 东舌外移精确二十元
素、零宽 solid 二元素，旋转 90° 精确二十元
素、弧随转至 SE。元素 type 序/端帽/矩外廓
逐项断言，文件解析同 mm 几何（size
0.762x0.254、弧三点与描边宽 0.0508）零
unknown、精确二十元素并补包围盒
-31..15/-31..5 与端帽几何断言。
rect×gr_arc 四向精确 pin 至此闭合（YV SE、
ZA NE、ZB NW、ZC SW）。

## 4. 追加残留处置

ZB 交叉验证窄残留二项落地（随代码提交）：
ZB 段首单引号表补 `("''a.step", 1)` 一行；
check3 ZB 注释「四向闭合」表述修正为已有
三向、SW 待 ZC 补 pin 后四向闭合。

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
check2 69 / check3 205→206 / check4 132 /
kicad 261→263，总函数 930→933。结案门：
提交版树 `git archive 1433ae6` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZD 提案

KiCad footprint model 路径段首双引号形态
（引号式段首）完整性披露 + 板框标注
dimension 重复 format 节点内部完整性披露 +
check3 anchor circle 与 gr_arc SE 偏移舌形
gap 精确 pin（同 YV/YW/YX/YY/YZ/ZA/ZB/ZC
精确口径），三面实质复核。
