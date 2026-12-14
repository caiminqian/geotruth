# HARD4 报告：LINE-PAD / LINE-POUR 的逐条语义核对

- 日期：2026-12-14
- 范围：7 块真板语料（LogicPI FPGA G1 + T2 登记的 6 块）；几何层 `check3` 的 LINE-PAD 与 LINE-POUR 残余 HARD 归因。
- 基线：`T2_REPORT.md` 的六块结果与 `LOGICPI3_REPORT.md` 的 LogicPI 第三轮结果（`min_spacing=6.0 mil`、`pour_clearance=6.0 mil`，均未改变）。
- 原始样本：`~/workspace/jlceda-ai-competition/corpus-files/`；`corpus/manifest.csv` 未改。

## 1. 结论先行

本轮只做了**一个可由原始 PAD 记录直接证明的几何建模修复**：PAD 的钻孔
已经覆盖整块外轮廓、实际铜环宽度为零时，不再把它还原成实心圆盘或矩形继续
参与距离计算。这不是阈值放宽，也不是把 finding 降级：对应 PAD 根本没有
可短路的铜面。

七块板全部重跑后的对照如下：

| board_id | 元素数（旧→新） | findings（旧→新） | HARD（旧→新） | WARN（旧→新） | HARD 差 |
|---|---:|---:|---:|---:|---:|
| `logicpi-fpga-g1` | 11,309 → **11,285**（PAD 1,030 → 1,006） | 5,267 → **5,224** | 1,346 → **1,315** | 3,921 → **3,909** | **−31** |
| `stm32f103c8t6` | 667 → 667 | 183 → 183 | 69 → 69 | 114 → 114 | 0 |
| `cooleasy-pico2` | 1,207 → 1,207 | 421 → 421 | 182 → 182 | 239 → 239 | 0 |
| `gd32e230` | 1,062 → 1,062 | 788 → 788 | 404 → 404 | 384 → 384 | 0 |
| `liangshanpai` | 3,093 → 3,093 | 969 → 969 | 191 → 191 | 778 → 778 | 0 |
| `liangshanpai-skystar` | 2,839 → **2,807**（PAD 338 → 306） | 785 → 785 | 123 → 123 | 662 → 662 | 0 |
| `esp32-s3` | 2,325 → 2,325 | 1,401 → 1,401 | 483 → 483 | 918 → 918 | 0 |
| **合计** | **22,502 → 22,446** | **9,814 → 9,771** | **2,798 → 2,767** | **7,016 → 7,004** | **−31** |

T2 语料的 6 块中也存在“孔径≥外形”的 PAD 记录。规则本身同样可以应用于
它们，但这些 PAD 中没有一条脱离零铜 PAD 后形成新的 finding。唯一改变的是
`liangshanpai-skystar` 的元素清点：32 个零铜 PAD 被移出几何列表，`PAD`
由 338 降到 306（元素总数 2,839 → 2,807），HARD/WARN 计数不变。
其余 T2 板的 PAD 集合没有这些零铜记录，元素数也未改。

LINE-PAD / LINE-POUR 两个专项类别的 HARD 数量：

| board_id | LINE-PAD HARD（旧→新） | LINE-POUR HARD（旧→新） |
|---|---:|---:|
| `logicpi-fpga-g1` | 522 → **505**（−17） | 197 → 197 |
| `stm32f103c8t6` | 23 → 23 | 31 → 31 |
| `cooleasy-pico2` | 15 → 15 | 50 → 50 |
| `gd32e230` | 288 → 288 | 72 → 72 |
| `liangshanpai` | 64 → 64 | 80 → 80 |
| `liangshanpai-skystar` | 36 → 36 | 59 → 59 |
| `esp32-s3` | 208 → 208 | 125 → 125 |
| **合计** | **1,156 → 1,139** | **624 → 624** |

本轮 LOGICPI 的 31 条净减少中，LINE-PAD 17 条（11 条接触 + 6 条间距）、PAD-PAD
12 条、FILL-PAD 2 条；**LINE-POUR 的 HARD / WARN 一条都没有改动**。12 条
WARN 减少来自 POUR-PAD：零铜 PAD 不能作为“POUR 内容纳 anti-pad 的异网铜
面”继续参与判定。也就是说，修复同时处理了 LINE-PAD 与 PAD-PAD/PAD-POUR 的
同一几何错误，但**没有删除或降级任何仍然真实存在的 LINE-POUR 断言**。

## 2. 原始记录的采样方法

对每块板执行同一命令：

```bash
PYTHONPATH=src python3 -m geotruth.cli check3 \
  "../corpus-files/$board_id.epru"
```

逐条读取 findings 的 `detail`（`primitive_id`、`net`、`layer`、`center`、
`clearance`、`containment_margin`、`level`、`tag`），再回原文件取对应
`LINE` / `PAD` / `POUR` 记录核对几何本体。密码/板框等非铜记录在 `check3`
加载阶段已按 `netName` 与铜层类型过滤，本轮没有放宽该过滤。

### 2.1 LINE-PAD 的实际类别

LINE-PAD 采样覆盖全部 7 块板。按几何关系，PASS 的 finding 只有三类：

