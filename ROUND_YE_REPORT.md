# Round YE 报告（queue H step 258）

基线 `8abafce`，代码提交 `01b92b2`（4 文件
+482/−22），本报告为第二提交。提交版树为
`git archive 01b92b2`。

## 1. footprint model 路径段首连字符形态

合成证明改前真洞：`-model.step`、
`dir/-model.step`、`dir/--models/a.step`
段首 ASCII 连字符（选项式段）与合法段内
连字符（`my-model.step`、`dir-name/a.step`）
同零计数静默；段首连字符在命令行/脚本工具
链中易被当选项吞没（裸 `-` 为 stdin 惯例、
`--` 为选项终止符），模型文件声明跨工具不
可复现。

现剥离 scheme/盘符后的段逐段计一入
`footprint_unknown_count`：段以 `-` 起计一
（多连字符仍一、裸 `-`/`--` 段照计、尾段
与目录段同口径）；段内连字符、Unicode 减号/
短横线（非 ASCII 连字符）合法不收紧，段首
空格后连字符只入 YD 段首空格账不双计。与既
有各账逐项叠加不合并（`C:/-a.step` 盘符一
与段首一共二、`-MODEL~1.step` 段首一与 8.3
别名一共二、`-${FOO}/a.step` 段首一与变量
前邻接一共二、`-%FOO%/a.step` 本体/前邻接/
段首三账共三）；保留名段首连字符
`dir/-CON/a.step` 主干带连字符非保留名、只
计段首一。只入披露账、非 finding。既有期望
更新：YA `-${FOO}/a.step` 1→2、YB
`-%FOO%/a.step` 2→3，逐项注明。

## 2. 板框图形 stroke color 通道整数值域

合成证明改前真洞：stroke 内 color 只核重
复，`(color 1.5 0 0 255)` 非整数通道、alpha
`254.5`、超界 `256`、畸形/缺槽/多余 token
与整数形态同零计数静默（YD 只扩 effects
font color）；KiCad 写出四通道恒为 0..255
整数，分数通道声明偏差无从归因。

现同 YD 口径逐槽计一入
`board_edge_unknown_count`：只认规范整数形
态 `0` 或非零起 ASCII 数字串且值在 0..255
（`1.0`/`1e2`/`+1`/`01`/`1_0`/`-0` 等整数
值非规范形态同计一，披露口径宽于值域本
身）；畸形/缺槽/超界单槽只计一不双计
（`256.5` 只一，空 color 四槽全缺共四），
多余 token 逐个计，重复 color 重复一与内部
逐槽账叠加、重复 stroke 逐个照核。两处共用
`_edge_color_unknown`（effects font color 同
步收敛至同一校验，原始 token 契约见 §4），
gr_*/fp_* 板框图形同核；color 节点缺失为合
法缺省不计，非 Edge.Cuts 不计数。只入披露
账、非 finding。既有 fixture 计数不变。

## 3. anchor rect × gr_line SW 偏移

几何 sound pin 锁定（YD 为同锚同图元 SE
面、YB 为 oval 锚 SW 面，本轮 rect 锚 SW
镜像防方向符号漂移）：矩锚 30x10
（x-15..15/y-5..5）+ SW 偏移水平描边线段
(-25,-12.5)-(-5,-12.5) 宽 2（矩
x-25..-5/y-13.5..-11.5、两端帽 r1）。gap 公
式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖与
矩顶/底/左/右/角对角舌尖精确 0.5，线心交
叠舌负 gap；宽描边 4 外扩、零宽只剩矩锚、
旋转 90° 线转竖至 SE。元素 type/端帽心半
径/矩外廓逐项断言，文件解析零 unknown 四
元素。

## 4. YD 交叉验证窄残留

四项全落地：color 原始 token 契约注释
（`_edge_color_unknown` 的 vals 须为 S 表达
式原始 token 串，规范形态判定读原始文本，
调用方不得先解析成数值再传入）；段首空格
U+0020 口径明示（只认普通空格，段首制表/
NBSP 只入 XM 内部非普通空格空白账一，pin
同入 YE 用例）；`dir/ ./a.step` 叠加 pin
（段首空格一与段尾随点一共二，
`dir/./ a.step` 内部点段一与段首空格一共
二）；纯空格段计数来源注释（XT 段尾随空格
账计一、YD 段首账排除防双计，两处互指）。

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
check1 51 / check2 69 / check3 181→182 /
check4 132 / kicad 213→215，总函数
858→861，coverage audit rc=0。结案门：提
交版树 `git archive 01b92b2` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YF 提案

KiCad footprint model 路径段首感叹号（shell
历史展开式段）形态完整性披露 + 板框图形
stroke type 枚举值域完整性披露 + check3
anchor rect 与 gr_line NW 偏移舌形 gap，三
面实质复核。
