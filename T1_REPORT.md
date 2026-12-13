# T1 报告：SHT40 FPC 的 KiCad 源文件几何判定

> 日期：2026-12-13（UTC）  
> 范围：把 KiCad 7 ``.kicad_pcb`` 纳入已有的检查③（异网几何/短路扫描），
> 对“裸芯片版事故板”与“模块版修复板”各跑一遍。发板生产包
> `gerber-sht40-mod.zip` 只作来源旁证，不作为本轮几何判定基准。

## 1. 结论

- 事故版 `fpc-sht40/sht40-fpc.kicad_pcb`：在 check3 默认
  `min_spacing=6.0 mil`、中心线口径下产生 **2 条 HARD**：
  1 条 `FOREIGN_NET_SHORT`（GND 走线直接穿过 J1 3V3 焊盘），
  1 条 `SPACING_VIOLATION`（C1 3V3 焊盘边缘到 GND 走线中心线
  3.937 mil，低于默认 6 mil）。
- 修复版 `fpc-sht40-mod/sht40-mod-fpc.kicad_pcb`：**0 finding**，
  HARD = 0；同一套阈值、同一套判定函数，没有为修复版单独开豁免。
- 把走线宽度展开成铜包络（`track_width="copper"`）后，事故版仍为
  **2 条 HARD**（两条都变成实际铜包络重叠 `FOREIGN_NET_SHORT`），
  修复版仍为 **0 条**。两个口径的结论方向一致。
- 事故版名义上是“几何短路 + 引脚对调”的历史版本；本轮针对于几何坐标
  事实能够给出明确短路，但**不能也不应把“引脚对调”当成几何结论来宣称
  检出**。原因与材料边界见 §5。

## 2. 输入、指纹与副本

| 文件 | 大小 | SHA-256 |
|---|---:|---|
| `fpc-sht40/sht40-fpc.kicad_pcb`（事故版，裸芯片） | 7,111 B | `126f2e132f93de01a36e355a7379ed02630b96d18543e69b3560aa2d301ddb07` |
| `fpc-sht40-mod/sht40-mod-fpc.kicad_pcb`（修复版，模块） | 4,834 B | `8f2cf373ca4e8e55c74445adff836885a5b393b6056f7b2ee1512d422b32146b` |
| `gerber-sht40-mod.zip`（修复版 Gerber 生产包） | 12,028 B | `8b4bfa6b076dfd80f1196a301d359a4d2abd2fb5d929ac2aa614bd1a4d94a674` |

两个 KiCad 文件同时以逐字节副本放在
`tests/fixtures/kicad/`（`sht40-bare-accident.kicad_pcb`、
`sht40-mod-fixed.kicad_pcb`），本轮测试使用仓库内副本，避免测试依赖用户
目录的一时路径；副本 sha 与上表一致。`fpc-review-status.md` 已在开工前
精读；其中的 SHT40 模块版重审结论（修复后 PASS）只作为历史记录，没有
被本轮判定覆盖或改写。

## 3. KiCad 文件格式盘点

两份文件均为 KiCad 7 的 `(kicad_pcb ...)` S-表达式、格式版本
`20211014`，顶层结构为：版本/生成器、`general`、纸张尺寸、`layers`、
`setup`、`net` 表、`gr_rect`/`gr_text` 板框与工艺说明、`footprint`
（焊盘、丝印与位号）和顶层 `segment`。按实测：

- `layers` 表定义 0=`F.Cu`（signal）、31=`B.Cu`（signal）；其余为
  `36/37` 丝印、`38/39` 阻焊、`40/41` 用户注释、`42/43` ECO、
  `44` `Edge.Cuts`。两块板都只有 F.Cu/B.Cu 两个铜层。
- `net` 表含 5 条：编号 0 空名，1 `GND`、2 `3V3`、3 `SDA`、4 `SCL`；
  走线的 `(net id)` 通过该表还原名称。
- 事故版有 3 个 `footprint`：`SHT40-DFN-4`（4 pad）、`C-0603`
  （2 pad）、`J1-4P-TH-2.54`（4 thru-hole pad），共 10 pad；
  13 条 `segment`。
