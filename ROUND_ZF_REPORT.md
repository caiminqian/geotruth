# Round ZF 报告（queue H step 285）

基线 `4ae99b9`，代码提交 `45cc9aa`（4 文件
+530/−2），残留提交 `ffaad65`（3 文件
+77/−10），本报告为第三提交。提交版树为
`git archive ffaad65`。

## 1. footprint model 路径段首冒号形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。冒号属 XS Win32 禁用集
但不入非法字符集（另有协议/盘符账分账）：
首冒号为 scheme/盘符时扣除一入协议/盘符
账，余冒号逐个计一入同账——段首冒号
（`:a.step`、`dir/:a/b.step`、`:model.step`）
逐个计一、多冒号逐字计（`::` 共二、与段
首合并账多字符仍一分账）、两段段首共二，
段内冒号同计（`a:b.step` 一、`a:b:c` 共
二），全角冒号合法。段首连字符/单引号/右
花括号/逗号后冒号两账叠加共二（冒号独立
账不并入段首合并账防双计，口径同
YZ/ZA/ZB/ZC/ZD/ZE），段首竖线/双引号后
冒号非法字符一与冒号一共二、冒号后竖线/
双引号同共二。与路径首空白/盘符/变量邻
接/扩展名/混合分隔符/`%VAR%`/glob 字符
类/花括号展开组/scheme/UNC 逐项叠加，重
复 model 逐个判。只入披露账、非 finding。
无代码改动（仅非法字符集处口径注释），既
有期望无更新。README 账目枚举补冒号口径。

## 2. 板框标注 dimension 重复 pts 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 pts 重复第
二起逐个计一入 `board_edge_unknown_count`，
内部照核叠加（WI 重复内部照核口径）：重复
合法一、三重复二、重复空 pts/畸形 xy/未知
子节点/三点过量共二；重复单点只计重复
一——点不足必备性只判首个含合法点的 pts
（WN 首合法胜仲裁口径），重复 pts 内合法
xy 本身不畸形、点数需求不重判，非静默
洞。单点/空 pts/pts 整体缺失必备性一对
照。直挂 pts 非 dimension 槽位（gr_text/
fp_text/dimension 嵌套 gr_text）逐个计一入
同账且不深核内部（直挂单点同计一、直挂
重复共二），footprint property 直挂重复入
footprint 账共二，非 Edge.Cuts dimension 重
复不计数不计条数。无代码改动，pin 防重复
判定漂移。既有期望无更新。

## 3. anchor circle × gr_arc SW 偏移

几何精确 pin（几何为 ZE NW 面 x 轴镜像：锚
圆短边半径 5 + SW 偏移四分之一弧 center
(-30,-20) r10 描边宽 2 fill solid，实心扇
区在圆心 SE 象限；同 YV/YW/YX/YY/YZ/ZA/
ZB/ZC/ZD/ZE 精确口径，circle×gr_arc 四向
闭合）：内存元素精确二十（锚圆 Circle +
两端帽 Circle + 扇区十七 Polygon），东/南
端帽舌心、对角外壁舌心、锚圆顶/西/东/底
舌心精确 0.5，锚圆对角舌心
(-7.5/√2,-7.5/√2) 精确 0.5 为 circle 判
别探针（rect/oval 锚则负 gap），圆心/扇区
内舌精确 -2；fill none 精确十九元素、圆心
舌距弧带内缘约 6.99 区间对照；宽描边 4 东
舌外移精确二十元素、零宽 solid 二元素，旋
转 90° 精确二十元素、弧随转至 SE（端帽方
位相对弧圆心东/北，同 ZE 口径）。元素
type 序/端帽/锚圆逐项断言，文件解析同 mm
几何（size 0.762x0.254、弧三点与描边宽
0.0508）零 unknown、精确二十元素并补包围
盒 -31..5/-31..5 与端帽几何断言。

## 4. 追加残留处置

Discovery DeepSeek 席 XX–XY 批三项（残留提
交）：文本值域谓词补 Cs 孤立代理类别（font
face/format 文本/render_cache/标注文本/model
路径五处；经 UTF-8 文件解码不可达、替换为
U+FFFD，谓词补 Cs 为直构字符串防御，口径
注释明示，无文件级 pin 可写）；gr_text/
fp_text 非字符串 scalar 核实无静默洞（纯数
值标量 42 与纯数值文本同口径合法零计、列
表形态文本槽计二）并 pin；XY 左锚圆探针
(-7.5,0) 核实已在 XY 测试精确 0.5 在位、
不重复添加。ZE 交叉验证窄残留三项：
`,,|a.step` 叠加边界 pin（段首逗号一与竖
线非法字符一共二、`|,,a.step` 只入非法字
符账一）；新增测试前空行核实为两空行、无
三空行；旋转注释方位口径统一（端帽方位相
对弧圆心，ZF 注释明示）。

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
check2 69 / check3 208→209 / check4 132 /
kicad 267→270，总函数 939→943。结案门：
提交版树 `git archive ffaad65` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（代码提交 `45cc9aa` 树亦先行同门全绿）。

## 6. ZG 提案

KiCad footprint model 路径段首小于号形态
（重定向式段首，XS 非法字符账口径）完整
性披露 + 板框标注 dimension 重复 height 节
点内部完整性披露 + check3 anchor circle 与
gr_poly SW 偏移舌形 gap 精确 pin（同
YV/YW/YX/YY/YZ/ZA/ZB/ZC/ZD/ZE/ZF 精确口
径），三面实质复核。
