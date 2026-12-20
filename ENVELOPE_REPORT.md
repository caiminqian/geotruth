# check③ LINE 铜包络距离（2026-12-20）

## 状态

已完成。check3 的 `Segment`（LINE 走线）不再用纯中心线两点距离判断接触：
凡异网配对中有一方是 LINE，几何距离在中心线/图元边界距离上扣该 LINE 的半宽。
阈值、POUR anti-pad 的「完整包络 + 纯净余量」规则以及 finding 的既有 disposition 均未改。
本次改动没有为了追数字调 `min_spacing` 或 `pour_clearance`。

基线（上一轮，中心线口径）为 `reports/corpus15-20261219.json`：
15 块真实 `.epru`、51,776 个几何元素、28,003 条 finding，
`raw HARD = dispositioned HARD = 10,811`；`foreign_net_hard = 501`；
外部分析 `REPORT.md` 中 501 条 LINE 候选全部为 `SPACING_VIOLATION`，SHORT 为 0。
本次重跑把同一份语料收敛为铜包络口径，旧文件原样保留作基线。

## 1. 距离模型

在 `src/geotruth/check3.py` 中新增 `_line_half_width()`：

```text
LINE 半宽 = max(0.0, LINE.width) / 2
```

`width=0` 或字段缺失仍表示「只有中心线、没有给出宽度」，按零宽度处理，
不会擅自放大铜皮。

`_distance()` 的配对规则如下：

| 配对 | 新距离 |
|---|---|
| Segment–Segment | 线段中心线距离 − `width_a/2` − `width_b/2` |
| Segment–Circle | 圆/铜环到线段中心线的现有距离 − `width/2`；有钻孔的圆环沿用 `_segment_circle_annulus_gap()` 的孔洞逻辑 |
| Segment–Polygon | 线段到圆角/矩形焊盘边界的距离 − `width/2` |
| Circle–Circle、Polygon–Circle、Polygon–Polygon | 保持原实现不变（没有 LINE 半宽可扣） |

端点用平方端帽近似，仍由原来的线段到点距离决定；本次只处理线宽这一维，没有改
成完整的 Minkowski 矩形，也就没有引入另一套几何模型。

为不漏掉「中心线距离超过阈值、但宽线铜皮已经接触」的配对，`_element_bbox()`
对 `Segment` 的包围盒同时外扩半宽。粗筛只用包围盒，最终仍走 `_distance()` 的精确
距离，因此扩大粗筛不会新增超出几何判定的 finding，只会避免漏掉候选。

## 2. POUR 的宽度只出现一次

LINE 与 POUR 的计算分两条相互独立的路径，不能把两个数字相加后再判一次：

1. **接触/间距判定**：`_distance()` 对 Segment–Polygon 扣 `LINE.width/2`，
   判断线铜皮是否已经碰到 POUR 多边形边界（或对方焊盘边界）。
2. **anti-pad 余量**：`_pour_containment_margin()` 已有的 LINE 分支使用
   `POUR 边界到线段的距离 − LINE.width/2`，判断把假定的 keepout 完整挖在
   POUR 外包络内是否还有足够空间。这里扣的是同一个几何量，但服务于另一个
   与 `min_spacing` 无关的 WARN/HARD 判定。

两处不会在同一个 `clearance` 值上连续扣两次。完全落在 POUR 多边形内的 LINE
本身 `_segment_polygon_distance()` 已返回 0，`_distance()` 只是再减一个半宽得到
负值；该负值不改变 `d <= _TOUCH_EPS` 的接触事实，也不会再次进入
`containment_margin()`。`test_pour_semantics.py` 的「完整包络 + keepout 余量」
用例仍断言 WARN 与 `containment_margin == 8`；`test_disposition.py` 的边界用例也
保持同一结果。换言之，宽度用于几何相交和 anti-pad 余量两件事，但没有被重复扣进
同一个阈值比较。

## 3. 新增、修正的测试

这次改动在 `tests/test_check3.py` 与 `tests/test_pad_hole_geometry.py` 中补了可重复的
回归：

- 两条 4 mil 宽异网线、中心线距 3 mil：旧口径是 3 mil SPACING，铜包络重叠后
  必须成为 `FOREIGN_NET_SHORT`（HARD，`clearance=-1`）。
- 两条 2 mil 宽异网线、中心线距 7 mil：铜包络净距 `7-1-1=5` mil，仍低于
  6 mil，必须成为 `SPACING_VIOLATION`；旧口径 7 mil 会漏掉。
- 4 mil 宽 LINE 到矩形 PAD 边缘中心线距 5 mil：净距应为 3 mil，因此仍是
  `SPACING_VIOLATION`；9 mil 时净距 7 mil，不产生 finding。PAD 多边形已经
  表示焊盘外形，所以这里只扣 LINE 一侧。
- 原 fixture 的 10 mil 线在 `y=-188` 与 `y=-198` 两档分别验证「铜皮重叠 →
  SHORT」和「铜包络净距 3 mil → SPACING」；`bbox` 扩展用例验证两条 30 mil
  宽线在中心线包围盒看似相距 30 mil 时仍会被候选筛到并判为接触。
- `tests/test_pad_hole_geometry.py` 新增 4 mil 线穿过 20 mil 外径 / 10 mil
  孔径电镀 PAD 的环铜内边时，从“0.087 mil 间隙”改为铜皮重叠的 HARD SHORT；
  整条线包络仍落在孔内的用例继续判为带正间隙的 spacing，不误报短路。

当前整套测试共 **17 个测试脚本、144 个测试函数**。逐脚本纯 Python runner 全部退出码 0，
无失败；不使用 pytest（本机未安装）。

## 4. 十五板重跑结果

