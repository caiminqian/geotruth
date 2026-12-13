# 检查③ v2.1 报告：POUR 避让语义、HARD/WARN 分级与六层逐条复核

日期：2026-12-13

代码提交：`c51f1cadacbcb2ff69909503aac94f5f672f3322`（本次实现、测试与
`docs/metrics.md` 同步口径的一部分）。本报告随后随同一工作树单独提交；
未执行 `git push`。

## 1. 结论

- 六层 fixture `tests/fixtures/sixlayer/fixed-node-6l.epru` 的几何元素仍为
  **68 个**（`PAD` 64 + `POUR` 4）；检查发现数仍为 **64 条**，没有任何
  finding 被删除。
- 64 条全部保持原几何分类 `FOREIGN_NET_SHORT`（包络相交，`clearance` 为
  0 或负数，即净间距不超过零），但分级为 **WARN 64 / HARD 0 /
  SPACING_VIOLATION 0**。这不是靠抬高 `min_spacing` 或压缩几何得到的
  “零告警”：64 条发现本身仍然逐条输出。
- 判定的依据不是“POUR 外层矩形恰好包住 PAD”，也不是把任何交集都忽略，
  而是“POUR 只是铺铜意图，源记录没有最终 anti-pad/keepout 数据；对
  PAD/VIA 这类可完整挖除、且外包络到 POUR 边框仍留有足够余量的目标，
  WARN + `pour-clearance-assumed`”。几何边界真正切穿 PAD 的突变仍为
  HARD（见第 5 节）。
- 仍然是**同网完全豁免**；本次没有取消任何既有同网/异层跳过。

## 2. POUR 记录盘点：有没有避让字段？

六层文件的 4 条 `POUR` 均为 `pourType: SOLID`，分别是
`e33`（GND, L2）、`e34`（GND, L5）、`e35`（5V, L3）、`e36`（3V3, L3）。
逐条读取 body，可确认字段集合为：

```text
partitionId, groupId, netName, layerId, width, name, order, path,
pourType { pourType: SOLID, fineness: 8 },
keepIsland, locked, zIndex
```

没有 `clearance`、`antipad`、`anti_pad`、`spoke`、`thermal`、`keepout`、
`poured` 或等价结果层字段；`width: 0.2` 是多边形描边宽度，不是电镀开槽
宽度，代码也没有把它正向膨胀为铜。本 fixture 的 `path` 都是单条闭合外环，
没有内部孔洞/异网岛记录。

因此，文件本身没有给出“最终铜皮”或“真实 DRC 已清除了哪个 PAD”的证据。
把原始 POUR 多边形直接叫作最终铜皮会高估文件可表达的信息；反过来，因为
没有 `POURED`/keepout 记录，又不能断言源文件已经物理短路。此次改动保留
几何事实，只把由真实编辑器铺铜时的自动避让解释的确定性降为可复核的
WARN，并在 `detail` 里留下完整的已声明 keepout 参数；不把这视为已证明
无短路。

## 3. 实现口径

### 3.1 分级字段

`PourFinding` 在既有 `Finding` 基础上增加 `level`（默认 `"HARD"`）。普通
LINE/VIA/PAD/网络化 POLY 的原有 `FOREIGN_NET_SHORT` 与
`SPACING_VIOLATION` 仍默认 `HARD`；POUR 条件只改变重叠类 finding 的
分级，不改变其 `kind`。`detail` 同时写入 `level`，避免只靠中文消息猜分级；
`severity` 作为同义属性对兼容已有调用方。

### 3.2 何时从 HARD 降为 WARN

对一对 POUR 与异网 PAD/VIA，只有同时满足以下条件才标为
`WARN` + `tag="pour-clearance-assumed"`：

1. 两个元素已通过既有异网、互相可见的铜层判定；
2. 外来元素的**整个铜包络**都在 POUR 多边形内（圆焊盘用圆心到外框的最
短距离 ≥ 半径；矩形焊盘四个顶点均在多边形内）；
3. 该铜包络到 POUR 外边框的最短余量 ≥ 当前 `pour_clearance`（默认
   6.0 mil）。

