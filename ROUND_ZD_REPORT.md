# Round ZD 报告（queue H step 283）

基线 `45f9ca5`，代码提交 `2d24cc9`（4 文件
+532/−3），本报告为第二提交。提交版树为
`git archive 2d24cc9`。

## 1. footprint model 路径段首双引号形态

合成探针证明无静默洞，本轮为 sound pin 锁
定：双引号属 XS Windows 非法字符集
`<>:"|?*`，段首双引号（`"a.step`、
`dir/"a/b.step`、`"model.step`）已由非法字
符账逐字计一，不并入段首字符合并账防双计
（防双计口径同 YZ/ZA/ZB/ZC）；与段首单引
号/右花括号不同，段内双引号同计一、多双
引号逐字计（`""model.step` 二、
`a""b.step` 二、两段段首共二），全角/弯引
号合法。段首连字符/单引号/右花括号后双引
号两账叠加共二，双引号后单引号/右花括号
段内合法只计一，竖线与双引号同入非法字符
账逐字共二。与盘符/变量邻接/扩展名/混合
分隔符/`%VAR%`/glob 字符类/花括号展开组
逐项叠加，本地化引号 `$"a".step` 裸 $ 一
与双引号二共三（YO 口径不变），重复 model
逐个判。只入披露账、非 finding。无代码改
动（仅非法字符集注释补双引号口径，同 YZ
竖线注释先例），pin 防非法字符集漂移致段
首双引号静默。既有期望无更新。README 账
目枚举补双引号口径。

## 2. 板框标注 dimension 重复 format 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。dimension 内 format 重
复第二起逐个计一入
`board_edge_unknown_count`，内部照核叠加
（WI 重复内部照核口径）：重复合法一、三重
复二、重复越界枚举/空 format/内部重复槽/
未知子节点共二、重复缺必备槽逐槽叠加共
六、重复 override_value 合法只计重复一；
单空 format 一、单缺槽五、format 整体缺失
必备性一对照。直挂 format 非 dimension 槽
位（gr_text/fp_text/dimension 嵌套
gr_text）逐个计一入同账且不深核内部（直
挂合法/越界同计一、直挂重复共二），
footprint property 直挂重复入 footprint 账
共二，非 Edge.Cuts dimension 重复不计数不
计条数。对照 YI 重复 stroke 曾整段静默真
洞，重复 format 面已计、无代码改动，pin 防
重复判定漂移。既有期望无更新。

## 3. anchor circle × gr_arc SE 偏移

几何精确 pin（几何为 XQ NE 面镜像：锚圆短
边半径 5 + SE 偏移四分之一弧 center
(30,-20) r10 描边宽 2 fill solid，实心扇区
在圆心 SW 象限；同 YV/YW/YX/YY/YZ/ZA/ZB/
ZC 精确口径补 XQ 弱断言——元素 `els[3:]`
空真空、圆心只判负号、文件解析除十
fixture 且只判大于二）：内存元素精确二十
（锚圆 Circle + 两端帽 Circle + 扇区十七
Polygon），西/南端帽舌心、对角外壁舌心、
锚圆顶/西/东/底舌心精确 0.5，锚圆对角舌
心 (7.5/√2,-7.5/√2) 精确 0.5 为 circle
判别探针（rect/oval 锚则负 gap），圆心/扇
区内舌精确 -2；fill none 精确十九元素、圆
心舌距弧带内缘约 6.99 区间对照；宽描边 4
西舌外移精确二十元素、零宽 solid 二元素，
旋转 90° 精确二十元素、弧随转至 NE。元素
type 序/端帽/锚圆逐项断言，文件解析同 mm
几何（size 0.762x0.254、弧三点与描边宽
0.0508）零 unknown、精确二十元素并补包围
盒 -5..31/-31..5 与端帽几何断言。

## 4. 追加残留处置

ZC 交叉验证窄残留二项落地（随代码提交）：
ZC 段首右花括号零计数循环加
`assert want == 0`（同名变量 ZA 零计数循环
同加守卫）；`https://}a.step` 与 UNC 期望
补账目来源注释（scheme 一与段首一共二、
UNC 前缀二与段首一共三）。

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
check2 69 / check3 206→207 / check4 132 /
kicad 263→265，总函数 933→936。结案门：
提交版树 `git archive 2d24cc9` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 6. ZE 提案

KiCad footprint model 路径段首逗号形态
（列表分隔式段首）完整性披露 + 板框标注
dimension 重复 style 节点内部完整性披露 +
check3 anchor circle 与 gr_arc NW 偏移舌形
gap 精确 pin（同 YV/YW/YX/YY/YZ/ZA/ZB/ZC/
ZD 精确口径），三面实质复核。
