# Round ZE 报告（queue H step 284）

基线 `f3b9e2f`，代码提交 `6a2cf3b`（4 文件
+569/−7），本报告为第二提交。提交版树为
`git archive 6a2cf3b`。

## 1. footprint model 路径段首逗号形态

合成探针证明真洞并修复：段首逗号
（`,a.step`、`dir/,a/b.step`、`,model.step`）
此前零计数静默（ZD 双引号入 XS 非法字符
账、逗号非 Win32 禁用字符未扩，YK 花括
号展开只逐组计 `{a,b}` 组内逗号、段首孤
逗号不设账）；现并入段首字符合并账逐段
计一（多逗号仍一、两段段首共二），段内
逗号/全角逗号合法，段首连字符/单引号/右
花括号后逗号只入既有段首账不双计，逗号
后连字符段内合法只计一，段首竖线/双引号
后逗号只入非法字符账、逗号后竖线/双引号
两账叠加共二（防双计口径同
YZ/ZA/ZB/ZC/ZD）。与路径首空白/盘符/变量
邻接/扩展名/混合分隔符/`%VAR%`/glob 字符
类/花括号展开组逐项叠加，重复 model 逐
个判。只入披露账、非 finding。既有期望
无更新。README 账目枚举补逗号口径。

## 2. 板框标注 dimension 重复 style 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 style 重
复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复合法一、三重
复二、重复负厚度/空 style/内部重复槽/未
知子节点共二、重复缺必备槽逐槽叠加共七；
单空 style 一、单缺槽六、style 整体缺失
必备性一对照。直挂 style 非 dimension 槽
位（gr_text/fp_text/dimension 嵌套
gr_text）逐个计一入同账且不深核内部（直
挂合法/负厚度同计一、直挂重复共二），
footprint property 直挂重复入 footprint 账
共二，非 Edge.Cuts dimension 重复不计数不
计条数。对照 YI 重复 stroke 曾整段静默真
洞，重复 style 面已计、无代码改动，pin 防
重复判定漂移。既有期望无更新。

## 3. anchor circle × gr_arc NW 偏移

几何精确 pin（几何为 ZD SE 面原点镜像：锚
圆短边半径 5 + NW 偏移四分之一弧 center
(-30,20) r10 描边宽 2 fill solid，实心扇
区在圆心 NE 象限；同 YV/YW/YX/YY/YZ/ZA/
ZB/ZC/ZD 精确口径）：内存元素精确二十
（锚圆 Circle + 两端帽 Circle + 扇区十七
Polygon），东/北端帽舌心、对角外壁舌心、
锚圆顶/西/东/底舌心精确 0.5，锚圆对角舌
心 (-7.5/√2,7.5/√2) 精确 0.5 为 circle
判别探针（rect/oval 锚则负 gap），圆心/扇
区内舌精确 -2；fill none 精确十九元素、圆
心舌距弧带内缘约 6.99 区间对照；宽描边 4
东舌外移精确二十元素、零宽 solid 二元素，
旋转 90° 精确二十元素、弧随转至 SW。元素
type 序/端帽/锚圆逐项断言，文件解析同 mm
几何（size 0.762x0.254、弧三点与描边宽
0.0508）零 unknown、精确二十元素并补包围
盒 -31..5/-5..31 与端帽几何断言。

## 4. 追加残留处置

ZD 交叉验证窄残留二项落地（随代码提交）：
ZD 旋转 90° 注释方位改南/东端帽（相对弧
圆心方位）；`'"a".step` 补账目来源注释
（共二为双引号非法字符账逐字二，扩展名
合法不另计）。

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
check2 69 / check3 207→208 / check4 132 /
kicad 265→267，总函数 936→939。结案门：
提交版树 `git archive 6a2cf3b` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理
（首试 51 字符路径 report_html 确定性假
FAIL、改 52 后全绿，已知等长口径）。

## 6. ZF 提案

KiCad footprint model 路径段首冒号形态
（协议/盘符式段首）完整性披露 + 板框标注
dimension 重复 pts 节点内部完整性披露 +
check3 anchor circle 与 gr_arc SW 偏移舌形
gap 精确 pin（同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/
ZD/ZE 精确口径，circle×gr_arc 四向闭合），
三面实质复核。