第 3 条不是改变几何“接触”的判定：发现仍保留
`FOREIGN_NET_SHORT`、`clearance` 保持真实的负值/0 值，交集不被抹平；
`containment_margin` 记录实际余量。它的含义是：在假设 anti-pad 的口径下，
一个完整围住该 PAD 的 keepout 区可以放进声明的 POUR 区域，因此“可被
EDA 填充算法处理”的可能性没有被几何反例排除。若 PAD 已经 **探出 POUR
边界**、仅部分落入，或 PAD edge 到 POUR 边框的余量小于该 keepout 值，
就不能据此构造完整 keepout；此时继续保留 `HARD`。LINE / 网络化 POLY /
两个不同网络 POUR 直接相交也保持 `HARD`（这里没有“挖洞”的可逆几何
假设可套）。

`pour_clearance` 是 anti-pad keepout 的配置参数，默认 6 mil；当它调小时
WARN 范围扩大，调大时要求更多边缘余量，但它**不是** `min_spacing`，也
不是把 64 条 POUR 交叠降为零的阈值。当前六层 fixture 的最小余量为
11.417 mil（`e36`/3V3 与 `e1`/5V 的近边 PAD），大于默认 6 mil，所以
全部 64 条仍在 WARN 侧。

## 六层重跑结果

```text
元素数: 68
element_counts: {"PAD": 64, "POUR": 4}
FOREIGN_NET_SHORT: 64（全部 WARN）
HARD: 0
WARN: 64
SPACING_VIOLATION: 0
```

按 POUR 分布：

| POUR | 层 | net | finding 数 |
|---|---|---:|---:|
| `e33` | 15 / L2 内层地 | GND | 21 |
| `e34` | 18 / L5 | GND | 21 |
| `e35` | 16 / L3 | 5V | 15 |
| `e36` | 16 / L3 | 3V3 | 7 |

这是“按 POUR 面 × 异网 PAD 对”的计数；不同 POUR 上的同一个物理 PAD 会
分别出现（例如 `SPK_P` 同时在 GND L2、GND L5 与 5V L3 各一条）。这仍是
64 个可追溯的 pair 命中，不把同一对重复计数。

全部 64 条的几何包络交叠量均为 `0.000` 或负数（这些 finding 仍是完整的
`FOREIGN_NET_SHORT`），不是靠把几何结果改成小间距重新分类。`containment_margin`
的极值为 **11.417 / 865.749 mil**，其中最小值正是 3V3 平面紧邻
5V PAD 的那条；它仍然大于默认 keepout 6 mil。按 `containment_margin`
从大到小排序后没有任何一条低于 6；这也是 `HARD 0` 的逐条原因。

## 5. 真侵入仍 HARD：变异测试

### 5.1 切过 PAD 中心的 POUR

沿用真实 fixture，只修改 `e36`（3V3, L3）左边框。原左边框 x=2480.3163；
5V PAD `e1` 的中心 x=2527.1668、半宽约 35.433 mil。把 `POUR.path` 左边界
移到 x=2527.1668（PAD 中心），PAD 只有一半落在 3V3 多边形内。

结果：

- 发现总数仍为 64（这条 pair 没有被静默吞掉）；
- 其中 63 条仍为 `WARN`；
- 出现 **1 条 HARD**（同样是 `FOREIGN_NET_SHORT`），detail 为
  `containment_margin: null`、`tag` 不存在、`pour_clearance_assumed` 不存在；
- 该 HARD 是 3V3 POUR `e36` × 5V PAD `e1`。

这个变异正好把“POUR 把 PAD 盖住且留有完整边缘余量 → WARN”与“平面边界
切入 PAD 内部、无法表达完整 keepout → HARD”分开；若实现只是把所有
POUR-PAD 交集统一改名，本测试会失败。

### 5.2 额外边界回归（由仓库测试覆盖）