- 修复版有 2 个 `footprint`：`SHT40-MOD-4P-2.54`（4 TH pad）和
  同一个 `J1-4P-TH-2.54`（4 TH pad），共 8 pad；8 条 segment。
- 事故版 pad 形状：6 个 `smd rect`、4 个 `thru_hole circle`
  （J1）；修复版全部 8 个 `thru_hole circle`。两块板均无实测
  `via`、`zone`、`arc`/圆弧走线或网络化 `POLY`。
- `footprint` 内还含 `fp_line`（丝印）、`fp_circle`（Pin-1 标记）、
  `fp_text`（位号/值）；顶层另有 `gr_rect`（板框/PI 区）和
  `gr_text`。这些不属于铜网络；本模块不把它们纳入异网短路判定。

### 3.1 坐标：焊盘 `at` 是板面绝对坐标，不能再加一次 footprint 原点

这批生成文件有一个必须写清楚的数据约定：pad 的 `(at x y)` 直接写的是
板面绝对位置，而 `footprint` 级 `(at x y)` 只是参考原点。事故版 J1 的
足迹为 `(at 33.81 6.0)`，pad 1 为 `(at 30.000 6.000)`；KiCad 原生渲染
语义若把两者相加，焊盘会落到 63.81 mm，远在 40 mm 棋盘外。实现没有悄悄
“修正”：`Pad.footprint_at` 仍记录足迹原点，几何则使用 pad 自身写出的
`at` 值。这与 `fpc-review-status.md` 中“评审按文件所写坐标核对”的口径
一致；后者也明确警告过旧稿的 footprint 原点双重偏移问题。修复版的两个
footprint 原点均为 `(0,0)`，因此两种口径在修复版上没有差异。

这属于文件本身的额外数据质量问题（若直接按 KiCad 原生语义打开旧文件，
J1 会移出板外），与本轮“同一坐标系下的短路”判定分开记录；不把它伪装成
几何短路，也不因此修改判定。

### 3.2 单位与层映射

KiCad 坐标/线宽单位为 mm；check3 的 `Segment`/`Circle`/`Polygon` 坐标
单位为 mil。模块在进入 check3 前统一乘 `39.37007874015748 mil/mm`。物理
铜层仍用 layer 表里的 KiCad layer id（0、31）传入 `layers`，check3 只
判断铜层集合是否相交；因此 F.Cu/B.Cu 不会被误比，也不会因“漏写层”
被默认成同层而凑出假短路。

## 4. 实现

`src/geotruth/kicad.py` 是纯 Python、无第三方依赖的 S-表达式直解器：

- 词法/语法层按括号与字符串解析，不靠逐行正则；字符串内的空格、负号
  小数坐标、跨行字段都能正常读取。未知记录（zone、丝印等）原样跳过，
  不会把“没解析到”伪装成“干净”。
- `Footprint` 内 pad 解析出位置、`size`、`drill`、网络、层；`rect`
  转成 `Polygon`，正圆 `circle`/`oval`（宽高在 1e-9 mm 内）转成
  `Circle`。`drill` 只记录，沿用 check3 的保守口径：不从焊盘外轮廓
  挖洞，因此孔附近的距离偏保守，不会因为“看不见孔”而少报。
- `segment` 转成 `Segment`（线中心线）；`via` 会解析成圆形铜柱，虽然
  这两份语料没有。`*.Cu`、`F.Cu`、`B.Cu` 都按对应物理铜层展开；
  mask/paste/silk 文件类型不会进入铜层集合。
- `KicadBoard.to_check3_elements(track_width="centerline")` 默认保持
  check3 对 `.epcb2` 的既有口径：走线用 `Segment`，判定的是中心线间距。
  `track_width="copper"`（别名 `"envelope"`）把每条走线展开为包含半宽
  的 `Polygon`，用同一套 `scan_elements` 计算的是铜包络是否重叠；这不是
  阈值调优，而是把 KiCad 文件里已有的 `width` 纳入几何。两个开关都不
  改变 `min_spacing` 或 `pour_clearance`。
- `check_kicad_pcb()` / `check_board()` 直接调用 `check3.scan_elements`；
  没有在 `kicad.py` 里复制一套“短路/间距”判定规则。
