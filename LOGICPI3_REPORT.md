# LogicPI FPGA G1 真板扫描 · 第三轮残余 HARD 归因

## 结论摘要

在 `LOGICPI2_REPORT.md` 所用同一份语料
`logicpi-fpga-g1.epru`（SHA-256
`218850439c973d91f05481e552b0df372f444f3bd1cb91a48bb911b235d33ce7`）
上继续做残余 HARD 归因。本轮只修了一个可由原始记录直接证明的几何建模
错误：电镀过孔 PAD 的 `hole` 被整个圆盘模型盖掉了。

| 指标 | 第二轮 | 本轮修复后 |
|---|---:|---:|
| 几何元素 | 11,309 | 11,309（不变） |
| findings 总数 | 5,310 | **5,267（−43）** |
| **HARD** | **1,389** | **1,346（−43）** |
| WARN | 3,921 | 3,921（不变） |
| contact 型 HARD | 833 | 782（−51） |
| spacing 型 HARD | 556 | 564（+8） |

没有降低 `min_spacing` / `pour_clearance`，没有合并网络名，没有删除发现，也没有
把“几何相交”改成 WARN。43 条净减少全部来自“线段完全落在 PAD 钻孔内、没有
触碰铜环”的情形；其中 8 条仍同时构成真实的间距问题（铜环余量不足 6 mil），
因此只是由 `FOREIGN_NET_SHORT` 变成 `SPACING_VIOLATION`，并非消失。

当前仍有 1,346 条 HARD。它不是一堆可以“再调一下”的待修余数：抽查显示多数是
异网、异层都不成立的真实几何断言（例如信号线压在另一器件焊盘上）；剩余也确实
包含尚未建模的 OVAL/POLYGON 焊盘轮廓和部分 FILL 等未覆盖类别。本报告不把它们
降级，也不把“真板 HARD 接近 0”作为本轮结果来宣称。

## 1. 语料、元素盘点与性能

| 项目 | 值 |
|---|---:|
| 文件 | `logicpi-fpga-g1.epru` |
| SHA-256 | `218850439c973d91f05481e552b0df372f444f3bd1cb91a48bb911b235d33ce7` |
| 几何元素 | 11,309（LINE 9,522 / PAD 1,030 / VIA 697 / POUR 12 / FILL 48） |
| findings | 5,267（HARD 1,346 / WARN 3,921） |
| 扫描耗时 | 约 3.2 秒（本轮实测 3.17 秒，含解析与序列化） |

元素集合没有变化：11,309 个元素仍来自 281 个 PCB `COMPONENT` 实例、783 条
`PAD` 定义（展开到板上的 1,030 个焊盘实例）、697 条有效 `VIA`、12 条 `POUR` 和
48 条 `FILL`。择优后的 3.5 秒仍明显低于上一轮的 10 秒目标，粗筛网格没有为了
本轮的孔洞模型改变索引口径。

## 2. 原始记录抽样

### 2.1 焊盘形状

783 条 `PAD` 定义的 `defaultPad.padType` 分布：

| 形状 | 数量 | 本轮处理 |
|---|---:|---|
| `ELLIPSE`（宽高相等） | 496 | 圆形焊盘；有 `hole` 时建铜环，否则实心圆 |
| `RECT` | 219 | 旋转后的四边形；无孔，保持完整矩形 |
| `OVAL`（胶囊） | 64 | 不生成猜测外形，继续不参与 HARD 判定（潜在漏报，不是假阳性） |
| `POLYGON` | 4 | 同上；不把路径近似成矩形 |

抽查的 `PAD` 记录还确认：783 条全部 `plated=True`；其中 728 条 `layerId=1`，
55 条 `layerId=12(MULTI)`，后者全部带 `hole`。在本语料里没有出现非电镀安装孔的
铜交互行为，因此不存在“非电镀孔被错误当铜”的样本。矩形焊盘没有非零圆角
（`defaultPad.radius=0`），本轮没有引入额外的圆角外推。

需要明确：本轮只为**圆形且可用 `hole` 表示钻孔的 PAD** 删除了孔心区域。OVAL
与 POLYGON 仍未建模，是已知的漏报方向，不是本轮 HARD 的来源，也不能拿来
换取“减少若干假阳性”。

### 2.2 同一封装内的焊盘

`PAD_NET` 的第四段是 footprint 内 PAD id，而不是全局唯一编号；解析仍按
`PCB ATTR[Footprint] → FOOTPRINT 文档 → PAD id/pad number` 的顺序进行，不同
封装实例之间不会合并。抽查的 224 条 `PAD-PAD` HARD 中没有任何两侧属于同一个
`COMPONENT`：它们要么来自两个实际放置的器件，要么来自同一 footprint 定义被
多实例复用，但落在不同 component 上。后者是正常的“同形式、不同实例”，不构成
“同一个封装内部两脚并网”的证据。