1. **端点入盘**：LINE 的一个端点（或整段）位于 PAD 外轮廓内；
2. **线身横越**：线段穿过 PAD 外轮廓，两端在盘外；
3. **Pad 环/槽孔附近的间距**：线段位于孔洞中但距孔壁不足 `min_spacing`。

以上三类在 `scan_elements` 中分别对应
`_segment_polygon_distance()`、`_segment_circle_annulus_gap()` 和
`_segment_polygon_polygon`/圆环距离。第一、二类只有在「线网 == PAD 网」
时才会在 `scan_elements` 的成对循环前被跳过；本轮抽查的 1,156 条 LINE-PAD
HARD 里**没有任何一条两侧 net 完全相同**的邻接对。因此不能把“端点落在板上”
本身当作连接豁免：该 PAD 的 `PAD_NET` 已定义它**属于另一个网络**，落在
铜上仍是异网接触。

“线身刚好擦过 PAD 边缘”的记录同样保持 HARD：PAD 是闭合多边形，线段
端点或边与 PAD 边相交会得到 0，是明确的几何结果，不是浮点容差碰巧
产生的。

### 2.2 焊盘形状与尺寸字段

对 `PAD` 记录抽样到的字段：

- `defaultPad.padType`：`ELLIPSE`、`OVAL`、`RECT`、`POLYGON`；
- `defaultPad.width` / `height`：局部外形尺寸（mil）；
- `holeWidth` / `holeHeight`（`hole.width` / `hole.height`）；
- `plated`；`layerId`（12 = MULTI / 贯穿层）。

本轮重点核对的是**孔 vs 外形**，因为 `PAD` 的 `hole` 是钻孔，不是一块背景
孔。现有代码对圆形 PAD 取 `min(hole.width, hole.height)/2` 作为孔半径；
如果这个短边等于甚至大于 `defaultPad.width`（圆形 PAD 的 `width=height`），
则圆面没有剩余铜，`Circle(radius=pad_width/2, hole_radius=hole_min/2)` 形成
零宽圆环。矩形 PAD 若 `hole.width >= pad.width` 且 `hole.height >= pad.height`，
同样没有铜。

在 LogicPI 语料中，六个 `PAD` 定义 `e88923-e8 ... e88923-e13` 全部满足：

```text
defaultPad: ELLIPSE, width = 40, height = 40
hole:       SLOT, width = 40.2, height = 40
plated:     true
```

短轴孔径 40 与外径 40 相等；在长轴上孔还更长（40.2 > 40），所以铜环在两个
方向上都是零宽。旧实现按 `Circle(radius=20, hole_radius=20)` 计算，走线只要
一个端点在孔里、另一端伸到盘外就会沿“由孔到铜环”的路径触网；这里实际没有
铜。六个 PAD 定义在 4 个组件实例中被复用，共得到 24 个独立 PAD 实例。
这一组实例的 17 条 LINE-PAD、12 条 PAD-PAD、2 条 FILL-PAD finding 全部
因此消失；它们的修复前 `detail` 都指向 `e88923-e8`…`e88923-e13`。
人工抽查的零铜 PAD 的 `plated=True` 说明这是带 `hole` 的电镀记录，而不是
无连接的机械孔，因此 “plating 存在” 本身不足以证明存在铜环——必须看几何。

修复的判定刻意采用 **“零面”门槛**，不按百分比省略 PAD：

- 圆形：`hole_min_diameter >= pad.width - 1e-6`；
- 矩形：`hole.width >= pad.width - 1e-6` **且**
  `hole.height >= pad.height - 1e-6`。

例如 RECT PAD `40 × 40`、孔 `40 × 20` 仍然保留（还剩上下两条铜）；
普通带孔 PAD `40 × 40`、孔 `36 × 36`（2 mil 是实铜）也仍然按铜环计算。
`1e-6` 只是浮点相等判断，不参与任何间距阈值。

### 2.3 网络归属判定

`PAD_NET` 记录 head 的四段 ID 形如：

```json
["PAD_NET", "组件ID", "pad数码", "该 footprint 内的 PAD 图元ID"]
```

`check3` 先按封装文档 UUID → PAD 图元 ID 解析，PAD_ID 找不到时回退到同一
footprint 内按 pad 数码匹配；没有 `Footprint` ATTR 的旧组件只在该 PAD ID
全局唯一时采用。抽查结果：

- 七个 board 的 `PAD_NET` 四段结构一致；第 4 段均为字符串，有限制的
  fallback 不会在多个 footprint 都含同一 ID 时乱猜；
- 本轮逐对核对的 findings 里没有任何 `net_a == net_b` 的 LINE-PAD 或
  LINE-POUR；``$1N...`` / ``$1I...`` 类自动网络名没有做任何跨别名合并，
  因为源记录没有给出等价关系。

因此本轮没有把“端点落钉”改判为连接，也没有为了压数字合并网络名。
没有编辑器 DRC、铜皮回读或等价网络声明时，任何此类批量改判都会是无证据
豁免。

### 2.4 POUR 边界与避让

LINE-POUR 抽查覆盖全部数：

