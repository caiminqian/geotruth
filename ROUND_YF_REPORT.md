# Round YF 报告（queue H step 259）

基线 `290b5df`，代码提交 `59fa0e4`（4 文件
+437/−8），本报告为第二提交。提交版树为
`git archive 59fa0e4`。

## 1. footprint model 路径段首感叹号形态

合成证明改前真洞：`!model.step`、
`dir/!model.step`、`dir/!!models/a.step`
段首 ASCII 感叹号（shell 历史展开式段）与
合法段内感叹号（`my!model.step`）同零计数
静默；段首感叹号在交互 shell/脚本工具链中
易被历史展开吞没或改写（裸 `!` 段同），模
型文件声明跨工具不可复现。

现剥离 scheme/盘符后的段逐段计一入
`footprint_unknown_count`：段以 `!` 起计一
（多感叹号仍一、裸 `!`/`!!` 段照计、尾段
与目录段同口径）；段内感叹号、全角感叹号
（非 ASCII）合法不收紧，段首空格/连字符
后感叹号只入 YD/YE 段首账不双计，段首感
叹号后连字符只计段首感叹号一。与既有各账
逐项叠加不合并（`C:/!a.step` 盘符一与段首
一共二、`!${FOO}/a.step` 段首一与变量前邻
接一共二、`!%FOO%/a.step` 本体/前邻接/段
首三账共三）；保留名段首感叹号
`dir/!CON/a.step` 主干带感叹号非保留名、
只计段首一。只入披露账、非 finding。既有
期望无更新（无既有用例含段首感叹号段）。

## 2. 板框图形 stroke type 枚举值域

合成证明改前真洞：stroke 内 type 只核重
复，`(type dashed)` 枚举外值、大小写变体
`SOLID`、缺槽/多余 token/数值 token 与合
法枚举同零计数静默（pad 自定义图元 stroke
type 自 VM 起已核同一枚举，板框图形未
扩）；KiCad 写出恒为 solid/dash/dot/
dash_dot/dash_dot_dot/default 之一，枚举
外声明偏差无从归因。

现同 VM 口径每 type 节点计一入
`board_edge_unknown_count`：缺槽/多余
token/枚举外单节点只计一不双计；type 节点
缺失为合法缺省不计，重复 type 重复一与内
部枚举账叠加、重复 stroke 逐个照核，
gr_*/fp_* 板框图形同核，非 Edge.Cuts 不计
数。只入披露账、非 finding。既有期望更
新：VZ 案重复 `(type dashed)` 枚举外一与
重复一叠加，期望 8→9，逐项注明；既有
fixture 计数不变。

## 3. anchor rect × gr_line NW 偏移

几何 sound pin 锁定（YE 为同锚同图元 SW
面、YD 为 SE 面，本轮 rect 锚 NW 镜像防方
向符号漂移，rect×gr_line 四向闭合）：矩锚
30x10（x-15..15/y-5..5）+ NW 偏移水平描
边线段 (-25,12.5)-(-5,12.5) 宽 2（矩
x-25..-5/y11.5..13.5、两端帽 r1）。gap 公
式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖与
矩顶/底/左/右/角对角舌尖精确 0.5，线心交
叠舌负 gap；宽描边 4 外扩、零宽只剩矩锚、
旋转 90° 线转竖至 SW。元素 type/端帽心半
径/矩外廓逐项断言，文件解析零 unknown 四
元素。

## 4. YE 交叉验证窄残留

三项全落地：`dir/-a.step.` 三账分解注释
（段首连字符一 + 段尾随点一 + 尾点后空扩
展名一，共三；YF 同形 `dir/!a.step.` 分解
同注）；`_edge_color_unknown` 缺槽显式
continue + 非 str 防御（缺槽/非 str token
单槽计一后跳过，不靠 parsed None 与 or 短
路耦合防越界、不靠 str() 化后正则偶然不匹
配）；段首连字符/感叹号双循环合并（段首字
符互斥、单段至多计一，口径不变）。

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
check1 51 / check2 69 / check3 182→183 /
check4 132 / kicad 215→217，总函数
861→864，coverage audit rc=0。结案门：提
交版树 `git archive 59fa0e4` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YG 提案

KiCad footprint model 路径段首加号（URL
空格编码式段）形态完整性披露 + 板框图形
fill 枚举值域完整性披露 + check3 anchor
rect 与 gr_arc NW 偏移舌形 gap，三面实质
复核。
