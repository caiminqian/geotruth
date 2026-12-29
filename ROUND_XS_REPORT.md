# Round XS 报告（queue H step 246）

基线 `3e53a24`，代码提交 `78a0a65`（6 文件
+540/−154），本报告为第二提交。提交版树为
`git archive 78a0a65`。

## 1. footprint model 路径 Windows 非法字符形态

合成证明改前真洞：`a<b>.step`/`a|b.step`/
`a*b.step`/`a?b.step`/含引号与
`dir/a:b.step`/`./a:b.step` 中段冒号全零计数
静默——Win32 文件名禁用 `<>:"|?*`（冒号另作
盘符/ADS 分隔），模型文件声明在 Windows 上
不可落盘/打开，偏差无从归因。

现逐字计一入 `footprint_unknown_count`：
`<>"|?*` 每字计一（`<<a>>.step` 计四、
`dir*/a?.step` 计二）；冒号扣除已由协议/盘符
账计一的首冒号后逐个计（`dir:name/a.step` 与
`C:/a.step` 仍共一，`a:b:c.step` 盘符一与余
冒号一共二，`/a:b.step` 绝对一与冒号一叠
加）；`?` 查询串与扩展名账逐项叠加
（`a.step?dl=1` 共二、`http://h/a.step?dl=1`
协议/扩展名/? 三账共三，XL/XM 查询串 pin 同
步更新，`a.step#frag` 仍只计扩展名一）。合法
标点（`# + ( ) [ ] ' , ; = @ ! ~`）不收紧。
只入披露账、非 finding。

## 2. 板框标注 effects justify 必备性

合成证明改前真洞：effects 只挂 font、
font+hide 缺 justify 与全形态同零计数静默
（XM/XR 只扩 font 及其内槽），对齐声明缺失
无从归因。

现非空 effects 缺 justify 计一入
`board_edge_unknown_count`（空 effects 已计一
不叠加、畸形/空 justify 在场只计值槽畸形不
叠加缺失、重复 effects 逐个判），非
Edge.Cuts 不计数，条数/段表不变；hide 可选
不虚构。写出条件明示：KiCad justify 为可选
节点、默认居中时可省略（同 render_cache 先
例），披露口径宽于写出条件、缺失照计一。只
入披露账、非 finding。

既有 fixture 更新注明：canonical 全形态补
justify 保原计数（test_kicad 97 处
`(effects (font (face "KiCad Font") (size 1 1)
(thickness 0.15))`、check1/check2 各一处 1.27
形态及 WA/WB/WC/WG/WH/XN/XR 合法形态，WA/XN
原有 justify 两处去重）；裸/畸形计数案期望
+缺 justify 逐项注明（WI hide 案 3→4、WI 重
复 effects 案 2→3、WJ hide 案 4→5、WG/WH
size 畸形案 5→6、XM 各案 +1、XN size 畸形
案 1→2）。

## 3. anchor rect × gr_poly fill solid NE 偏移

几何 sound pin 锁定（XA 为同锚同图元 SW 偏移
面、XI 为 circle 锚同图元 NE 面，本轮 NE 镜
像防方向符号漂移）：矩锚 30x10 + NE 偏移方
块 gr_poly 四点 (16.5,6.5)..(26.5,16.5) 描
边宽 2 fill solid。gap 公式/容差注释（XR 交
叉残留）：舌探针为异网（VCC）半径 2 圆，
min_gap = min_el _distance(el, 舌圆)，即铜
外廓到舌心距离减舌半径 2；舌心置于距外廓
2.5 处得 gap 0.5，负 gap 为舌圆与实心铜重
叠。坐标均为 .5 精确二进制分数、距离为轴向
差，浮点误差远小于容差 1e-9。硬编码推导：
块外廓 15.5..27.5/5.5..17.5，北/东舌心
(21.5,20)/(30,11.5) 距外廓 2.5-2=0.5；矩
锚底/西舌心 (0,-7.5)/(-17.5,0) 距锚边 0.5；
块心负 gap（fill none 腔心舌 2.0 对照）；宽
描边 4 北舌外移、零宽 solid 仍成块，旋转
90° 块随转至 NW、矩锚转 10x30 南舌 0.5。
元素 type 有序/锚包围盒逐项断言，文件解析
零 unknown 十元素。

## 4. XR 交叉验证窄残留

三项全落地：总长改 UTF-16 码元计（Win32
MAX_PATH 按码元，星平面字符一字二码元；
259 码点/260 码元临界计一、258 码点/259 码
元合法 pin，段长 UTF-8 字节口径不变）；font
畸形计二分解 pin（size-only 缺 face 一+缺
thickness 一，justify 在场隔离；单缺各一、空
font 只计一不叠加三必备、font bogus 一+缺
size/face/thickness 三共四）；check3 gap 公
式/容差注释（见 §3）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 169→170 / check4 132 / kicad
189→191，总函数 822→825，coverage audit rc=0。
结案门：提交版树 `git archive 78a0a65` 解包 52 字
符等长路径复跑全套全 rc=0（77 字符不等长路径
report_html 确定性字节假 FAIL 已按等长口径复
验），验证树已清理。

## 6. XT 提案

KiCad footprint model 路径段尾随空格形态完整
性披露 + 板框标注 effects font
bold/italic/line_spacing/color 必备性披露 +
check3 anchor rect 与 gr_rect fill solid NE 偏
移舌形 gap，三面实质复核。