### 2.3 走线端点落在焊盘内的连接语义

本轮在 51 条 `LINE-PAD` contact 中发现：有 46 条线段完全位于大直径 PAD 的
`hole` 内（例如 6.26 mm 钻孔、PAD 外径约 19.1 mm），线身完全没有进入铜环；
另有 5 条位于 2 mm 级钻孔内。原先这些条目按“线心距 PAD 中心小于半径”判成
`FOREIGN_NET_SHORT`，其中线上网和 PAD 网确实不同，但物理上线是从**空洞**穿过。
按铜环重新算，这些线段对铜的最小间距等于 `hole_radius − segment_max_distance`，
不再是负数。

修复后，仍有 256 条 contact 的线端点真正落在焊盘铜面上，65 条线身横穿铜环；
这些条目继续是 HARD。端点落在异网焊盘铜面上仍属于几何短路断言；本轮没有把
“端点落钉”改写成连接，因为已经按 PAD_NET 判出的网络确实不同。若后续拿到
编辑器 DRC / 铜皮回读，可以再复核，但不能仅凭端点位置豁免。

### 2.4 FILL

`FILL` 总量 1,328 条，其中只有 48 条同时具有非空 `netName`、真实铜层
（1、2、16、17 层）和可闭合 ≥3 点的路径，因此进入本检查。48 条中 31 条
`FILL-PAD` 为 HARD；另有 2 条 `POUR-FILL`、6 条 `VIA-FILL`。抽查的 `FILL` 均为
`fillStyle=SOLID`、`width=0.2`、`refs=[]`、`networkList=[]`，且 `isBridgingCopper`
在全部 48 条中为 `False`。

`isBridgingCopper=False` 也出现在旧 DEMO 的非铜/描边 FILL 上，但它本身不足以
证明“本记录不是铜”；本语料也没有 anti-pad、岛欠、keepout 或镂空表达。把所有
`FILL` 全部丢弃会变成无证据的批量豁免，因此保留它们的几何事实；如果后续有编辑器
铜皮回读，可逐条判“实际是否有铜”。31 条 FILL-PAD 的 24 条 contact / 7 条
spacing 中，本轮没有发现可整体删除的同层/同网误判。

### 2.5 层映射

PCB 块的 `LAYER` 表产生 34 个物理铜层：`1, 2, 15..46`。`layerId=12(MULTI)` 是
“多层”选择位，不是第 12 铜层；55 条 `plated=True` 的 layer-12 PAD 按全部 34 层
参与，非电镀孔不产生铜。对 697 条 `VIA`，本文件只有 `viaType=NORMAL`，没有
盲孔/埋孔的上下层字段；701 条的 `unusedInnerLayers` 为空、其余 4 条为 `null`，
不能把某层排除在铜柱之外，因此现有“贯穿全部铜层”的保守口径保留。抽查的
114 条 `VIA-LINE` 全部是 `5.995 ≤ d < 6.0 mil` 的 spacing，不是“层映射误报”，
也不是可对阈值放宽的对象。

## 3. 本轮修改的几何模型

### 3.1 原实现的问题

圆形 `PAD` 被还原成一个实心圆盘。真实 `PAD` 的 `hole` 字段是钻孔：线可以
从孔洞中心穿过而不碰到铜环。旧代码只把 `hole_diameter` 保存在 `_PadDef` 里
供盘点记录使用，没有进入距离计算，于是“线心正好在孔心”也被当作接触，并继续
沿用负的 `clearance`。

### 3.2 新规则

- `Circle` 增加 `hole_radius`（最后一个带默认值的字段，不改变既有构造）。
- `_pad_element` 对圆形 PAD 把 `min(hole.width, hole.height) / 2` 传入；
  SLOT 只取短边，是保守近似：不会把孔外的铜误删成孔。
- 线段—圆环新增 `_segment_circle_annulus_gap`：若整条线段两端都在内径以内，
  返回 `hole_radius − max(endpoint distance)`（到铜环的间距，可为 0）；若线段
  的任一段落在铜环内（内径与外径之间），返回 0；若整段线在圆外，返回原来的
  圆盘外距。非圆形 PAD 仍走原矩形/实心圆分支。
- 多边形—PAD 圆环增加保守分支：只有当整个多边形的所有顶点都落在孔洞内时，
  才把它视为孔内；否则沿用原来的多边形—圆盘判定。这样不会因为“孔较大”把
  仍然伸进铜环的异网焊盘一起放过。