- 为复用 `scan_elements`，`check3.py` 只抽出原有判定循环为
  `scan_elements(elements, ...)`，`check_spacing()` 的行为和旧测试逐字
  节不变；没有调整阈值或 POUR 语义。

## 5. 实测结果

### 5.1 事故版：10 pad / 13 segment

默认（中心线）口径：

| finding | level | 网络 | 几何 |
|---|---|---|---|
| `FOREIGN_NET_SHORT` | HARD | `3V3`（J1 pad 1）vs `GND`（走线 4） | GND 走线 `(6.5, 5.5) -> (32.54, 5.5)`，宽 0.30 mm；J1 pad 1 为 3V3，圆半径 0.9 mm，中心 (30, 6)，钻径 1.0 mm。走线中心线只距焊盘中心 0.5 mm，小于 0.9 mm，直接穿过焊盘铜环；这不是阈值比较，中心线已进入圆。 |
| `SPACING_VIOLATION` | HARD | `3V3`（C1 pad 1）vs `GND`（走线 4） | C1 pad 1 为 3V3，矩形 0.9 x 0.8 mm，中心 (9.2, 6.0)，下边缘 y=5.6；GND 走线中心线 y=5.50，边缘到 pad 边缘 0.1 mm = **3.937 mil**，低于默认 6 mil。 |

第二条是同一批几何里的另一处 pad 边缘关系，不是把第一条重复计数。若按铜包络（半宽 0.15 mm）重新测，C1 pad 的下边缘 5.6 已被
走线铜皮（5.35–5.65）盖住 0.05 mm；这时它同样是
`FOREIGN_NET_SHORT`（0 mil），事故版因此在两个口径下都是 2 条 HARD，
只是 kind 的分组不同。

惜的是这次最强的短路并非历史修复记录里提到的
`(10.80, 7.20)` C1 GND 短线下穿 3V3 横线；该旧接点在当前归档文件中
已经不在（当前 C1 GND stub 从 `(10.80, 6.00)` 到 `(10.80, 5.60)`，
GND 横线在 y=5.50，没有 y=7.20 的交点）。当前存档文件仍留下的是上表
的 J1 焊盘交叠，以及 C1 pad 边缘的 3.937 mil。这不是把历史文本硬套到
当前文件：矩形/圆的实际坐标、网络号都来自本次解析。

### 5.2 修复版：8 pad / 8 segment

修复版在中心线和铜包络两个口径下均为 **0**，没有任何
`FOREIGN_NET_SHORT`，也没有 `SPACING_VIOLATION`。几何上模块端四个
TH pad 在 x=29、y=4.19/6.73/9.27/11.81；线尾 J1 四个 pad 在
y=8、x=44.00/46.54/49.08/51.62；四条水平走线 y=4.19/6.73/9.27/11.81
只在本体端板的同编网 pad 处终止，线尾端再用四段短竖线到 J1 pad。
相邻铜的最小几何分离远大于默认阈值，因此不是“刚好卡在阈值上”的
偶然零结果。

## 6. “HARD”与判定纪律

- 判定入口始终是 `check3.scan_elements(elements, 6.0, 6.0)`；本轮没有
  调整 `DEFAULT_MIN_SPACING`，也没有把异常走线拉开、把修复版 pad 拉开或
  忽略短路项。事故版的 `FOREIGN_NET_SHORT` 在任何正的
  `min_spacing` 下都存在（0 距离）；第二条 near-pad 是 3.937 mil，
  在默认 6 mil 下被如实记录为 `SPACING_VIOLATION`，不是被硬标成短路。
- 报告中的“HARD”指 check3 `PourFinding.level` 字段；本轮所有 finding
  都是 HARD（POUR anti-pad 降级为 WARN 的路径在这两份语料上没有出现），
  不是在报告外替 finding 贴标签。
- 两种走线宽度模型各给一组数字；没有为了让修复版归零而挑选阈值或换算
  方式，两个模型对事故版都拒绝、对修复版都零。

## 7. “引脚对调”的边界

几何判定只看网络与铜包络，不看引脚在数据手册里叫什么：两个等形状、
等大小、不同网络的焊盘即使功能完全对调，只要各自的走线都不越界，
短路/间距计算不会有变化。本轮因此：

