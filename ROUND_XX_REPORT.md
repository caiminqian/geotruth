# Round XX 报告（queue H step 251）

基线 `7e87bfc`，代码提交 `5182b66`（4 文件
+410/−14），本报告为第二提交。提交版树为
`git archive 5182b66`。

## 1. footprint model 路径混合分隔符形态

合成证明改前真洞：`dir/sub\a.step`、
`dir\sub/a.step`、
`${KICAD6_3DMODEL_DIR}\sub/a.step` 与纯
斜杠/纯反斜杠相对路径同零计数静默；反斜
杠在 POSIX 上非分隔符、为文件名普通字
符，混合形态声明跨平台不可复现、偏差无
从归因。

现剥离 scheme/盘符前缀后的目录路径同时
含 `/` 与 `\` 计一入
`footprint_unknown_count`（形态一计、多
次切换不叠加，同绝对/UNC/scheme 形态账
口径）；纯斜杠与纯反斜杠合法不变，
scheme 权威双分隔符已剥离不入判
（`http:\/h/a.step`、`http:/\h/a.step` 只
计协议一），权威后混合照计
（`http://h/a\b.step` 协议一与混合一共
二）；UNC/盘符/变量路径混合与既有各账逐
项叠加（`//server/share\a.step` 绝对+
UNC+混合共三，`C:\models/a.step` 盘符+
混合共二，保留名 `dir/CON\a/b.step` 共
二）。只入披露账、非 finding。既有
fixture 期望更新注明：XU 混合 UNC 首段案
2→3，XM `http:\\h/a.step` 权威后混合案
1→2。

## 2. 板框 dimension format override_value 文本值域

合成证明改前真洞：XW 只扩 prefix/suffix
值域，override_value 非空后制表/换行、
零宽/私有区/未分配码点/控制字符与合法
覆盖文本同零计数静默，尺寸标注覆盖文本
不可见偏差无从归因。

现同值域计一入 `board_edge_unknown_count`
（单槽一计、多缺陷不叠加，空/纯空白已
由 XB 空值账计一不双计）：非普通空格空
白或非空白 Cc/Cf/Co/Cn 字符任一在场计
一；override 为整段显示文本、非分隔槽，
首尾普通空格为不可见偏差同计一（与
prefix/suffix 首尾分隔空格合法分账），
内部普通空格（`"10 mm"`）、可打印非
ASCII（Ø/中文）、纯数值合法不变。非
Edge.Cuts 不计数，重复 override 逐个判
（重复一与两槽值域各一共三）。只入披露
账、非 finding。既有 fixture
override_value（`"10mm"`/`"10"`）计数不
变，无 fixture 期望更新。

## 3. anchor circle × gr_line SE 偏移

几何 sound pin 锁定（XW 为同锚同图元 NE
面，本轮 SE 镜像防方向漂移）：锚圆短边
半径 5 + SE 偏移水平描边线段
(5,-12.5)-(25,-12.5) 宽 2（矩
x5..25/y-13.5..-11.5、两端帽 r1）。gap
公式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距
外廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与锚圆顶/底/左/右/对角舌尖精确 0.5，线
心交叠舌负 gap；宽描边 4 外扩、零宽只
剩锚圆、旋转 90° 线转竖至 NE、锚圆不
变。元素 type/圆心半径/端帽心半径/矩外
廓逐项断言，文件解析零 unknown 四元素。

## 4. XW 交叉验证窄残留

三项全落地：别名正则编号 `\d*` 改
`[0-9]*`（只认 ASCII 数字，
`MODEL~١.step`/`MODEL~1١.step` 非 Win32
别名形态合法零计 pin）；隐藏段口径明示
（点起段 `.hidden/a.step`、
`dir/.hidden/a.step`、`.a.step` 为 POSIX
隐藏文件/目录字面形态、合法零计，不入
保留名/尾随点/别名账）；重复 suffix 对
称用例（与 XW 重复 prefix 同口径，重复
一与两槽值域各一共三）。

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
check1 51 / check2 69 / check3 174→175 /
check4 132 / kicad 199→201，总函数
837→840，coverage audit rc=0。结案门：提
交版树 `git archive 5182b66` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XY 提案

KiCad footprint model 路径波浪号家目录展
开形态（`~/`、`~user/`）完整性披露 + 板
框标注 gr_text/fp_text 文本值域完整性披
露 + check3 anchor circle 与 gr_line SW
偏移舌形 gap，三面实质复核。