一条从孔里穿出、另一端到达铜环的线仍为 0（真实接触）；一条远离铜环、在孔
边缘以内的线如果留下不足 6 mil 的余量，会得到 `SPACING_VIOLATION`，不会
被悄悄删除。

### 3.3 真板变化

| 类别 | 第二轮 | 本轮 | 差 |
|---|---:|---:|---:|
| LINE-PAD | 565 | 522 | −43 |
| 其中 contact | 372 | 322 | −50 |
| 其中 spacing | 193 | 200 | +7 |
| PAD-PAD | 224 | 224 | 0 |
| 其中 contact | 139 | 138 | −1 |
| 其中 spacing | 85 | 86 | +1 |
| 全量 contact HARD | 833 | 782 | −51 |
| 全量 spacing HARD | 556 | 564 | +8 |
| 全量 HARD | 1,389 | 1,346 | −43 |

按对照样本，43 条净减少来自“线在孔内、且到孔壁余量 ≥ 6 mil”的 43 条；另有
7 条 LINE-PAD 从 contact 改判为 spacing。PAD-PAD 中一条圆盘—矩形组合原先与
圆孔内矩形接触，现也按孔内间距处理，但余量仍小于 6 mil，因此只从 contact 变
spacing。这 8 条仍严格 HARD；其中 1 条 LINE-PAD 恰好位于孔内缘，算作接触，
未做“刹车”式豁免。

### 3.4 变异检查

把 `_pad_element` 回到不传 `hole_radius` 的旧调用后运行
`python3 tests/test_pad_hole_geometry.py`，解析测试立即失败：解析得到的
`Circle.hole_radius` 为 0、通过整块圆盘的断言不再成立。恢复新调用后 8 项
全部通过。直接几何测试在删除 `hole_radius` 时也会退回“整盘接触”的旧行为。
该回归由新测试文件守住，而不是只靠真实板统计。

## 4. 其余类别：本轮没有继续降级的部分

### 4.1 LINE-PAD

固定语料上保留 **522** 条：322 contact / 200 spacing。按 PAD 形状与层拆分：

| PAD 类型 | contact | spacing | 合计 |
|---|---:|---:|---:|
| `RECT`，`layerId=1` | 254 | 176 | 430 |
| `ELLIPSE`，`layerId=12(MULTI)`，带钻孔 | 57 | 22 | 79 |
| `ELLIPSE`，`layerId=1`，无孔 | 11 | 2 | 13 |
| 合计 | 322 | 200 | 522 |

本轮修正前的 51 条“线段完全在钻孔内”的候选中，43 条已因铜环间距大于 6 mil
而不产生 finding，7 条距离铜环仍不足 6 mil 被改为 spacing；余下以铜环边界的
1 条仍是 contact。修改后的 57 条 layer-12 孔洞 PAD 组合里，许多是线端点真正
落在铜环上，另一些是线身横越铜环；这些继续保持 HARD。254 条 RECT 组合没有
可整体删除的系统性旋转/长度错误，也没有证据支持把“端点落在异网焊盘”视为
连接；它们仍逐条保留。

端点落钉这件事在清点上仍约 256 条 contact（另有约 66 条为线身横越或恰在
内孔边界），没有因为本轮孔洞规则被混入。200 条 spacing 中，新增的约 7 条正是
原来穿孔但贴近铜环的线；其余为原有的真实 6 mil 内邻接，不属于阈值调整。

### 4.2 PAD-PAD / 同一封装

224 条 PAD-PAD 均由不同 `COMPONENT` 实例组成；本轮没有发现“一个封装内部两个
焊脚”的重叠证据，也没有把共享 footprint 的多实例当作同一封装。形状组合为
140 条圆—矩形、82 条矩形—矩形、2 条矩形—圆；交集仍是异网几何事实。孔洞
分支只额外回收了一例“矩形完整在矩形 PAD 的孔内”的 contact，它因间距仍小于
6 mil 而保留为 spacing；没有对 PAD-PAD 做批量降级。

### 4.3 VIA-POUR / VIA-LINE / VIA-PAD / VIA-VIA

`VIA` 的 697 条几何元素全部按贯穿全部铜层处理。`VIA-POUR` 143 条（84 contact /
59 spacing）中，POUR 包络与整根铜柱相交；`VIA-LINE` 114 条全部是临界 spacing；
`VIA-PAD` 35 条（4 contact / 31 spacing）的通孔确实落在同层异网焊盘附近；
`VIA-VIA` 9 条同样是 4.0–5.326 mil 的真实 spacing。本文件没有可靠的盲埋孔上下层
字段，不能靠猜测把这些 VIA 限制到更小的层集合；更不能通过把铜柱缩成点来“消”
接触。它们的 HARD 状态是几何覆盖集合的直接结果，不是层号比较漏掉的可修复项。