为了固定分类边界，现有测试还覆盖两个相邻情形：把 `e36` 左边界挪到
x=2500.0（PAD 左缘露出平面约 8.2664 mil）仍为 HARD；把边界挪到
x=2486.0（PAD 仍完整，但最近边距 5.734 mil < 6 mil）按
“keepout 余量不足”保持 HARD；把 `pour_clearance` 改为 12 mil 时，原先
margin 11.417 的同一条近边条目变为唯一 HARD、其余 63 条 WARN。这些用例
确认参数不是装饰，也不是靠盯阈值“凑零”。

## 6. 回归与黄金基线

本次改动没有增加/删除 Demo 板上的任何元素或 finding。`cli.check3` 在
`tests/fixtures/pcb_wired/PCB2.epcb2` 上仍为 `elements=12`、
`element_counts={"LINE": 7, "VIA": 1, "PAD": 4}`、默认 0 条；
`--min-spacing 10` 仍恰好 1 条 `SPACING_VIOLATION`，`9.569 mil`。
因此 `test_golden.py` 的四组固定计数全部不需放宽。

纯 Python runner 全量结果（本机没有 `pytest` 可执行文件；与仓库既有
报告一致，逐个 import `tests/test_*.py` 并调用 `test_*`）：

```text
test_check1       4 passed
test_check2       9 passed
test_check3       8 passed   # 原有 7 + 新增 CLI pour_clearance 测试
test_check4       5 passed
test_demo_fixture 2 passed
test_golden       4 passed
test_sixlayer_v2  8 passed   # 原有 4 + 四条 POUR 分级/保真度回归
TOTAL            40 passed, 0 failed
```

第 5.1 节的 mutation 测试位于 `test_sixlayer_v2.py`；它也证明报告中的
“POUR 真侵入焊盘中心仍 HARD”不是只在文本里写了，而是实际执行。

## 7. `docs/metrics.md` 的同步口径

在 HARD/WARN/INFO 表后新增子节“POUR 声明意图与 anti-pad 假设”，明确：

- POUR 源记录没有 `clearance/antipad/spoke/thermal`，不把原始填充包络
  视为最终铜皮；
- 完整包络 + 足够 keepout 余量的 POUR-PAD/VIA 重叠是 WARN +
  `pour-clearance-assumed`；
- 边界切割/部分包络/LINE 或 POLY 穿越等仍为 HARD；
- 这个 WARN 不参与 0/n 假阳性率，也不参与检出率，不能用它伪装成
  “零误报”；
- 提升 `pour_clearance` 只收紧 anti-pad 的成立条件，不会通过抬高普通
  `min_spacing` 来清零告警。

## 8. 仍不声称的事情

- 仍不是最终 DRC 结论：没有源内 anti-pad，也没有编辑器 DRC/铜皮回读；
  WARN 只是需要复核的线索，不是“已修复”标签。
- 没有把 4 条 POUR 的真实 `POURED` 结果或热放针连接当作已知；本批仍不
  区分 thermal spoke / island-cut。
- 真正的“PAD 被 POUR 边界切入”已由 5.1 mutation 固定为 HARD；但无法
  仅靠四点矩形/圆形的单次几何扫描判断 EDA 将来是否生成更复杂的 clearance
  形态。这里给的是可解释、可配置的保守口径，而不是对所有制造 DRC 的等价
  复刻。

## 六层逐条明细（64/64 WARN）

为满足“逐条归因”，下表保留 64 条 pair 的原始补充细节；`containment_margin`
是第 3 节定义的 PAD 外包络到 POUR 外框的最短余量。

