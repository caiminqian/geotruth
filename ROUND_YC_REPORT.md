# Round YC 报告（queue H step 256）

基线 `dd481a7`，代码提交 `19f37df`（4 文件
+411/−15），本报告为第二提交。提交版树为
`git archive 19f37df`。

## 1. footprint model 路径内部点段形态

合成证明改前真洞：`dir/./a.step`、
`dir/./sub/./a.step` 内部 `.` 段与规范相对
路径同零计数静默（XK 只计 `..` 上跳段与内
部空段，XR 合法清单甚至含 `a/./b.step`）；
KiCad 写出相对路径不含冗余点段，声明非规
范形态偏差无从归因。

现剥离 scheme/盘符后非首段的 `.` 段逐个计
一入 `footprint_unknown_count`（`./a.step`
首段点段为显式相对形态合法不变，`././a.step`
次点段照计一；设备前缀 `//./` 的点段已入
设备账不双计，`//././a.step` 次点段照计；
尾点段 `dir/.` 与基名扩展名账逐项叠加共
二）；`.hidden` 隐藏段非点段合法不变。与混
合分隔/绝对/盘符/协议/UNC 账逐项叠加不合
并。只入披露账、非 finding。既有 fixture
计数不变（XR 合法清单 `a/./b.step` 改
`a/b.step` 并注明本轮口径）。

## 2. 板框 dimension orientation 角度值域界

合成证明改前真洞：WD 只认单有限带符号数，
`(orientation 720)`/`(orientation -720)` 超
一整圈未归一方向与合法方向同零计数静默
（YB 只扩标注 at 角度界）；KiCad 写出
orientation 归一在 [-360, 360] 度内，超界
声明方向等价但非写出形态、偏差无从归因。

现超界计一入 `board_edge_unknown_count`
（360 整圈合法、畸形/缺槽既有计一不双计，
重复 orientation 逐个判、多余 token 逐项
叠加，aligned 错挂 orientation 账另计叠加
共二）；非 Edge.Cuts 不计数。只入披露账、
非 finding，不取模归一。既有 fixture 计数
不变。

## 3. anchor oval × gr_line SE 偏移

几何 sound pin 锁定（YB 为同锚同图元 SW
面、XU 为 NE 面、YA 为 NW 面，本轮 oval
锚 SE 镜像防方向符号漂移）：横长胶囊
30x10（段 x-10..10 半径 5）+ SE 偏移水平
描边线段 (5,-12.5)-(25,-12.5) 宽 2（矩
x5..25/y-13.5..-11.5、两端帽 r1）。gap 公
式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与胶囊右端帽/顶/左端帽/底舌尖精确 0.5，
线心交叠舌负 gap；宽描边 4 外扩、零宽只
剩胶囊、旋转 90° 线转竖至 NE。元素
type/端帽心半径/矩外廓/胶囊外廓极值逐项
断言，文件解析零 unknown 四元素。

## 4. YB 交叉验证窄残留

四项全落地：`}` 前邻接豁免正则与 `${NAME}`
本体共用变量名字符集常量
`_MODEL_DOLLAR_VAR_NAME`（下划线/数字名相
邻只计后邻接一、连字符名非法本体与邻接共
二 pin）；后邻接点豁免口径明示（扩展名界
`%FOO%.step`/`${FOO}.step` 合法，
`%FOO%./`/`${FOO}./` 点段尾随点另账计一
不静默、不双计，注释与 pin）；报告表述同
步段首点收窄（README 披露清单明示前点豁免
只限段首隐藏段，取代 YB 报告 §1「段界」宽
表述）；`%VAR%` 正则抽常量
`_MODEL_ENV_VAR_NAME`（闭合/未闭合/相邻判
定三处共用）。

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
check1 51 / check2 69 / check3 179→180 /
check4 132 / kicad 209→211，总函数
852→855，coverage audit rc=0。结案门：提
交版树 `git archive 19f37df` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YD 提案

KiCad footprint model 路径段首空格形态完整
性披露 + 板框标注 effects font color 通道
整数值域完整性披露 + check3 anchor rect 与
gr_line SE 偏移舌形 gap，三面实质复核。