### 4.4 POUR-PAD / POUR-POUR / POUR-FILL

`LINE-POUR` 197、`POUR-PAD` 55、`POUR-POUR` 8、`POUR-FILL` 2。POUR 的 WARN
已要求完整铜包络到边框至少保留 `pour_clearance=6 mil`；这些 HARD 要么实际外包络
不足、被边界切开，要么是非 POUR 的直接接触。`POURED` 记录虽然存在，但包含大量
ARC 曲线，当前 `_parse_polyline` 明确不采样 ARC；本轮没有把未采样的最终注铜图形
当作声明包络的替代，也没有据此猜测可删除的接触。

### 4.5 OVAL / POLYGON 焊盘

64 条 OVAL 和 4 条 POLYGON 仍保持“不猜外形”的保守状态。它们当前不生成几何，
因此不会制造本轮的 HARD；若以后补成椭圆/多边形，可能新增漏报的检测，而不是
自动减少 HARD。这里不做任何“已覆盖”声明。

## 5. 残余清单与测试

`reports/logicpi3-residual-hards.json` 记录这次扫描的 1,346 条 HARD
detail，以及按组合汇总的 contact/spacing 数。按本轮 CLI 的完整分类：

| 组合 | HARD | contact | spacing |
|---|---:|---:|---:|
| LINE-PAD | 522 | 322 | 200 |
| LINE-POUR | 197 | 166 | 31 |
| PAD-PAD | 224 | 138 | 86 |
| VIA-POUR | 143 | 84 | 59 |
| VIA-LINE | 114 | 0 | 114 |
| POUR-PAD | 55 | 36 | 19 |
| VIA-PAD | 35 | 4 | 31 |
| FILL-PAD | 31 | 24 | 7 |
| VIA-VIA | 9 | 0 | 9 |
| POUR-POUR | 8 | 6 | 2 |
| VIA-FILL | 6 | 0 | 6 |
| POUR-FILL | 2 | 2 | 0 |
| **合计** | **1,346** | **782** | **564** |

测试：先前的 **89 + 8 = 97** 个测试函数全部通过；新增
`tests/test_pad_hole_geometry.py` 8 项覆盖（a）孔内线段不短路、（b）线接触铜环仍
短路、（c）孔内距铜环不足阈值为 spacing、（d）多边形完全在孔内不误报、
（e）解析到 `PAD.hole` 时 `Circle.hole_radius` 被正确填充、（f）实心 PAD 的旧行为
不变。`test_golden` 4/4 通过，fixture/golden 未改；仓库自带可复现性测试也验证
`reports/sample-demo.html` 未被本轮改动影响。沙箱没有 `pytest`，沿用仓库既有
逐模块纯 Python runner；`python3 tests/test_pad_hole_geometry.py` 可单独运行，
输出 `8 pad-hole geometry tests passed`。

## 6. 仍未覆盖 / 下一步

1. **OVAL / POLYGON 焊盘**（64 + 4 条定义）：需要补椭圆/多边形轮廓及相应的
   线—圆环/线—多边形距离；这仍可能增加 finding，不应以“补模型”代替本轮降级。
2. **SLOT 孔与大尺寸孔的形状**：当前 SLOT 只用短边近似圆孔；若要完全还原缝槽，
   需要把内孔近似为椭圆或矩形孔，并在相交判定中做真正的差集。现在保留短边口径
   是保守方向，允许残留少量假阳性。
3. **FILL 的物理表示**：`isBridgingCopper=False` 仍没有可靠语义；拿到编辑器铜皮
   或 DRC 回读后才能逐条判断，本轮不擅自把 31 条删除。
4. **VIA 层范围**：本文件没有盲/埋孔层字段；需要向 EDA 侧或生产文件取得可信的
   层范围，目前“贯穿全部铜层”是唯一不猜测的保守口径。
5. **DRC 级判据**：剩余的大部分是异网几何接触；除非有编辑器 DRC / 铜皮回读，
   不能把它们改成 WARN。下一步若要继续压 HARD，应先补 OVAL/POLYGON 与 FILL
   裁量，再复核 `POUR` 最终铜皮，而不是继续下调阈值。

本轮没有推送任何 commit；所有改动仅提交到本地 `master`，未执行 `git push`。