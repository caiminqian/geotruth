# Round YI 报告（queue H step 262）

基线 `7afd347`，代码提交 `829f000`（4 文件
+473/−17），本报告为第二提交。提交版树为
`git archive 829f000`。

## 1. footprint model 路径段首 at 符号形态

合成证明改前真洞：`@model.step`、
`dir/@model.step`、`dir/@@models/a.step`
段首 ASCII at 符号（提及式段）与合法段内
at 符号（`my@model.step`）同零计数静默；
段首 at 符号在 shell/构建工具链中被当响应
文件、作用域包或提及标记吞没改写（裸
`@`/`@@` 段同），模型文件声明跨工具不可
复现。

现剥离 scheme/盘符后的段逐段计一入
`footprint_unknown_count`：段以 `@` 起计一
（多 at 符号仍一、裸 `@`/`@@` 段照计、尾
段与目录段同口径）；段内 at 符号、全角 at
符号（非 ASCII）合法不收紧，段首空格/连
字符/感叹号/加号/井号后 at 符号只入
YD/YE/YF/YG/YH 段首账不双计，段首 at 符
号后连字符只计段首 at 符号一。与既有各账
逐项叠加不合并（`C:/@a.step` 盘符一与段
首一共二、`@${FOO}/a.step` 段首一与变量
前邻接一共二、`@%FOO%/a.step` 本体/前邻
接/段首三账共三）；保留名段首 at 符号
`dir/@CON/a.step` 主干带 at 符号非保留
名、只计段首一。只入披露账、非 finding。
既有期望无更新（限定：本面无既有段首 at
符号用例）。

## 2. 板框图形重复 stroke 节点内部

合成证明改前真洞：首 stroke 合法绑定后第
二 stroke 只挂合法 type/color
（`(stroke (width 0)) (stroke (type
dash))`）、空 stroke、合法 type+color 全
套重复均零计数静默（width 重复自 VX/YH、
type/color 内部自 YF/YE 已核，但 stroke
声明本身重复、哪份生效无从归因）；三
stroke 同零计数。

现 `_edge_unknown_subnodes` 第二起 stroke
逐个计一入 `board_edge_unknown_count`，内
部 width/type/color/未知子节点/裸 token
照核逐项叠加不合并（全畸形第二 stroke 本
体一 + width 重复一 + type 一 + color 一
+ 未知一 + 裸一共六）；首空 stroke 后合
法 stroke 计重复一、width 绑定照常（容器
在场即声明在场，与 fill/width 畸形不占槽
口径差异明示），首 width 畸形后补位绑定
不变；直挂 width 与单 type-only stroke
并存非重复 stroke、零计不变；非
Edge.Cuts 不计数，fp_* 同核。只入披露
账、非 finding。既有期望更新三案（限定：
除此三案外既有期望无更新）：VX arc 双
stroke unknown 8→9、YE/YF 重复 stroke 案
2→3，逐项注明。

## 3. anchor oval × gr_arc SE 偏移

几何 sound pin 锁定（XR 为同锚同图元 NE
面、YH 为 rect 锚 SE 面，本轮 oval 锚 SE
镜像防方向符号漂移）：横长胶囊 30x10（段
x-10..10 半径 5）+ SE 偏移四分之一弧
center (30,-20) r10 描边宽 2，实心扇区填
腔（扇区在圆心 SW 象限）。端帽半径 1、舌
探针半径 2：西端帽舌心 (16.5,-20)、南端
帽舌心 (30,-33.5)、对角外壁舌心圆心 +
(-13.5,-13.5)/sqrt2、胶囊东/西/北/南舌
心 (17.5,0)/(-17.5,0)/(0,7.5)/(0,-7.5)
精确 0.5；圆心与扇区内舌负 gap（实心证
据）；宽描边 4 西舌外移、零宽 solid 仍成
扇区，旋转 90° 胶囊转竖弧随转至 NE。元
素 type/端帽/胶囊外廓逐项断言，文件解析
零 unknown。

## 4. YH 交叉验证窄残留

两项落地：重复 width 嵌套 token
`(width (0))` 显式 isinstance 判定（首/重
复两分支同口径，pin 各计一/叠加共三，不
靠 `_size_mm` 对 list 返回 None 的偶然路
径）；报告期望表述加限定词惯例（本报告
§1/§2 期望更新均带限定范围）。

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
check1 51 / check2 69 / check3 185→186 /
check4 132 / kicad 221→223，总函数
870→873，coverage audit rc=0。结案门：
提交版树 `git archive 829f000` 解包 52
字符等长路径复跑全套全 rc=0，验证树已
清理。注：coverage audit 脚本无
`__main__` 入口、plain runner 直跑为空
转 rc=0；import runner 单跑其
`test_step_repeat_unexpanded_blocks_keep_track_suppression`
在基线 `7afd347` 同样失败（既有失败、非
本轮引入），待后续轮次处置。

## 6. YJ 提案

KiCad footprint model 路径 glob 括号段
（字符类式段）形态完整性披露 + 板框图形
直挂 width 与 stroke 并存形态完整性披露
+ check3 anchor oval 与 gr_arc SW 偏移舌
形 gap，三面实质复核。
