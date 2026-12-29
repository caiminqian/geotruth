# Round YB 报告（queue H step 255）

基线 `5afaa8c`，代码提交 `577641e`（4 文件
+459/−19），本报告为第二提交。提交版树为
`git archive 577641e`。

## 1. footprint model 路径 Windows 环境变量前后邻接拼接形态

合成证明改前真洞：`pre%FOO%/a.step` 前缀拼
接、`%FOO%bar/a.step` 后缀拼接与段界形态
`%FOO%/a.step` 同只计本体一静默（XV 只计
`%VAR%` 本体，XZ/YA 只扩 `${NAME}` 邻
接）；拼接形态展开边界（变量值首尾分隔符
与否）不可复现、偏差无从归因。

现闭合 `%NAME%` 前紧跟字符非 `/`、`\`、
`.`、`%` 且非路径首、后紧跟字符非 `/`、
`\`、`.` 且非路径结尾逐个计一入
`footprint_unknown_count`（`.` 为段界/扩展
名界，`.%FOO%/` 隐藏段与 `%FOO%.step` 主
干界不变）；相邻双变量 `%FOO%%BAR%/` 后邻
接计一、次变量前字 `%` 豁免不双计（同
XZ/YA 两向分账），闭合后余 `%` 非变量形态
`%FOO%%/` 不另计（XV pin 不变）；前后双拼
接 `a%FOO%b.step` 三账共三（XW 期望一更新
注明），共享闭合 `%FOO%20b.step` 后邻接另
计一共二（XV 期望一更新注明，编码账仍不
双计），相邻双变量共三（XV 期望二更新注
明）。未闭合/空名形态只计本体一不叠邻接。
只入披露账、非 finding。既有 fixture 计数
不变（XV/XW 三案期望更新如上）。

## 2. 板框标注 at 角度值域界

合成证明改前真洞：WE 只认有限带符号数，
`(at 1 2 720)`/`(at 1 2 -720)` 超一整圈未
归一角度与合法角度同零计数静默（XH 只扩
model rotate 分量界）；KiCad 写出角度归一在
[-360, 360] 度内，超界声明方向等价但非写
出形态、偏差无从归因。

现超界计一入 `board_edge_unknown_count`
（360 整圈合法、畸形角度既有计一不双计，
重复 at 逐个判、坐标畸形与多余 token 逐项
叠加）；dimension 嵌套 gr_text 递归同口
径，非 Edge.Cuts 不计数。只入披露账、非
finding，不取模归一。既有 fixture 计数不
变。

## 3. anchor oval × gr_line SW 偏移

几何 sound pin 锁定（YA 为同锚同图元 NW
面、XU 为 NE 面，本轮 oval 锚 SW 镜像防方
向符号漂移）：横长胶囊 30x10（段
x-10..10 半径 5）+ SW 偏移水平描边线段
(-25,-12.5)-(-5,-12.5) 宽 2（矩
x-25..-5/y-13.5..-11.5、两端帽 r1）。gap
公式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距外
廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与胶囊右端帽/顶/左端帽/底舌尖精确 0.5，
线心交叠舌负 gap；宽描边 4 外扩、零宽只
剩胶囊、旋转 90° 线转竖至 SE。元素
type/端帽心半径/矩外廓/胶囊外廓极值逐项
断言，文件解析零 unknown 四元素。

## 4. YA 交叉验证窄残留

三项全落地：前邻接豁免收窄（`.` 豁免只限
段首点，`a.${FOO}/`/`a.%FOO%/` 照计一；
花括号豁免只限相邻变量闭合 `}` 与嵌套外
层 `${` 的 `{`，字面 `}${FOO}/`/`{${FOO}/`
照计一，相邻/嵌套豁免不变，`${NAME}` 与
`%VAR%` 同口径 pin）；Cf 连接符口径明示
（ZWJ U+200D/ZWNJ U+200C 逐个计披露、emoji
本体零计，注释与 pin）；空白集合注释补
`\v`/`\f`（合法空白集仅普通空格/换行/制
表/回车，`\v` 垂直制表/`\f` 换页不在集内
照计，XY 文本值域注释明示）。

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
check1 51 / check2 69 / check3 178→179 /
check4 132 / kicad 207→209，总函数
849→852，coverage audit rc=0。结案门：提
交版树 `git archive 577641e` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. YC 提案

KiCad footprint model 路径内部点段（`/./`）
形态完整性披露 + 板框 dimension orientation
角度值域界完整性披露 + check3 anchor oval
与 gr_line SE 偏移舌形 gap，三面实质复核。