- 不把 J1 的网络顺序、U1 的 pad 编号当作“引脚对调”判据；
- 不声称发现或排除了引脚对调。当前归档文件的 pad 位置与 README 记录的
  2026-10-24 修复后番号（Pin1 左上、Pin2 左下、Pin3 右下、Pin4 右上）
  一致；那份“顺时针摆放”的旧版并不在本次比较的两个文件中。真正的
  引脚对调核验属于检查②的“符号/封装/数据手册三方比对”范围，不是
  本轮的二维几何任务。

如果后续要把“引脚对调”纳入 T1 的自动判定，需要额外的外部钉脚表或
另一份可信的修复前版本，不能从本两个文件的几何差异中推断功能定义。

## 8. 覆盖与局限

- 两份语料没有 zone、arc、via/盲埋孔，因而本轮也没有可测的 POUR anti-pad
  降级案例；`pour_clearance` 仍沿用 check3 默认，测试没有改动。
- pad 打孔不从外轮廓扣除（与 check3 对 .epcb2 的既有保守口径一致）；
  此处全部 TH pad 为圆孔，若孔洞正好压住对面走线，结果可能偏保守。
- `roundrect`、异形 `custom` pad 不猜外形，跳过；两份语料没有这类 pad。
  `oval` 非正圆不在本实现中做椭圆外接/内切近似，也不会为了凑数量随便
  使用；语料只用正圆。
- 中心线口径不含走线宽度；铜包络口径含宽度但不做马克笔/线帽端点形状
  或拾荒几何，只做矩形扫掠。因此两条结果数字不同是模型差异，不是
  “一条真、一条假”。
- footprint 原点的双重偏移问题见 §3.1；本轮为了与历史评审的坐标口径
  一致使用文件所写 pad 坐标，另行保留原点信息。若改用 KiCad 原生叠加
  语义，事故版 J1 焊盘会整体平移出板外，本表的短路结果不再成立；
  这个坐边界必须和几何结论一起保留，不能只报“有短路”。

## 9. 测试

新增 `tests/test_kicad.py`（纯 Python，无 pytest 依赖，可直接
`python3 tests/test_kicad.py`）：11 个测试用例，覆盖

- 两份语料的盘点计数（10/13 与 8/8，网络数、铜层数）；
- 焊盘坐标、网络编号、层集合、钻孔，含 TH pad 的全铜层；
- 走线端点、宽度、网络与层；
- check3 图元换算后的 `LINE`/`PAD` 计数（中心线模式）；
- 事故版 `FOREIGN_NET_SHORT`（J1 3V3 pad 与 GND 线的真实相交）与
  3.937 mil `SPACING_VIOLATION`；
- 修复版在默认阈值和铜包络两种模式下均为 0；
- 铜包络下 pad/走线 0.05 mm 实重叠为 0 mil `FOREIGN_NET_SHORT`；
- 默认阈值没有被调低（同一份代码、同一 `6.0 mil`，事故版仍拒绝）；
- 泛化到负数坐标与未连接 net 的空段：焊盘仍照常解析，net 0 走线不进入
  判定；
- footprint 原点字段被如实保留，不被静默加进 pad 坐标。

本机未安装 pytest；按仓库测试文件注释的“无 pytest runner”方式逐文件
加载并调用全部 `test_*`，结果为 **80 passed / 0 failed**（既有 69 +
新增 11）。`tests/test_golden.py` 的现有基线数字（检查③ 12 元素、
LINE 7 + VIA 1 + PAD 4；抬高阈值 10 mil 时唯一 9.569 mil
`SPACING_VIOLATION`）完全未改，golden 没有被放宽或重写；上述新增测试
只在独立语料上断言，不接入 golden。

## 10. 本地提交

按用户指定的本地身份提交（`caiminqian` /
`caiminqian@gmail.com`）；未对任何 remote 执行 `git push`。本次提交包含
`src/geotruth/kicad.py`、`tests/test_kicad.py`、KiCad 语料副本及
说明、`T1_REPORT.md`，以及为复用 `scan_elements` 而做的 `check3.py`
纯重构；不包含本轮临时日志文件，也不修改 golden 数字。
