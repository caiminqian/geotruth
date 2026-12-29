# Round TP 报告（step 139，实质面）

基线 `aff53c4`，代码+测试提交 `e7fc4fb`。

## 1. 层次页间网络传播面

合成证明（改前）：

1. check1 无文档作用域：两页同名 GND 分落异页几何分量误报
   `SAME_NET_DISCONNECTED_ISLANDS`；第一页标号无导线、第二页
   导线同坐标穿过假绿零 finding；异页 VCC/GND 同坐标误报
   `DIFFERENT_NETS_SAME_ISLAND`。
2. check2 只认标号直接落上的线段：链式导线（标号在第一段、
   引脚在相连第二段）、偏移端口（导线穿引脚模板点不穿原点）、
   GND/gnd 大小写变体同段三形态 pin.net 全静默为 None，
   下游 `PIN_PAD_NET_MISMATCH` 随之漏检。

修复：

1. check1 按 DOCHEAD 文档作用域隔离 ATTR/实例/导线几何；
   全局网跨页按名连接（异页分量不报同名异岛），同页同名
   异岛口径不变；PIN 模板仍按 partId 全局查（符号文档与
   原理图页本就不同文档）。
2. check2 网络沿导线连通分量（同文档线段接触并查集）传播；
   纯标号实例连接点取引脚模板点（与 check1 Round TN 同
   口径），无模板/带位号回退原点；分量内具名网 casefold
   归一唯一才赋网，异名冲突不猜，`$` 自动网名不参与冲突、
   具名优先。同位号跨图仍走既有 `DUPLICATE_DESIGNATOR`。

## 2. Gerber O/P 与宏图元 5/6/7

合成证明（改前）：`%ADD10O,2X1*%`、`%ADD11P,2X6*%` 与宏
图元 5/6/7 一律 `unknown_aperture_shape` 降级，obround/
正多边形/莫尔/热焊盘尺寸错配不可检。

修复：

1. 标准光圈 O 取宽 X 高、P 取外接圆直径 X 顶点数
   [X 旋转 [X 孔径]] 顶点包围盒精确计算（顶点数只认
   3–12 整数）；O/P flash 展开 bounds 进 bbox 与
   `expanded_aperture_geometry_flashes` 计数，多余参数
   计 `extra_aperture_parameters`。
2. 宏图元 5 正多边形（首顶点在 rotation 方向）、6 莫尔
   （外径圆与十字线包围盒并集；无曝光字段）、7 热焊盘
   （外径包围盒，内径不小于外径降级）展开；曝光关闭、
   参数畸形仍降级。旧 pin 期望两处同步更新并注释
   （SA 的 O/P 降级、TN 的图元 5 降级）。

## 3. KiCad zone 填充与 keepout

合成证明（改前）：zone 整段跳过，GND `filled_polygon`
填充区内落 VCC 焊盘零 finding，keepout 区限制同样不可见。

修复：

1. `filled_polygon` 是编辑器已填充实际铜皮，按 kind
   `FILL` 进异网判定（重叠 HARD，不走 POUR 意图降级）；
   无填充结果时 `polygon` 外框按 kind `POUR` 意图口径
   （完整包络 + keepout 余量降 WARN）；`(fill no)` 不产铜。
2. keepout 区按限制项判 `KEEPOUT_VIOLATION`（HARD）：
   tracks→LINE、vias→VIA、pads/footprints→PAD（封装本体
   几何不在本模块，焊盘铜皮为代理）、copperpour→POUR/FILL，
   同层接触/重叠即报；只禁 tracks 时焊盘不报。

## 4. 测试与零案例对账

1. 全套 20 脚本 plain runner（`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`，先 `rm -rf /tmp/gtverify`）全部 rc=0，含 coverage audit。
2. 测试数：check1 35（+1）、check2 58（+1）、check3 64、
   check4 100（+1）、kicad 18（+1）；其余不变。
3. 零案例改前基线与改后同法序列化（sort_keys、剥 fixture
   路径）`cmp` 四文件逐字一致：check1 63B `f1526b192434`、
   check2 1204B `142f32167c9c`、check3 341B `f33d84e708a1`、
   check4 6605B `c008740369df`；均无
   `malformed`/`unclosed`/`discarded` 键。

## 5. TQ 提案（实质面）

TQ 做 check3 弧线/椭圆铜皮面横扫（ARC 采样精度与椭圆
PAD 包络）+ check4 钻孔槽/铣槽面横扫（G85 槽形与
route 段几何进对账）+ KiCad arc/track 圆弧走线与
dimension/keepout 多边形自交面，合成证明先行、真洞修+pin。
