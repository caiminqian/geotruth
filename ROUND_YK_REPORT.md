# Round YK 报告（queue H step 264）

基线 `2a036a1`，代码提交 `f519e62`（6 文件
+484/−2，含 YJ 交叉残留处置文件），
本报告为第二提交。提交版树为
`git archive f519e62`。

## 1. footprint model 路径花括号展开段形态

合成证明改前真洞：`{a,b}.step`、
`model{a,b}.step`、`dir/{a,b}/x.step`、
`{a..z}.step` 花括号展开形态与合法字
面段同零计数静默（YJ 只扩 glob 字符
类）；花括号展开在 shell/构建工具链中
被展开为多路径，字面花括号文件名跨工
具不可复现。

现剥离 scheme/盘符后的路径逐个展开组
计一入 `footprint_unknown_count`：组内
顶层逗号（`{a,b}`）或范围形态
（`{a..z}`/`{1..9}`，单字母/整数端点，
步长形态照计）成展开组，嵌套组逐个计
（`{a,{b,c}}` 外内共二、`{{a,b}}` 只内
层一），组内含分隔符照计
（`{a/b,c/d}.step` 一组）；无逗号无范围
`{a}`/空 `{}`/未闭合 `{a,b`/孤 `}` 字
面合法不收紧（shell 同口径不展开，
`{a...z}`/`{aa..zz}` 同），全角花括号
合法。`${NAME}` 变量形态豁免本账（变
量账另计，`${FOO,bar}` 畸形变量只计一
不双计）。与既有各账逐项叠加不合并
（盘符/协议/上跳/UNC/扩展名/段首/变
量邻接；保留名带展开组主干非保留名只
计展开一）。只入披露账、非 finding。既
有期望无更新（限定：本面无既有花括号
展开用例，变量形态期望不变）。

## 2. 板框标注重复 effects 节点内部

合成探针复核结论：现行口径无静默洞，
本轮为 sound pin 锁定。重复 effects 第
二起逐个计一入 `board_edge_unknown_count`，
内部畸形/必备性照核叠加不合并（WI 重
复内部照核、XM 重复逐个判既有口径）：
单全形态零计、重复合法一、三重复二、
重复空 effects 共二、重复畸形 size 共三
（重复一+畸形二）、重复缺槽共三；跨
gr_text/fp_text/gr_text_box/dimension
嵌套 gr_text 同账，footprint property
重复入 footprint 账（内部照核叠加、板
框账不计），非 Edge.Cuts 不计数不计条
数。对照 YI 重复 stroke 曾整段静默真
洞，effects 面已计、无代码改动，pin 防
重复判定漂移。既有期望无更新。

## 3. anchor oval × gr_arc NW 偏移

几何 sound pin 锁定（YI SE、YJ SW、XR
NE，本轮 NW 闭合 oval×gr_arc 四向、
防方向符号漂移）：横长胶囊 30x10（段
x-10..10 半径 5）+ NW 偏移四分之一弧
center (-30,20) r10 描边宽 2，实心扇
区填腔（扇区在圆心 SE 象限）。端帽半
径 1、舌探针半径 2：东端帽舌心
(-16.5,20)、北端帽舌心 (-30,33.5)、
对角外壁舌心圆心 + (13.5,13.5)/sqrt2、
胶囊东/西/北/南舌心精确 0.5；圆心与
扇区内舌负 gap（实心证据）；宽描边 4
东舌外移、零宽 solid 仍成扇区，旋转
90° 胶囊转竖弧随转至 SW。元素 type/
端帽/胶囊外廓逐项断言，文件解析零
unknown，元素数精确 30（构成：胶囊锚
多边形 1 + 弧端帽圆 2 + 扇区采样多边
形 27，YJ 同构成注释补齐）。

## 4. YJ 交叉验证窄残留

四项落地：coverage audit `_run_all` 本
模块过滤（`__module__ == __name__`，导
入同名 callable 不混入）+ 72 对账断言
（收集数与 README 分项逐名对账，增删
用例须同步）；check3 精确 30 元素构成
注释（YJ/YK 两处，胶囊 1+端帽 2+扇区
采样 27）；`step_repeat_unexpanded_draw_count`
命名表述统一（内部字段单数 draw +
`_count`、对外 coverage 键
`step_repeat_unexpanded_draws` 复数，两
名同一计数、注释按层区分，check4 字段
处固化）；glob 未闭合 `break` 口径注释
（段内再无 `]` 时其后 `[` 同样未闭合，
break 与逐字 continue 等价不漏计）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps
(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同；无 malformed/unclosed/
discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；
限定：coverage audit 72 真跑且收集数
对账断言在位）：check1 51 / check2 69 /
check3 187→188 / check4 132 / kicad
225→227，总函数 876→879。结案门：提
交版树 `git archive f519e62` 解包 52
字符等长路径复跑全套全 rc=0，验证树已
清理。

## 6. YL 提案

KiCad footprint model 路径命令替换段
（`$(...)` 式段）形态完整性披露 + 板框
标注重复 render_cache 节点内部完整性
披露 + check3 anchor oval 与 gr_circle
NW 偏移舌形 gap，三面实质复核。
