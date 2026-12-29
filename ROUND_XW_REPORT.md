# Round XW 报告（queue H step 250）

基线 `2294eef`，代码提交 `951394c`（4 文件
+452/−11），本报告为第二提交。提交版树为
`git archive 951394c`。

## 1. footprint model 路径 8.3 短文件名波浪号形态

合成证明改前真洞：`MODEL~1.step`、
`PROGRA~1/a.step`、`ABCDE~12.step`、
`dir/MODEL~2.wrl` 全零计数静默，与字面
长文件名不可区分；Windows 8.3 短文件名
别名由文件系统按目录内容生成、跨机/跨
目录不稳定，模型文件声明不可移植、偏差
无从归因。

现逐段计一入 `footprint_unknown_count`：
段主干（首点前）为一至六个非空白/非波
浪号字符 + `~` + 非零起数字、且主干总
长不超八字符（`ABCDE~12` 同认、
`ABCDEF~12` 主干九字不认），目录段与
尾段同口径；扩展名不设限（别名主干挂
`.step` 长扩展名照计，披露口径宽于严格
8.3 写出形态，字面文件恰名
`MODEL~1.step` 亦只计披露）。波浪号非
别名形态合法不变：`backup~.step`、
`~model.step`、`model~draft.step`、
`longfilename~1.step`、`a~1b.step`、
`MODEL~0.step`（别名编号非零起）、
`my file~1.step`。与扩展名/保留名/目录
账逐项叠加不合并
（`LONGDI~1/LONGFI~1.STE` 别名二与扩
展名一共三，`MODEL~1` 别名一与扩展名
一共二）；路径畸形只计路径一，重复
model 逐个判。只入披露账、非 finding。
既有 fixture 无波浪号路径，计数不变。

## 2. 板框 dimension format prefix/suffix 文本值域

合成证明改前真洞：两槽只认单字符串，
制表/换行等非普通空格空白、零宽/私有
区/未分配码点/控制字符与合法标注文本
同零计数静默，尺寸标注文本不可见偏差无
从归因。

现值域外计一入 `board_edge_unknown_count`
（单槽一计、多缺陷不叠加，两槽各自
判）：非普通空格空白或非空白
Cc/Cf/Co/Cn 字符任一在场计一；空串
（KiCad 恒写形态）、普通空格含首尾分
隔空格（`" mm"`/`"2x "`）、可打印非
ASCII（Ø/±/中文）、纯数值与斜杠文本合
法不变。非 Edge.Cuts 不计数，重复
prefix 逐个判（重复一与两槽值域各一共
三）。只入披露账、非 finding。既有
fixture prefix/suffix（空串/P/S）计数不
变，无 fixture 期望更新。

## 3. anchor circle × gr_line NE 偏移

几何 sound pin 锁定（XV 为 rect 锚、XU
为 oval 锚同图元 NE 面，本轮 circle 锚
防锚形漂移）：锚圆短边半径 5 + NE 偏移
水平描边线段 (5,12.5)-(25,12.5) 宽 2
（矩 x5..25/y11.5..13.5、两端帽 r1）。
gap 公式/容差同 XT：舌探针异网半径 2
圆，min_gap 为铜外廓到舌心距离减 2，
舌心距外廓 2.5 得 0.5，坐标 .5 精确分
数、容差 1e-9。线顶/线底/左端帽/右端
帽/对角舌尖与锚圆顶/底/左/右/对角舌尖
精确 0.5，线心交叠舌负 gap；宽描边 4
外扩、零宽只剩锚圆、旋转 90° 线转竖至
NW、锚圆不变。元素 type/圆心半径/端帽
心半径/矩外廓逐项断言，文件解析零
unknown 四元素。

## 4. XV 交叉验证窄残留

四项全落地：环境变量名 Unicode/ASCII 口
径明示+pin（名首 Unicode 字母或下划线、
续 Unicode 词字符或连字符，`%中文%`/
`%café%`/`%_FOO%` 同计一、非
ASCII-only；数字/连字符起、名内点/空格
非变量形态零计，`%1FOO%` 只计 `%1F`
编码一、`%9%` 两账皆不入）；face 表达
式显式括号（any 内两析取括号化，同形
prefix/suffix 表达式一并括号化，不靠
and/or 优先级默会）；`_signed_mm` 形态
注释+pin（纯数值按 float 有限有界形态
判，`1e3`/`+1`/`.5`/`1_000`/全角数字
计一，`inf`/`nan`/`1e999` 非有限不入
数值账合法零计）；环境变量边界 pin（段
内闭合 `a%FOO%b.step` 照计一、闭合后
余 `%` 的 `%FOO%%/a.step` 只共一）。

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
check1 51 / check2 69 / check3 173→174 /
check4 132 / kicad 197→199，总函数
834→837，coverage audit rc=0。结案门：提
交版树 `git archive 951394c` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XX 提案

KiCad footprint model 路径混合分隔符
（`/` 与 `\` 混用）形态完整性披露 + 板
框 dimension format override_value 文本
值域完整性披露 + check3 anchor circle 与
gr_line SE 偏移舌形 gap，三面实质复核。
