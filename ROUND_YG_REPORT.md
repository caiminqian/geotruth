# Round YG 报告（queue H step 260）

基线 `d56d81e`，代码提交 `dbb61cc`（4 文件
+402/−7），本报告为第二提交。提交版树为
`git archive dbb61cc`。

## 1. footprint model 路径段首加号形态

合成证明改前真洞：`+model.step`、
`dir/+model.step`、`dir/++models/a.step`
段首 ASCII 加号（URL 空格编码式段）与
合法段内加号（`my+model.step`）同零计数
静默；段首加号在 URL/表单编码工具链中
被解码为空格（裸 `+` 段同），模型文件
声明跨工具不可复现。

现剥离 scheme/盘符后的段逐段计一入
`footprint_unknown_count`：段以 `+` 起计一
（多加号仍一、裸 `+`/`++` 段照计、尾段
与目录段同口径）；段内加号、全角加号
（非 ASCII）合法不收紧，段首空格/连字
符/感叹号后加号只入 YD/YE/YF 段首账不
双计，段首加号后连字符只计段首加号一。
与既有各账逐项叠加不合并（`C:/+a.step`
盘符一与段首一共二、`+${FOO}/a.step` 段
首一与变量前邻接一共二、`+%FOO%/a.step`
本体/前邻接/段首三账共三）；保留名段首
加号 `dir/+CON/a.step` 主干带加号非保留
名、只计段首一。只入披露账、非
finding。既有期望无更新（无既有用例含
段首加号段）。

## 2. 板框图形 fill 枚举值域（重复内部）

合成证明改前真洞：首声明 fill 枚举自
VY 起已核（none/solid/hatch/outline/
background 五值、枚举外/缺槽/多余逐项
计），但首合法绑定后重复 fill 只计重复
一——`(fill none) (fill bogus)` 枚举外
值、`(fill none) (fill solid extra)` 多
余 token 与重复合法值同计一静默（YF
stroke type 重复 dashed 已重复一与枚举
外一叠加共二，fill 未扩）；重复声明内
部偏差无从归因。

现 `_edge_fill` 重复一与内部畸形一逐项
叠加入 `board_edge_unknown_count`：重复
枚举外/缺槽/多余 token 共二，重复合法
只计重复一、绑定首胜与 non-none 判定不
变；首畸形后续合法补位绑定口径不变（畸
形不占槽、补位非重复，双畸形逐个计共
二）；gr_*/fp_* 板框图形同核，非
Edge.Cuts 不计数。只入披露账、非
finding。既有期望无更新（VY 案重复合法
fill 内部合法、计数不变），既有 fixture
计数不变。

## 3. anchor rect × gr_arc NW 偏移

几何 sound pin 锁定（XP 为同锚同图元 NE
面、WZ 为 SW 面，本轮 NW 镜像防方向符
号漂移）：矩锚 30x10（x-15..15/y-5..5）
+ NW 偏移四分之一弧 center (-30,20)
r10 描边宽 2，实心扇区填腔（扇区在圆
心 NE 象限）。端帽半径 1、舌探针半径
2：东端帽舌心 (-16.5,20)、北端帽舌心
(-30,33.5)、对角外壁舌心圆心 +
(+13.5,+13.5)/sqrt2、锚东/南舌心
(17.5,0)/(0,-7.5) 精确 0.5；圆心与扇
区内舌负 gap（实心证据）；宽描边 4 东舌
外移、零宽 solid 仍成扇区，旋转 90° 矩
转竖弧随转至 SW。元素 type/端帽/矩外
廓逐项断言，文件解析零 unknown。

## 4. YF 交叉验证窄残留

两项落地、一项可选未动：stroke type 显
式 isinstance 判定（嵌套 token
`(type (nested))`、`(type (solid))` pin
各计一，不靠 str() 化后偶然不匹配）；
check3 冗余断言处置为可选，YF/YG 两用
例无重复断言行，未改。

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
check1 51 / check2 69 / check3 183→184 /
check4 132 / kicad 217→219，总函数
864→867，coverage audit rc=0。结案门：
提交版树 `git archive dbb61cc` 解包 52
字符等长路径复跑全套全 rc=0，验证树已
清理。

## 6. YH 提案

KiCad footprint model 路径段首井号（URL
fragment 式段）形态完整性披露 + 板框图
形直挂 width 节点值域完整性披露 +
check3 anchor rect 与 gr_arc SE 偏移舌
形 gap（rect×gr_arc 四向闭合），三面实
质复核。
