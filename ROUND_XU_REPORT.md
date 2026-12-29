# Round XU 报告（queue H step 248）

基线 `6f6b235`，代码提交 `cdb9a63`（6 文件
+617/−169），本报告为第二提交。提交版树为
`git archive cdb9a63`。

## 1. footprint model 路径 UNC/设备路径前缀形态

合成证明改前真洞：双分隔符网络共享
`\\server\share\a.step`、`//server/share/a.step`
只按普通绝对路径计一、与本地绝对
`/server/share/a.step` 同零区分静默；
`\\?\C:\models\a.step` 设备前缀靠 `?` 非法
字符账误账（共三）、`\\.\C:\models\a.step`
只剩冒号账（共二），网络共享/设备命名空间
声明偏差无从归因。

现无 scheme 时首部双分隔符（`/ \` 任意组合、
含三个以上）后跟服务器段计 UNC 一，与绝对
账叠加共二（XK `//server/a.step` 期望 1→2
注明；上跳段、裸 `$` 变量账逐项叠加，
`\\localhost\c$\a.step` 共三）；双分隔符后
`?`/`.` 段为设备前缀（`\\?\`、`\\.\`、
`//?/`、`//./`）计设备一、不再计 UNC，`?`
非法字符/冒号账逐项叠加不合并
（`\\?\C:\models\a.step` 共四、
`\\?\UNC\server\share\a.step` 只计设备一不叠
UNC 关键词共三）；单分隔符本地绝对只计一、
scheme 权威（`file://server/share/a.step`）
只计协议一、`..` 首段不计 UNC
（`//../a.step` 绝对一+上跳一共二）不收紧。
只入披露账、非 finding。

## 2. 板框标注 effects hide 必备性

合成证明改前真洞：effects 只挂 font+justify
缺 hide 与全形态同零计数静默（XM/XS 只扩
font/justify，此前注释「hide 可选不虚构」
本轮收回），可见性声明缺失无从归因。

现非空 effects 缺 hide 计一入
`board_edge_unknown_count`（空 effects 已计
一不叠加、畸形 hide 在场只计值槽畸形不叠加
缺失、重复 effects 逐个判），非 Edge.Cuts
不计数，条数/段表不变。写出条件明示：
KiCad hide 为可选节点、默认可见时可省略，
本账披露口径宽于写出条件、缺失照计一（同
XS justify/XQ render_cache 先例）；共享口径
同 justify，适用于板框标注与 footprint
property effects（入 footprint 账）。只入披
露账、非 finding。

既有 fixture 更新注明：canonical 全形态补
`(hide no)` 135 处（test_kicad 133、check1/
check2 各一）保原计数；裸/畸形计数案期望
+缺 hide 逐项注明（WA 22→23、WB 13→16、
WG/WH 10→11、WI 重复 effects 案 3→4、XM
各案、XN size 畸形案 2→3、XS 各案、XT
property 缺 justify 案 1→2）。

## 3. anchor oval × gr_line NE 偏移

几何 sound pin 锁定（WR 为同锚同图元 SW 偏
移面，本轮 NE 镜像防方向符号漂移）：横长胶
囊 30x10（段 x-10..10 半径 5）+ NE 偏移水
平描边线段 (5,12.5)-(25,12.5) 宽 2（矩
x5..25/y11.5..13.5、两端帽 r1）。gap 公式/
容差同 XT：舌探针异网半径 2 圆，min_gap
为铜外廓到舌心距离减 2，舌心距外廓 2.5 得
0.5，坐标 .5 精确分数、容差 1e-9。线顶/线
底/左端帽/右端帽/对角舌尖与胶囊右端帽/顶/
左端帽舌尖精确 0.5，线心交叠舌负 gap；宽
描边 4 外扩、零宽只剩胶囊、旋转 90° 线转
竖至 NW（x=-12.5/y5..25）。元素 type/端帽
心半径/矩外廓/胶囊外廓极值逐项断言，文件
解析零 unknown 四元素。

## 4. XT 交叉验证窄残留

两项全落地：盘符段逐段判定剥离+pin（单字
母盘符此前不剥离、首段含盘符参与逐段判定
——`C:CON.step` 保留名漏计、`C:./a.step`
尾随点误账，与协议剥离口径不一致；现盘符
前缀同协议剥离后再逐段判定，盘符本身仍只
计一、余冒号账不变，`C:CON.step` 共二、
`C:./a.step` 共一、`C:../a.step` 共二、
中段冒号 `dir/C:/a.step` 只计冒号一 pin）；
check3_mod 显式导入注释（test_check3 文件头
明示模块别名一次绑定、舌形 gap 直调私有
`_distance` 不靠局部/星号导入）。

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
check1 51 / check2 69 / check3 171→172 /
check4 132 / kicad 193→195，总函数
828→831，coverage audit rc=0。结案门：提
交版树 `git archive cdb9a63` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XV 提案

KiCad footprint model 路径 Windows 环境变
量 `%VAR%` 形态完整性披露 + 板框标注
effects font face 字体名值域完整性披露 +
check3 anchor rect 与 gr_line NE 偏移舌形
gap，三面实质复核。
