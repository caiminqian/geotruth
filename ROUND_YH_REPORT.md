# Round YH 报告（queue H step 261）

基线 `64b5a8c`，代码提交 `0d10d7d`（4 文件
+440/−17），本报告为第二提交。提交版树为
`git archive 0d10d7d`。

## 1. footprint model 路径段首井号形态

合成证明改前真洞：`#model.step`、
`dir/#model.step`、`dir/##models/a.step`
段首 ASCII 井号（URL fragment 式段）与
合法段内井号（`my#model.step`、尾片段
`a.step#frag` 只计扩展名一）同零计数
静默；段首井号在 URL/脚本工具链中被当
fragment 起点或注释吞没（裸 `#` 段同），
模型文件声明跨工具不可复现。

现剥离 scheme/盘符后的段逐段计一入
`footprint_unknown_count`：段以 `#` 起计一
（多井号仍一、裸 `#`/`##` 段照计、尾段
与目录段同口径）；段内井号、全角井号
（非 ASCII）合法不收紧，段首空格/连字
符/感叹号/加号后井号只入 YD/YE/YF/YG
段首账不双计，段首井号后连字符只计段
首井号一。与既有各账逐项叠加不合并
（`C:/#a.step` 盘符一与段首一共二、
`#${FOO}/a.step` 段首一与变量前邻接一共
二、`#%FOO%/a.step` 本体/前邻接/段首三
账共三）；保留名段首井号 `dir/#CON/a.step`
主干带井号非保留名、只计段首一。只入披
露账、非 finding。既有期望更新一项：
XQ 井号键帽 `#`+VS16+U+20E3+`.step`
0→1（VS16 豁免不变、段首井号账计一），
逐项注明。

## 2. 板框图形直挂 width 节点值域（重复内部）

合成证明改前真洞：首声明 width 值域自
VX 起已核（缺槽/多余 token/非数/负值逐
项计），但首合法绑定后重复 width（含旧
式直挂）只计重复一——
`(stroke (width 0)) (width abc)` 非数、
`(width -1)` 负值、`(width)` 缺槽、
`(width 0 extra)` 多余 token 与重复合法
值同计一静默（YG fill 重复内部已叠加共
二，width 未扩）；重复声明内部偏差无从
归因。

现 `_edge_stroke_width` 重复一与内部畸形
一逐项叠加入 `board_edge_unknown_count`：
重复非数/负值/缺槽/多余 token 共二，重
复合法只计重复一、绑定首胜与非零判定不
变；首畸形后续合法补位绑定口径不变（畸
形不占槽、补位非重复，双畸形逐个计共
二）；stroke 内重复与直挂重复同核，
gr_*/fp_* 板框图形同核，非 Edge.Cuts 不
计数。只入披露账、非 finding。既有期望
无更新（既有重复 width 内部皆合法、计数
不变），既有 fixture 计数不变。

## 3. anchor rect × gr_arc SE 偏移

几何 sound pin 锁定（XP 为同锚同图元 NE
面、YG 为 NW 面、WZ 为 SW 面，本轮 SE
镜像四向闭合防方向符号漂移）：矩锚
30x10（x-15..15/y-5..5）+ SE 偏移四分
之一弧 center (30,-20) r10 描边宽 2，实
心扇区填腔（扇区在圆心 SW 象限）。端帽
半径 1、舌探针半径 2：西端帽舌心
(16.5,-20)、南端帽舌心 (30,-33.5)、对
角外壁舌心圆心 + (-13.5,-13.5)/sqrt2、
锚西/北舌心 (-17.5,0)/(0,7.5) 精确
0.5；圆心与扇区内舌负 gap（实心证
据）；宽描边 4 西舌外移、零宽 solid 仍
成扇区，旋转 90° 矩转竖弧随转至 NE。元
素 type/端帽/矩外廓逐项断言，文件解析
零 unknown。

## 4. YG 交叉验证窄残留

一项落地：重复 fill 显式 isinstance 判定
（嵌套 token `(fill (solid))` 首/重复
pin 各计一/共二，不靠 str() 化后偶然不
匹配；首/重复两分支同口径）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo fixture，`json.dumps
(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字一致：
check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改
前改后相同、cmp 逐字一致；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 184→185 /
check4 132 / kicad 219→221，总函数
867→870，coverage audit rc=0。结案门：
提交版树 `git archive 0d10d7d` 解包 52
字符等长路径复跑全套全 rc=0，验证树已
清理。

## 6. YI 提案

KiCad footprint model 路径段首 at 符号
（提及式段）形态完整性披露 + 板框图形
重复 stroke 节点内部完整性披露 +
check3 anchor oval 与 gr_arc SE 偏移舌
形 gap，三面实质复核。