- **完全包络 + 余量不足**：线段完全在 POUR 内，`containment_margin =
  boundary − width/2 < keepout` → 维持 HARD；
- **切边**：线段端点或线身越出 POUR，`containment_margin=None` → 维持
  HARD；
- **完全包络 + 余量足够**：`containment_margin >= keepout` → WARN，
  `pour-clearance-assumed` 不再计作确定短路。

上述口径与 `LOGICPI3_REPORT.md` 和 `tests/test_pour_semantics.py` 一致；本轮
没有发现可证明的“实际仍在 POUR 内却被判为切边”的记录。因此 LINE-POUR 的
HARD/WARN 保持 197/2,486（LogicPI）及其余各板基线不变。

一个已知但**不影响本轮裁决**的覆盖缺口：`liangshanpai-skystar` 少量 `POUR`
路径带 `ARC` 曲线，`_parse_polyline()` 按既有保守口径停在曲线前（不采样）。
这只会减少几何元素/发现，不会凭空制造 LINE-POUR HARD；本轮没有把它作为
删除或降级已有 finding 的理由。

## 3. 被删除的 31 条 HARD 是什么

在 LogicPI 上，用 finding 指纹逐一对比后，删除项全部落在同一个零铜 PAD
族：

| 类别 | 旧 HARD | 新 HARD | 差 |
|---|---:|---:|---:|
| `LINE-PAD` → `FOREIGN_NET_SHORT` | 11 | 0 | −11 |
| `LINE-PAD` → `SPACING_VIOLATION` | 6 | 0 | −6 |
| `PAD-PAD` → `FOREIGN_NET_SHORT` | 9 | 0 | −9 |
| `PAD-PAD` → `SPACING_VIOLATION` | 3 | 0 | −3 |
| `FILL-PAD` → `FOREIGN_NET_SHORT` | 1 | 0 | −1 |
| `FILL-PAD` → `SPACING_VIOLATION` | 1 | 0 | −1 |
| **合计** | **31** | **0** | **−31** |

这 31 条原始记录里的 `primitive_id_b`（或等价一侧）均指向
`e88923-e8`…`e88923-e13`；没有一条涉及其他普通 PAD。12 条 WARN 同样
全部是 `POUR` 对这些零铜 PAD 的 `pour-clearance-assumed` 记录。

可以把修复理解成：

```text
旧模型：线进入 40 mil 的“铜轮” -> 与 40 mil 孔的铜环距离 0 -> 短路
新模型：40 mil 孔 + 40 mil 外径 -> 铜环宽度 = 0 -> 无铜面 -> 不参与
```

## 4. 变异测试

新增 `tests/test_pad_zero_copper.py`（5 项），覆盖：

1. 孔径略小于外径（36/40）时仍保留 2 mil 真实铜环并报接触；
2. 40 × 40 外形 + 40.2 × 40 槽孔（短轴等于外径）时不生成短路；
3. 矩形外形 + 两轴均被孔覆盖时，PAD 不出现在 `load_elements` 中；
4. 单轴被孔覆盖的矩形 PAD 仍保留（不把剩余铜片误删）；
5. 实心 PAD 的旧行为不变，线穿中心仍报 `FOREIGN_NET_SHORT`。

阳性对照：临时把 `_pad_element()` 中 `if _pad_is_copper_free(pad):` 改为
`if False:` 后运行 `python3 tests/test_pad_zero_copper.py`，返回 1，
`test_rect_pad_swallowed_by_hole_is_not_copper` 在断言 PAD 不存在处失败；
恢复原文件后 5/5 再次全绿。同一轮还跑了已有的
`test_pad_hole_geometry.py`（8 passed）、`test_pad_geometry.py`（3 passed）、
`test_pour_semantics.py`（6 passed）。

## 5. 全量回归

在沙箱当前不带 `pytest` 的环境里，按仓库既有做法逐模块导入并调用所有
`test_*` 函数（没有用任何 pytest 专用夹具绕过）：

```text
TOTAL 102  FAILED 0
```

其中新增的 5 项均通过。`tests/test_golden.py` 4/4 通过，golden fixture
（`P1.esch2`、`PCB2.epcb2`、六层 `fixed-node-6l.epru`）未改动；
`reports/sample-demo.html` 与 `reports/sample-sixlayer.html` 也未改写。
`check3` 的 `DEFAULT_MIN_SPACING` 仍为 6.0，`DEFAULT_POUR_CLEARANCE` 仍为
6.0，没有新增任何可调的豁免项。

## 6. 复现与提交

```bash
cd /home/hatch/workspace/jlceda-ai-competition/geotruth
for b in logicpi-fpga-g1 stm32f103c8t6 cooleasy-pico2 gd32e230 \
         liangshanpai liangshanpai-skystar esp32-s3; do
  PYTHONPATH=src python3 -m geotruth.cli check3 \
    "../corpus-files/$b.epru"
done
python3 tests/test_pad_zero_copper.py
```

本轮修改仅 `src/geotruth/check3.py`、`tests/test_pad_zero_copper.py`
与本报告；已按 `caiminqian <caiminqian@gmail.com>` 做本地提交，**没有
`git push`**。