数据目录：`/home/hatch/workspace/jlceda-ai-competition/corpus-files/*.epru`，
`min_spacing=6.0 mil`、`pour_clearance=6.0 mil`，先跑 `scan_elements(...,
attach_dispositions=False)` 得到 raw geometry，再用 `CopperIslandIndex` +
`annotate_dispositions()` 标注。两次 HARD 计数完全一致，没有新增的自动降级。

| 指标 | 上一轮（中心线） | 本轮（铜包络） | 变化 |
|---|---:|---:|---:|
| 板数 | 15 | 15 | 0 |
| 几何元素数 | 51,776 | 51,776 | 0 |
| finding 总数 | 28,003 | 41,292 | +13,289 |
| raw HARD | 10,811 | 24,100 | +13,289 |
| dispositioned HARD | 10,811 | 24,100 | +13,289 |
| `foreign_net_hard` | 501 | 2,377 | +1,876 |
| `multi_label_island_review` | 8,606 | 19,798 | +11,192 |
| `multi_label_island__pour_outline_review` | 1,704 | 1,925 | +221 |
| WARN | 17,192 | 17,192 | 0 |
| `FOREIGN_NET_SHORT`（全部分级） | 旧重点子集为 0 | 25,911 | 见下 |

新增 finding 的 HARD 增量恰好等于 `disposition` 三类账的增量之和；同一 finding 集合
重标后没有 HARD→WARN 或 HARD→其它降级。

需要把几种容易混用的数字分开：

- **raw HARD / foreign_net_hard**：后者是 `disposition == foreign_net_hard` 的数量，
  与 `FOREIGN_NET_SHORT` 的 finding kind 不是一回事。当前 501 类中相当一部分短路
  候选被 `multi_label_island` 证据吸收，因此 `foreign_net_hard` 只有 2,377，
  而短路 kind 总数是 25,911。
- **`FOREIGN_NET_SHORT=25,911`**：这是全部 finding level 上的 kind 计数；其中
  **8,719 条 level=HARD、17,192 条 level=WARN**。17,192 WARN 与上一轮总数相同，
  仍全部是 `pour-clearance-assumed` 且位于同一份 POUR keepout 口径；把它们算入
  「短路 kind」并不等于把它们判成已确认短路。这也是 `SHORT` 总数可以大于 `HARD`
  总数的原因。
- 旧的「SHORT=0」来自对 501 条 `foreign_net_hard` 候选的子集复跑（其中一条短路都
  没有），不是上一轮全体 finding 的 kind 分布；跨两个口径直接相减并不构成缺陷率
  增减。本报告的新数字是当前口径的绝对计数。

参与 LINE 的 finding 明显增加：`line_hard=20,023`（全 HARD 中），
`line_short=15,412`（短路 kind 中）。这与增加的 13,289 finding 不构成简单相等关系，
因为一些原先 SPACING 的 LINE 配对只改变 kind，不改变 finding 总数或 HARD 数；
另一些 finding 在 `disposition` 中从 `foreign_net_hard` 移到多标签岛类别。

逐板结果（finding / raw HARD / `FOREIGN_NET_SHORT`）：

| 板 | 上一轮 HARD | 本轮 finding | 本轮 HARD | 本轮 shorts |
|---|---:|---:|---:|---:|
| bk7258-4L | 689 | 2,421 | 1,595 | 1,437 |
| candis-esp32s31-6L | 1,490 | 7,081 | 4,425 | 3,680 |
| cooleasy-pico2 | 182 | 622 | 383 | 356 |
| esp32-s3 | 483 | 1,505 | 587 | 1,364 |
| gd32e230 | 404 | 960 | 576 | 780 |
| hengshanpai-d133-4L | 470 | 1,775 | 860 | 1,286 |
| huangshanpai-sf32-4L | 2,007 | 4,281 | 3,214 | 2,848 |
| liangshanpai-skystar | 131 | 1,177 | 515 | 783 |
| liangshanpai | 191 | 1,006 | 228 | 930 |
| logicpi-fpga-g1 | 1,315 | 7,816 | 3,907 | 4,798 |
| logicpi-z1-2L | 213 | 1,063 | 681 | 546 |
| lushanpai-k230-6L | 1,745 | 7,758 | 5,227 | 3,803 |
| pix-esp32p4-6L | 1,257 | 3,005 | 1,404 | 2,753 |
| stm32f103c8t6 | 69 | 325 | 211 | 182 |
| tiankongxing-screen-2L | 165 | 497 | 287 | 365 |
| **合计** | **10,811** | **41,292** | **24,100** | **25,911** |

逐板明细保存在 `reports/corpus15-20261219-copper-envelope.json`（`totals` 与 15 个
`boards[]`）；上一轮原文件 `reports/corpus15-20261219.json` 没有覆盖写入。

## 5. 口径边界

- 这是几何建模变化，不是阈值调整。全部 HARD 增量均可由 LINE 半宽造成，没有修改
  `DEFAULT_MIN_SPACING`；POUR 的 anti-pad keepout 仍为独立假设参数。
- 新数字是更严格的几何断言，不等于已确认缺陷。`confirmed short` 仍未逐条裁决，
  继续保持 0；`FOREIGN_NET_SHORT` 是几何接触候选，需要逐条审阅后才能上升为
  「已确认」状态。
- PADDING/端点仍使用线段到点的平方端帽近似；本次没有改 PADDING 语义，也没有把
  `summarize_spacing_bands()` 的 4/6 mil 分带当作阈值。分带只用于展示分布。
- 多标签铜岛与 POUR 外框分类没有改变判定路径；本文只记录 LINE 与 POUR 的宽度
  如何进入几何距离，未把多标签证据当成同网证明或降级依据。