| # | POUR (primitive, layer, net) | foreign PAD (id, net) | clearance | containment_margin | level |
|---:|---|---|---:|---:|---|
| 1 | `e33` (layer 15, GND) | `e1` (5V) | 0.000 | 265.748 | **WARN** |
| 2 | `e33` (layer 15, GND) | `e1` (3V3) | 0.000 | 744.489 | **WARN** |
| 3 | `e33` (layer 15, GND) | `e3` (SDA) | -35.433 | 544.489 | **WARN** |
| 4 | `e33` (layer 15, GND) | `e4` (SCL) | -35.433 | 444.488 | **WARN** |
| 5 | `e33` (layer 15, GND) | `e1` (5V) | 0.000 | 324.803 | **WARN** |
| 6 | `e33` (layer 15, GND) | `e2` (GPIO11) | -29.528 | 403.544 | **WARN** |
| 7 | `e33` (layer 15, GND) | `e3` (GPIO12) | -29.528 | 482.284 | **WARN** |
| 8 | `e33` (layer 15, GND) | `e1` (5V) | 0.000 | 555.118 | **WARN** |
| 9 | `e33` (layer 15, GND) | `e3` (GPIO16) | -35.433 | 555.118 | **WARN** |
| 10 | `e33` (layer 15, GND) | `e1` (5V) | 0.000 | 555.118 | **WARN** |
| 11 | `e33` (layer 15, GND) | `e3` (GPIO2) | -35.433 | 555.118 | **WARN** |
| 12 | `e33` (layer 15, GND) | `e4` (GPIO17) | -35.433 | 555.118 | **WARN** |
| 13 | `e33` (layer 15, GND) | `e1` (GPIO6) | 0.000 | 165.748 | **WARN** |
| 14 | `e33` (layer 15, GND) | `e2` (GPIO14) | -35.433 | 265.748 | **WARN** |
| 15 | `e33` (layer 15, GND) | `e3` (GPIO13) | -35.433 | 365.748 | **WARN** |
| 16 | `e33` (layer 15, GND) | `e4` (GPIO21) | -35.433 | 465.748 | **WARN** |
| 17 | `e33` (layer 15, GND) | `e5` (GPIO15) | -35.433 | 565.748 | **WARN** |
| 18 | `e33` (layer 15, GND) | `e6` (GPIO18) | -35.433 | 665.748 | **WARN** |
| 19 | `e33` (layer 15, GND) | `e8` (5V) | -35.433 | 865.749 | **WARN** |
| 20 | `e33` (layer 15, GND) | `e1` (SPK_P) | 0.000 | 240.158 | **WARN** |
| 21 | `e33` (layer 15, GND) | `e2` (SPK_N) | -35.433 | 240.158 | **WARN** |
| 22 | `e34` (layer 18, GND) | `e1` (5V) | 0.000 | 265.748 | **WARN** |
| 23 | `e34` (layer 18, GND) | `e1` (3V3) | 0.000 | 744.489 | **WARN** |
| 24 | `e34` (layer 18, GND) | `e3` (SDA) | -35.433 | 544.489 | **WARN** |
| 25 | `e34` (layer 18, GND) | `e4` (SCL) | -35.433 | 444.488 | **WARN** |
| 26 | `e34` (layer 18, GND) | `e1` (5V) | 0.000 | 324.803 | **WARN** |
| 27 | `e34` (layer 18, GND) | `e2` (GPIO11) | -29.528 | 403.544 | **WARN** |
| 28 | `e34` (layer 18, GND) | `e3` (GPIO12) | -29.528 | 482.284 | **WARN** |
| 29 | `e34` (layer 18, GND) | `e1` (5V) | 0.000 | 555.118 | **WARN** |
| 30 | `e34` (layer 18, GND) | `e3` (GPIO16) | -35.433 | 555.118 | **WARN** |
| 31 | `e34` (layer 18, GND) | `e1` (5V) | 0.000 | 555.118 | **WARN** |
| 32 | `e34` (layer 18, GND) | `e3` (GPIO2) | -35.433 | 555.118 | **WARN** |
| 33 | `e34` (layer 18, GND) | `e4` (GPIO17) | -35.433 | 555.118 | **WARN** |
| 34 | `e34` (layer 18, GND) | `e1` (GPIO6) | 0.000 | 165.748 | **WARN** |
| 35 | `e34` (layer 18, GND) | `e2` (GPIO14) | -35.433 | 265.748 | **WARN** |
| 36 | `e34` (layer 18, GND) | `e3` (GPIO13) | -35.433 | 365.748 | **WARN** |
| 37 | `e34` (layer 18, GND) | `e4` (GPIO21) | -35.433 | 465.748 | **WARN** |
| 38 | `e34` (layer 18, GND) | `e5` (GPIO15) | -35.433 | 565.748 | **WARN** |
| 39 | `e34` (layer 18, GND) | `e6` (GPIO18) | -35.433 | 665.748 | **WARN** |
| 40 | `e34` (layer 18, GND) | `e8` (5V) | -35.433 | 865.749 | **WARN** |
| 41 | `e34` (layer 18, GND) | `e1` (SPK_P) | 0.000 | 240.158 | **WARN** |
| 42 | `e34` (layer 18, GND) | `e2` (SPK_N) | -35.433 | 240.158 | **WARN** |
| 43 | `e35` (layer 16, 5V) | `e2` (GND) | -49.213 | 265.748 | **WARN** |
| 44 | `e35` (layer 16, 5V) | `e2` (GPIO11) | -29.528 | 403.544 | **WARN** |
| 45 | `e35` (layer 16, 5V) | `e3` (GPIO12) | -29.528 | 482.284 | **WARN** |
| 46 | `e35` (layer 16, 5V) | `e4` (GND) | -29.528 | 561.024 | **WARN** |
| 47 | `e35` (layer 16, 5V) | `e2` (GND) | -35.433 | 555.118 | **WARN** |
| 48 | `e35` (layer 16, 5V) | `e3` (GPIO16) | -35.433 | 555.118 | **WARN** |
| 49 | `e35` (layer 16, 5V) | `e1` (GPIO6) | 0.000 | 165.748 | **WARN** |
| 50 | `e35` (layer 16, 5V) | `e2` (GPIO14) | -35.433 | 265.748 | **WARN** |
| 51 | `e35` (layer 16, 5V) | `e3` (GPIO13) | -35.433 | 365.748 | **WARN** |
| 52 | `e35` (layer 16, 5V) | `e4` (GPIO21) | -35.433 | 465.748 | **WARN** |
| 53 | `e35` (layer 16, 5V) | `e5` (GPIO15) | -35.433 | 565.748 | **WARN** |
| 54 | `e35` (layer 16, 5V) | `e6` (GPIO18) | -35.433 | 665.748 | **WARN** |
| 55 | `e35` (layer 16, 5V) | `e7` (GND) | -35.433 | 765.748 | **WARN** |
| 56 | `e35` (layer 16, 5V) | `e1` (SPK_P) | 0.000 | 240.158 | **WARN** |
| 57 | `e35` (layer 16, 5V) | `e2` (SPK_N) | -35.433 | 240.158 | **WARN** |
| 58 | `e36` (layer 16, 3V3) | `e2` (GND) | -35.433 | 308.268 | **WARN** |
| 59 | `e36` (layer 16, 3V3) | `e3` (SDA) | -35.433 | 408.268 | **WARN** |
| 60 | `e36` (layer 16, 3V3) | `e4` (SCL) | -35.433 | 444.488 | **WARN** |
| 61 | `e36` (layer 16, 3V3) | `e1` (5V) | 0.000 | 11.417 | **WARN** |
| 62 | `e36` (layer 16, 3V3) | `e2` (GND) | -35.433 | 111.417 | **WARN** |
| 63 | `e36` (layer 16, 3V3) | `e3` (GPIO2) | -35.433 | 211.417 | **WARN** |
| 64 | `e36` (layer 16, 3V3) | `e4` (GPIO17) | -35.433 | 311.418 | **WARN** |

## 9. 文件与提交

实现/测试/口径文件：

- `src/geotruth/check3.py`：POUR/WARN 判定、`PourFinding.level`、说明与
  `pour-clearance` 参数；
- `src/geotruth/cli.py`：`check3` JSON 增加 `pour_clearance`，新增
  `--pour-clearance`；
- `tests/test_sixlayer_v2.py`：64 条 WARN 基线与边界/mutation 测试；
- `tests/test_check3.py`：CLI 参数与非法负值测试；
- `docs/metrics.md`：POUR anti-pad 分级子节。

实现位于 `c51f1ca`（上述代码、测试与 metrics 口径）。本报告由后续本地提交收录，
不执行 `git push`。
