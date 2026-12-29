# Round YD 报告（queue H step 257）

基线 `1d7731e`，代码提交 `6c16153`（4 文件
+391/−11），本报告为第二提交。提交版树为
`git archive 6c16153`。

## 1. footprint model 路径段首空格形态

合成证明改前真洞：`dir/ a.step`、
`dir/ sub/ a.step` 段首普通空格（分隔符
后）与合法段内空格（`my model.step`、
`dir name/a.step`）同零计数静默（XT 只计
段尾随空格并明示段首合法，XT 合法清单含
`dir/ a.step`）；KiCad 写出相对路径段首不
带空格，段首空格在多数字段/路径处理中被
trim 吞没、声明不可复现。

现逐段计一入 `footprint_unknown_count`：段
以普通空格起且非纯空格段计一（多空格仍
一；纯空格段已由 XT 尾随账计一不双计）；
首段段首空格已由 XM 路径首空白账计一
（path 已 strip，盘符/scheme 剥离后段首空
格照计与盘符/协议账叠加共二）；段内普通
空格合法不变。与段尾随空格/路径尾空白逐
项叠加不合并（`dir/ sub /a.step` 共二，
`dir/ a.step ` 共二）；保留名段首空格
`dir/ CON/a.step` 主干带空格非保留名、只
计段首一。只入披露账、非 finding。既有
fixture 计数不变（XT 合法清单 `dir/ a.step`
改 `dir/a.step` 并注明本轮口径）。

## 2. 板框标注 effects font color 通道整数值域

合成证明改前真洞：WB 只核四槽数值在
0..255，`(color 1.5 0 0 255)` 非整数通道、
alpha `254.5` 与整数形态同零计数静默；
KiCad 写出四通道恒为 0..255 整数，分数通
道声明偏差无从归因。

现逐槽计一入 `board_edge_unknown_count`：
只认规范整数形态 `0` 或非零起 ASCII 数字
串且值在 0..255（`1.0`/`1e2`/`+1`/`01`/
`1_0`/`-0` 等整数值非规范形态同计一，披
露口径宽于值域本身）；畸形/缺槽/超界既有
计一不双计（`256.5` 单槽只计一），多余
token 逐个计，重复 color 重复一与非整数
一叠加共二、内部照核；非 Edge.Cuts 不计
数。共享口径同 justify/hide，适用于板框标
注与 footprint property effects。只入披露
账、非 finding。既有 fixture 计数不变。

## 3. anchor rect × gr_line SE 偏移

几何 sound pin 锁定（XV 为同锚同图元 NE
面、YC 为 oval 锚 SE 面，本轮 rect 锚 SE
镜像防方向符号漂移）：矩锚 30x10
（x-15..15/y-5..5）+ SE 偏移水平描边线段
(5,-12.5)-(25,-12.5) 宽 2（矩
x5..25/y-13.5..-11.5、两端帽 r1）。gap 公
式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与矩顶/底/左/右/角对角舌尖精确 0.5，线心
交叠舌负 gap；宽描边 4 外扩、零宽只剩矩
锚、旋转 90° 线转竖至 NE。元素 type/端帽
心半径/矩外廓逐项断言，文件解析零
unknown 四元素。

## 4. YC 交叉验证窄残留

三项全落地：`/./` 与 `C:/./` 点段 pin+首
段口径明示（pos 为剥离后段序，两者点段
段序一照计、尾随形态 `/./`/`C:/./` 另叠
扩展名账共三，唯 `C:./` 点段段序零豁免只
计盘符一，`./` 只计扩展名一）；
`device_dot_pos` 等价注释（lead 分隔符字
符数与设备点段段序同值，每分隔符生一空
段）；`_MODEL_ENV_VAR_NAME` Unicode 模式
注释（str 正则默认 Unicode、未加
re.ASCII，与 `${NAME}` ASCII 字符集分账
不混）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件 sha256
改前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 180→181 /
check4 132 / kicad 211→213，总函数
855→858，coverage audit rc=0。结案门：提
交版树 `git archive 6c16153` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YE 提案

KiCad footprint model 路径段首连字符（选项
式段）形态完整性披露 + 板框图形 stroke
color 通道整数值域完整性披露 + check3
anchor rect 与 gr_line SW 偏移舌形 gap，三
面实质复核。
