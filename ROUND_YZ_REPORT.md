# Round YZ 报告（queue H step 279）

基线 `3930520`，代码提交 `42ced24`（4 文件
+520/−2），本报告为第二提交。提交版树为
`git archive 42ced24`。

## 1. footprint model 路径段首竖线形态

合成探针证明无静默洞，本轮为 sound pin 锁
定：竖线属 XS Windows 非法字符集
`<>:"|?*`，段首竖线（`|a.step`、
`dir/|a/b.step`、`|model.step`）已由非法字
符账逐字计一入 `footprint_unknown_count`，
不并入段首字符合并账防双计（kicad.py 非法
字符集注释明示口径）。与段首右括号等不同：
段内竖线同计一、多竖线逐字计
（`||model.step` 二、`a||b.step` 二、
`|a|b.step` 二，非段首合并账多字仍一口
径），全角竖线合法；段首连字符/路径首空白
与竖线两账叠加共二。与盘符/变量邻接/扩展
名/混合分隔符/`%VAR%` 本体与前邻接逐项叠
加，重复 model 逐个判。只入披露账、非
finding。无行为代码改动（仅注释），pin 防
非法字符集漂移致段首竖线静默。既有期望无
更新。README 账目枚举补竖线口径（XS 非法
字符账逐字计、段内竖线同计、不入段首合并
账防双计）。

## 2. 板框标注重复 effects 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。gr_text 的 effects 重复
第二起逐个计一入 `board_edge_unknown_count`，
内部照核叠加：重复合法一、三重复二、重复
空 effects 共二、重复多余 token 共二、重复
justify/hide 畸形共二、重复缺 font 共二；
单空 effects/缺 effects 必备性一对照。跨
fp_text/fp_text_box/dimension 嵌套 gr_text
同账，gr_text_box 直挂重复逐个计一（重复空
共二），dimension 直挂 effects 本身计一
（无直挂槽口径）、直挂重复共二，footprint
property 入 footprint 账（重复合法一、重复
空共二），非 Edge.Cuts 重复不计数不计条
数。对照 YI 重复 stroke 曾整段静默真洞，重
复 effects 面已计、无代码改动，pin 防重复
判定漂移。既有期望无更新。

## 3. anchor oval × gr_arc NE 偏移

几何精确 pin（几何同 XR 面：横长胶囊 30x10
+ NE 偏移四分之一弧 center (30,20) r10 描
边宽 2 fill solid，实心扇区在圆心 NW 象
限；本轮同 YV/YW/YX/YY 精确口径补 XR 弱断
言）：内存元素精确二十（胶囊 Polygon + 两
端帽 Circle + 扇区十七 Polygon，非 `els[3:]`
空真空断言），西/北端帽舌心、对角外壁舌
心、胶囊东/西/北/南舌心精确 0.5，圆心/扇
区内舌精确 -2，oval 判别探针锚角舌心
(15,5) 正小量（rect 锚则精确 -2）；fill
none 精确十九元素、圆心舌距弧带内缘约
6.99 区间对照；宽描边 4 西舌外移精确二十
元素、零宽 solid 二元素，旋转 90° 精确二
十元素、弧随转至 NW。元素 type 序/端帽/胶
囊外廓逐项断言，文件解析同 mm 几何（size
0.762x0.254、弧三点与描边宽 0.0508）零
unknown、精确二十元素并补包围盒
-15..31/-5..31 与端帽几何断言（非 XR 的
÷10 异几何烟雾断言）。oval×gr_arc 四向精
确 pin 至此闭合。

## 4. 追加窄残留

YY 交叉验证窄残留两项全落地（随代码提交
`42ced24`）：段内多右括号 pin 一条
（`a))b.step` 零计，入 YZ 段首竖线测试合
法对照表）；README 右括号条目重申段首互斥
（「段首字符互斥、单段至多计一」在位，竖
线条目紧随其后明示不入段首合并账）。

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
check2 69 / check3 202→203 / check4 132 /
kicad 255→257，总函数 921→924。结案门：
提交版树 `git archive 42ced24` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

附注（既有、非本轮引入）：test_pad_hole_geometry
定义 9 个 test_ 函数、__main__ 调用表只跑 8
个（打印「8 pad-hole geometry tests
passed」），总函数计数按定义口径含未跑的 1
个；本轮未动，待后续轮处置。

## 6. ZA 提案

KiCad footprint model 路径段首右方括号形态
（字符类闭合式段首）完整性披露 + 板框标注
重复 render_cache 节点内部完整性披露 +
check3 anchor rect 与 gr_arc NE 偏移舌形
gap 精确 pin（同 YV/YW/YX/YY/YZ 精确口径补
XP 弱断言），三面实质复核。
