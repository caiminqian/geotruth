# Round ZG 报告（queue H step 286）

基线 `0719d22`，代码+测试+README 提交
`2c96a69`（4 文件 +561/−7），残留提交
`055e810`（Kimi 席设备前缀判别 pin）、残留
提交二 `26756e0`（Qwen 席空名/scalar 判别
pin），本报告为第四提交。提交版树为
`git archive 26756e0`。

## 1. footprint model 路径段首小于号形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。小于号属 XS Win32 禁用
集非法字符账逐字计一：段首小于号
（`<a.step`、`dir/<a/b.step`、`<model.step`）
逐个计一、多小于号逐字计（`<<` 共二、与段
首合并账多字符仍一分账）、两段段首共二，
段内小于号同计（`a<b.step` 一、`a<b<c` 共
二），全角小于号合法。段首连字符/单引号/右
花括号/逗号后小于号两账叠加共二（非法字符
独立账不并入段首合并账防双计，口径同
YZ/ZA/ZB/ZC/ZD/ZE/ZF），段首竖线/双引号/
冒号后小于号非法字符/冒号一与小于号一共
二、小于号后竖线/双引号/冒号同共二。与路
径首空白/盘符/变量邻接/扩展名/混合分隔
符/`%VAR%`/glob 字符类/花括号展开组/
scheme/UNC 逐项叠加，重复 model 逐个判。
只入披露账、非 finding。无代码改动（仅非法
字符集处口径注释），既有期望无更新。README
账目枚举补小于号口径。

## 2. 板框标注 dimension 重复 height 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 height 重复
第二起逐个计一入 `board_edge_unknown_count`，
内部照核叠加（WI 重复内部照核口径）：重复
合法一、三重复二、重复空 height/畸形值/多
余 token/嵌套 token/零值共二；height 负值
方向合法不收紧（XE 口径，重复负值只计重复
一），单零值/空 height/height 整体缺失必备
性一对照。直挂 height 非 dimension 槽位
（gr_text/fp_text/dimension 嵌套 gr_text）逐
个计一入同账且不深核内部（直挂合法同计
一、直挂重复共二），footprint property 直挂
重复入 footprint 账共二，非 Edge.Cuts
dimension 重复不计数不计条数。无代码改动，
pin 防重复判定漂移。既有期望无更新。

## 3. anchor circle × gr_poly SW 偏移

几何精确 pin（几何为 XI NE 面双轴镜像，锚
圆短边半径 5 + SW 偏移方块 gr_poly 四点
(-26.5,-16.5)..(-16.5,-6.5) 描边宽 2 fill
solid，实心外廓 -27.5..-15.5/-17.5..-5.5；
同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF 精确
口径，circle×gr_poly 四向闭合）：内存元素
精确十（锚圆 Circle + 方块描边/填充九元
素，type 序逐项断言），南/西舌心、锚圆顶
舌心精确 0.5，锚圆对角舌心
(-7.5/√2,-7.5/√2) 精确 0.5 为 circle 判别
探针（rect/oval 锚则负 gap），块心实心精确
-2；fill none 腔心舌 2.0 对照；宽描边 4 南
舌外移精确 0.5、原舌心精确 -0.5，零宽
solid 二元素南舌 1.5、块心 -2，旋转 90°
块随转至 SE（东舌 0.5、块心 -2）。包围盒
-27.5..5/-17.5..5 逐项断言，文件解析同 mm
几何（size 0.762x0.254、四点与描边宽
0.0508）零 unknown、精确十元素并补南/西舌
精确断言。

## 4. 追加残留处置

Discovery Qwen 席 XX–XY 批两项：format 文
本值域守卫收窄为显式三槽元组
（prefix/suffix/override_value），不复用
text_slots 集合判定，防集合扩员时值域静默
扩及新槽；三槽全成员 fixture 另 pin（每槽
制表符值域外各计一、合法 override_value 纯
数值文本零计对照），无行为改动。
`http://h/a.step` 权威剥离判别 pin：scheme
一、`//` 权威分隔空段不另计、权威段 h 不入
段首/内部点账，权威后段首小于号另计一共
二，防权威剥离漂移误账。ZF 交叉验证窄残留
两项：注释「四处同补」改「五处」（Cs 五处
文本值域谓词同补）；两处 Cs 续行缩进对齐
（tuple 首元素列）。Discovery Kimi 席
XV–XW 批一项（先探针核实）：设备前缀
lead>=2 守卫在位（XV），`?/C:/a.step` 只计
? 非法字符一与盘符一共二、`./C:/a.step`
只计盘符一、`/?/C:/a.step` 绝对一与 ? 一与
盘符一共三，均未误计设备前缀，无真洞，三
判别 pin 入 ZG 测试锁定（残留提交）。
Discovery Qwen 席 XV–XW 批两项（先探针核
实）：`%%FOO%/a.step` 实计一——%% 空名扫
描优先、FOO% 孤儿闭合不另认变量，同 YW
`50%%FOO%/` 既定口径，非少计，判别 pin 入
ZG 测试；`(prefix 5)` 非字符串 scalar 不
崩——sexpr 原子皆字符串，纯数值标量与纯
数值文本同口径合法零计，三槽同 pin，列表
形态 `(prefix (5))` 计一对照。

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
check2 69 / check3 209→210 / check4 132 /
kicad 270→273，总函数 943→947。结案门：
提交版树 `git archive 26756e0` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（代码提交 `2c96a69`、残留提交 `055e810`
树亦先行同门全绿；首试 53/51 字符路径
report_html 确定性假 FAIL、改 52 后全绿，
已知等长口径）。

## 6. ZH 提案

KiCad footprint model 路径段首大于号形态
（重定向式段首，XS 非法字符账口径）完整
性披露 + 板框标注 dimension 重复 orientation
节点内部完整性披露 + check3 anchor circle 与
gr_poly NW 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF/ZG 精确口
径），三面实质复核。
