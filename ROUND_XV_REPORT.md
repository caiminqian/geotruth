# Round XV 报告（queue H step 249）

基线 `3689289`，代码提交 `23a4c3e`（4 文件
+464/−8），本报告为第二提交。提交版树为
`git archive 23a4c3e`。

## 1. footprint model 路径 Windows 环境变量 %VAR% 形态

合成证明改前真洞：`%FOO%/a.step`、
`%KICAD6_3DMODEL_DIR%/a.step`、
`%PATH%/a.step`、`dir/%FOO%.step`、
`%FOO/a.step` 未闭合、`%%/a.step` 空名
全零计数静默，与字面路径不可区分；
KiCad 变量展开只认 `${NAME}`，`%VAR%`
不展开，模型文件声明在 KiCad 内不可复
现、偏差无从归因。

现逐个计一入 `footprint_unknown_count`：
闭合 `%NAME%`（NAME 字母/下划线起、字母
数字下划线连字符续，含 `%FOO-BAR%`）逐
个计（`%FOO%%BAR%/a.step` 共二），
`%NAME` 后跟分隔符未闭合计一，`%%` 空名
计一；环境变量形态跨度内的 `%XX` 不再另
计百分号编码账（`%AB%/a.step`、
`%A1%/a.step` 只计环境变量一），跨度外
`%XX` 照 XM 逐个计（`%FOO%/a%20b.step`
环境变量一与编码一共二，`%FOO%20b.step`
共享闭合 `%` 只计环境变量一）；裸 `%`
非变量/编码形态（`100%.step`、`%/a.step`）
与 `${NAME}` 合法形态零计不变，无扩展名
账逐项叠加（`dir/%FOO%` 共二）。路径畸形
只计路径一，重复 model 逐个判。只入披露
账、非 finding。

## 2. 板框标注 effects font face 字体名值域

合成证明改前真洞：face 只认单非空字符
串，纯数值名 `(face "123")`/`(face "1.5")`、
首尾空白 `(face " Arial")`、内部制表/换
行、零宽/私有区/未分配码点/控制字符前
缀、路径分隔符 `(face "dir/Arial")` 与合
法字体名同零计数静默，字体声明偏差无从
归因。

现值域外计一入 `board_edge_unknown_count`
（单槽一计、多缺陷不叠加）：纯数值、首
尾空白、内部非普通空格空白、非空白
Cc/Cf/Co/Cn 字符、`/` 与反斜杠任一在场
计一；内部普通空格（KiCad Font）、连字
符/数字后缀（Font-2）、可打印非 ASCII
字体名合法零计不变。非 Edge.Cuts 不计
数，共享口径同 justify/hide，适用于板框
标注与 footprint property effects（纯数
值名入 footprint 账计一）。只入披露账、
非 finding。既有 fixture 字体名
（KiCad Font/x/Arial/空串）计数不变，无
fixture 期望更新。

## 3. anchor rect × gr_line NE 偏移

几何 sound pin 锁定（XU 为 oval 锚同图元
NE 面，本轮 rect 锚防锚形漂移）：矩锚
30x10（x-15..15/y-5..5）+ NE 偏移水平
描边线段 (5,12.5)-(25,12.5) 宽 2（矩
x5..25/y11.5..13.5、两端帽 r1）。gap 公
式/容差同 XT：舌探针异网半径 2 圆，
min_gap 为铜外廓到舌心距离减 2，舌心距
外廓 2.5 得 0.5，坐标 .5 精确分数、容差
1e-9。线顶/线底/左端帽/右端帽/对角舌尖
与矩顶/底/左/右/角对角舌尖精确 0.5，线
心交叠舌负 gap；宽描边 4 外扩、零宽只
剩矩锚、旋转 90° 线转竖至 NW。元素
type/端帽心半径/矩外廓逐项断言，文件解
析零 unknown 四元素。

## 4. XU 交叉验证窄残留

两项全落地：设备前缀 lead>=2（此前只认
恰双分隔符，`///?/C:/a.step` 只计绝对与
`?` 非法字符共二、与 UNC 三分隔符照计
不对称；现双分隔符以上后跟 `?`/`.` 段
同计设备一，`///?/C:/a.step` 共四、
`///./C:/a.step` 共三、`////?/C:/a.step`
共四，同双分隔符形态 pin）；旧版 hide 在
effects 外口径明示（标注直挂 `(hide ...)`
本身合法只核值槽，但不抵 effects 内 hide
必备性——直挂在场而 effects 缺 hide 仍计
一，畸形直挂另计一共二，effects 全形态
时直挂不另计，注释与 pin 双落地）。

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
check1 51 / check2 69 / check3 172→173 /
check4 132 / kicad 195→197，总函数
831→834，coverage audit rc=0。结案门：提
交版树 `git archive 23a4c3e` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XW 提案

KiCad footprint model 路径 8.3 短文件名波
浪号形态完整性披露 + 板框 dimension
format prefix/suffix 文本值域完整性披露 +
check3 anchor circle 与 gr_line NE 偏移舌
形 gap，三面实质复核。
