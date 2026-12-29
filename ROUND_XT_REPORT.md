# Round XT 报告（queue H step 247）

基线 `74f1bb5`，代码提交 `88f6e9b`（6 文件
+567/−163），本报告为第二提交。提交版树为
`git archive 88f6e9b`。

## 1. footprint model 路径段尾随空格形态

合成证明改前真洞：`dir /a.step`、
`dir /sub /a.step` 段尾随普通空格（分隔符
前）与合法内部空格（`my model.step`/
`dir name/a.step`）同零计数静默——Win32 打
开时段尾随空格被剥离（同 XQ 段尾随点），
模型文件声明在 Windows 上不可复现、偏差无
从归因。

现逐段计一入 `footprint_unknown_count`：段
以普通空格结尾计一（多空格仍一、纯空格段
`dir/ /a.step` 照计、反斜杠分隔同口径）；
尾段尾随空格已由 XM 路径尾空白账计一
（path 已 strip，尾段不再以空格结尾，不双
计，`a.step ` 仍共一）；段内普通空格与段首
空格（`dir/ a.step`）、点前空格
（`a .step`）合法不收紧。与既有各账逐项叠
加不合并（`CON /a.step` 保留名一与尾随空
格一共二、`http://h /a.step` 协议一与尾随
空格一共二）。只入披露账、非 finding。

## 2. 板框标注 effects font bold/italic/line_spacing/color 必备性

合成证明改前真洞：font 只挂
face/size/thickness 缺粗体/斜体/行距/颜色
四槽与全形态同零计数静默（XM/XR 只扩
size/face/thickness），字形声明缺失无从归
因。

现非空 font 缺失逐个计一入
`board_edge_unknown_count`（空 font 已计一
不叠加、畸形在场只计值槽畸形不叠加缺失、
重复 font/effects 逐个判），非 Edge.Cuts
不计数，条数/段表不变。写出条件明示：
KiCad 四槽为可选节点、非默认（bold/italic
为 yes、line_spacing 非一、color 非默认）
时才写出，本账披露口径宽于写出条件、缺失
照计一（同 XS justify/XQ render_cache 先
例）。只入披露账、非 finding。

既有 fixture 更新注明：canonical 全形态补
四槽保原计数（test_kicad 113 处
`(thickness 0.15))`、check1/check2 各一处，
及 WB/WC 合法形态 thickness 0/bold 裸声明
补齐）；裸/畸形计数案期望 +缺四槽逐项注明
（WB 畸形案 15→18、WG/WH size 畸形案
6→10、XM 各案、XR 各案、XS 分解案）。

## 3. anchor rect × gr_rect fill solid NE 偏移

几何 sound pin 锁定（WX 为同锚同图元 SW 偏
移面、XL 为 circle 锚同图元 NE 面、XS 为
同锚 gr_poly NE 面，本轮 NE 镜像防方向符
号漂移）：矩锚 30x10 + NE 偏移矩
(16.5,6.5)..(26.5,16.5) 描边宽 2 fill
solid。gap 公式/容差注释（XR 交叉残留）：
舌探针为异网（VCC）半径 2 圆，min_gap =
min_el _distance(el, 舌圆)，即铜外廓到舌
心距离减舌半径 2；舌心置于距外廓 2.5 处
得 gap 0.5，负 gap 为舌圆与实心铜重叠。
坐标均为 .5 精确二进制分数、距离为轴向
差，浮点误差远小于容差 1e-9。硬编码推
导：块中心 (21.5,11.5)、半宽 5+描边半宽
1 => 实心外廓 15.5..27.5/5.5..17.5，北/
东舌心 (21.5,20)/(30,11.5) 距外廓
2.5-2=0.5；矩锚底/西舌心
(0,-7.5)/(-17.5,0) 距锚边 0.5；块心负
gap（fill none 腔心舌 2.0 对照）；宽描边
4 北舌外移、零宽 solid 仍成块，旋转 90°
块随转至 NW、矩锚转 10x30 南舌 0.5。元
素 type 有序/锚与块包围盒逐项断言，文件
解析零 unknown 二元素。

## 4. XS 交叉验证窄残留

三项全落地：justify/font 共享口径明示
（`_edge_effects_unknown` 为板框标注与
footprint property effects 共享，必备性同
口径入 footprint 账，property 全形态零计/
缺 justify 一/缺四槽四 pin）；utf-16-le
surrogatepass 防御（孤代理项经 UTF-8 解码
不可达、直构字符串不崩溃按一码元计，段长
utf-8 编码同防御）；冒号判定分支收敛
（scheme 命中即首冒号已入账——多字母协议
账/单字母盘符账只判定一次，XS 非法字符账
扣除同一首冒号不再重判，协议/盘符/余冒号
pin 不变）。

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
check1 51 / check2 69 / check3 170→171 /
check4 132 / kicad 191→193，总函数
825→828，coverage audit rc=0。结案门：提
交版树 `git archive 88f6e9b` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XU 提案

KiCad footprint model 路径 UNC/设备路径前
缀形态完整性披露 + 板框标注 effects hide
必备性披露 + check3 anchor oval 与 gr_line
NE 偏移舌形 gap，三面实质复核。
