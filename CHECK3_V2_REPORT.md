# 检查③ v2 报告：六层 fixture、逐层判定与 POUR 几何

## 1. 结论

- 新 fixture：`tests/fixtures/sixlayer/fixed-node-6l.epru`（另有 `tests/fixtures/sixlayer/README.md`），
  来自自有固定节点 6 层主板的 EDA 原生文件 `gen_eda.py` 输出。文件 640 行、184,609
  字节；与生成器输出逐字节一致，SHA-256 为
  `b62f80f4dbf9d3dee3e87ebe55f9a7adff9de29112e442a22251e589c25c74d8`。
- v2 的 `check3` 修正了 v1 按 `PAD` 图元 id 全局去重导致六层文件只剩 8 个 PAD 的问题，
  改为按 FOOTPRINT 文档 UUID 匹配并解析 `PAD_NET`；同时加入物理铜层过滤和 POUR 多边形。
- 六层基线跟随 `check_spacing` 默认 6.0 的判定结果：元素数 **68**
  （`PAD` 64 + `POUR` 4），`FOREIGN_NET_SHORT` **64 条**，
  `SPACING_VIOLATION` **0 条**。64 条全部是 `POUR` 与不同网络 PAD 的 XY 重叠；
  没有 PAD–PAD、POUR–POUR 相接或同网重叠的报告。
- **这不是靠阈值调整得到的基线。** `DEFAULT_MIN_SPACING` 保持 6.0；64 条 finding
  的几何 `clearance` 均为 0.000 或负数（实际多边形包络相交），既不是间距小的
  “贴近”告警，也不是把阈值抬高后翻转出来的结果。
- 未找到任何“把内层 `POUR` 当作丝印/封装图形而漏报”或“把 `layerId=12`
  当成无效层而漏报”的实现缺陷。因果与判读边界见第 6 节。

## 2. fixture 与来源

- 原始备份/生成位置：`~/workspace/xiangshu/fixed-node-pcb/fixed-node-6l.epru`，
  生成器 `~/workspace/xiangshu/fixed-node-pcb/gen_eda.py`（README 记录的版本为
  2026-10-25 v1.5）。
- 复制到本仓库后 SHA-256：
  ```text
  b62f80f4dbf9d3dee3e87ebe55f9a7adff9de29112e442a22251e589c25c74d8
  ```
- `gen_eda.py` 的 `mm()` 用 `39.3701` 做 mm→mil 换算；fixture 坐标按源文件原值保存，
  本报告列出的 `0.000`、`1524.804` 等就是源文件坐标单位（本文件中对应 mil 量级，
  不做额外的 mm/µm 换算）。fixture README 同时说明该文件是**布局阶段源文件**，
  不是“A DRC 已通过”的证明。

## 3. `.epru` 记录盘点

`geotruth scan tests/fixtures/sixlayer/fixed-node-6l.epru` 的实际计数：

```text
DOCHEAD 15, LAYER 251, ACTIVE_LAYER 13, CANVAS 13,
PAD 86, POLY 12, ATTR 90, META 15, META_MODIFY 1,
LAYER_PHYS 17, NET 25, COMPONENT 33, PAD_NET 64,
POUR 4, UNIVERSAL 1
```

按 `DOCHEAD.docType` 切块：

| 块类型 | 行数 | 内容 |
|---|---:|---|
| FOOTPRINT | 397 | 12 个封装定义；PAD/POLY/ATTR 位于块内 |
| PCB | 237 | 电路、33 个 COMPONENT、64 条 PAD_NET、4 条 POUR、1 条板框 POLY |
| BOARD | 3 | 板元数据 |
| CONFIG | 3 | 全局配置 |

### 3.1 LAYER / layerId 映射

PCB 块有 23 条 LAYER 记录。物理铜层集合由其中的 `TOP`、`BOTTOM`、`SIGNAL`
推出：

| layerId | layerType | layerName | 本文件用途 |
|---:|---|---|---|
| 1 | TOP | Top Layer | L1 外层信号 |
| 2 | BOTTOM | Bottom Layer | L6 外层信号 |
| 3 / 4 | TOP_SILK / BOT_SILK | 丝印 | 无网络，非铜 |
| 5 / 6 | TOP_SOLDER_MASK / BOT_SOLDER_MASK | 阻焊 | 无网络，非铜 |
| 7 / 8 | TOP_PASTE_MASK / BOT_PASTE_MASK | 台浆 | 无网络，非铜 |
| 9 / 10 | TOP_ASSEMBLY / BOT_ASSEMBLY | 预装 | 无网络，非铜 |
| 11 | OUTLINE | Board Outline | 板框，唯一一条 PCB POLY（无网络） |
| 12 | MULTI | Multi-Layer | 多层焊盘/通孔的选择位，不是第 13 个物理铜层 |
| 13 / 14 | DOCUMENT / MECHANICAL | 文档/机械 | 无网络，非铜 |
| 15 | SIGNAL | In1.Cu (GND) | L2，电气地 |
| 16 | SIGNAL | In2.Cu (Power) | L3，5V 与 3V3 |
| 17 | SIGNAL | In3.Cu | L4 信号 |
| 18 | SIGNAL | In4.Cu (GND) | L5，电气地 |
| 361–365 | SUBSTRATE | Dielectric 1–5 | 介质层，不产生铜几何 |

所以物理铜层为 `{1,2,15,16,17,18}`，而不是取 layerId 区间或硬编码 `1..N`。17 条
`LAYER_PHYS` 记录给出 6 层铜 + 5 层介质的堆叠厚度信息；几何判定只消费
`layerType`，不把介质层当铜。

### 3.2 COMPONENT 变换

33 条 `COMPONENT`：29 个器件 + 4 个 M3 安装孔。它们全部为 `layerId=1`、`angle=0`，
文件中没有 `mirror` / `isMirror` 字段。当前 fixture 的 PAD 位置因此可直接用
`COMPONENT(x,y) + PAD.centerX/centerY` 得到；代码仍保留
`COMPONENT.angle` 的旋转通用实现，没有为了本 fixture 把旋转特判掉。

### 3.3 PAD 与 PAD_NET

`PAD_NET` 的 head 形如
`["PAD_NET", component_id, pad_number, pad_id]`，其中 pad_id 是**封装内局部 id**。
本文件 12 个不同的 FOOTPRINT 都可能从 `e1`、`e2` 起编脚号，因此按 `pad_id` 全局
建字典会互相覆盖。v1 的 8 个 PAD 正是这个问题：64 条 PAD_NET 对应的 64 个焊盘中，
全局字典只留下了 8 组位置。

v2 的对应关系：

1. `PAD` 记录归入当前 FOOTPRINT 文档（按文档 UUID 分桶），不再全局合并；
2. PCB 块 `ATTR` 的 `key="Footprint"`、`parentId=<component id>`、
   `value=<footprint uuid>` 把组件连到 FOOTPRINT 文档（本文件 33 条都有）；
3. 在该封装内按 PAD id 找图元；找不到时再按 pad number 回退。若存在多个
   同名 PAD id 的候选但没有 Footprint ATTR，则保持未知，不擅自合并。

实测 64 条 PAD_NET 全部成功解析。表面贴片/端子的 6 条 `PAD` 与通孔焊盘使用相同
的局部 pad id 命名空间，但各自位于不同 FOOTPRINT 文档，不会互相覆盖。

PAD 总述共 86 条：

- 80 条 `layerId=12`: 79 条 `plated=true` 的通孔焊盘 + 1 条 `plated=false`、
  3.2 mm 的非镀铜安装孔；
- 6 条 `layerId=1`: 表面贴片/端子焊盘；
- 形状 15 条 `RECT`，71 条 `ELLIPSE`（后者宽高均相等，全为圆形）。

22 条没有 `PAD_NET` 的 PAD 不进入网名判定。1 条 `plated=false` 的 3.2 mm 孔也
不生成铜包络。

### 3.4 POUR / POLY

4 条 `POUR` 均 `pourType=SOLID`：

| 图元 | net | layer | 几何 |
|---|---|---|---|
| `e33` | GND | 15（L2） | x/y 均 39.3701..3503.9389 |
| `e34` | GND | 18（L5） | 同上 |
| `e35` | 5V | 16（L3） | x 39.3701..2401.5761，y 全高 |
| `e36` | 3V3 | 16（L3） | x 2480.3163..3503.9389，y 全高 |

V3 的 `POUR.path` 使用“多边形列表”的嵌套写法；本文件每条只有一条闭合
外环，解析为无自交的四顶点矩形。5V 与 3V3 之间的 x 向间隙为
`2480.3163 - 2401.5761 = 78.74`（2 mm），`> 6.0`，原本不是短路；报出的
64 条不包含 5V–3V3 这一对。

12 条 `POLY` 分别为 11 条 FOOTPRINT 丝印/封装轮廓（layerId 3、netName 全空）
和 1 条 PCB OUTLINE（layerId 11、90×90 mm 板框）。本 fixture 没有“网络化的
简单多边形”。代码仍对 PCB 块中带 `netName` 且位于铜层的简单多边形保留支持；
丝印/板框因无网络（且本 fixture 中亦非铜）不参与判定。`FILL` 当前继续不当作
电镀铜区，理由与 v1 一致。

## 4. 判定规则

### 4.1 元素带层

`load_elements()` 返回的三个几何类都增加了 `layers: tuple[int, ...]` 字段：

- `Polygon` / `Circle` / `Segment` 均保留原始 `layer`（用于报告）；
- `layers` 是这个元素实际覆盖的**物理铜层集合**，经 LAYER 表确定；
- 同层判定改为 `_layers_compatible(a, b) = bool(a.layers & b.layers)`；旧字段
  `layer` 仍可单独构造、单独测试，未声明 `layers` 时回退为 `{layer}`。

约定的铜层来源：

- `LINE`：`layerId=1` → `{1}`；`layerId=15` → `{15}`；不是 12 的“内部索引”。
- `VIA`：当前源格式没有可靠的 blind/buried 层字段，按贯穿铜柱处理，其 `layers`
  为 PCB 块里的全部铜层。若以后语料带有层范围字段，再细化。
- `POUR` / 网络化 `POLY`：取 `layerId` 对应的铜层；`layerId` 不是铜层的记录
  不会进入几何判定。
- `PAD` 的 `layerId=12`（`MULTI`）且 `plated=true`：按多个层（本文件 `{1,2,15,16,17,18}`）处理；
  电镀孔的铜柱确实贯穿这些层，与只在 L1 的贴片不同。`plated=false` 的孔不产生铜。
- `PAD` 的 `layerId=1/2`：只在对应外层；因此 L1 贴片不会因为和 POUR 在 L3
  的 XY 投影相同就报 `FOREIGN_NET_SHORT`。

这一规则直接修正了“layerId=12 像 12 不是 15/16/18”的跳过：同层集合是
“非空交集”，不是“全等”。

### 4.2 距离与结果口径

`_distance()` 保留 v1 的无依赖几何原语：线段—线段、圆—圆、线段—圆、
点—线段、点—多边形、线段—多边形、多边形—多边形；多边形用点在多边形和
边交叉短路。POUR 外框无自交时，“多边形相交或包含”返回 0，不再额外做按边
距离逼近。这里没有引入 shapely；如果以后需要复杂布尔运算，再单独评估依赖
是否值得。

判定顺序：先 `net != net`，再 `_layers_compatible`，再算距离。只有
`d <= 1e-6` 记为 `FOREIGN_NET_SHORT`；正距离小于阈值记为
`SPACING_VIOLATION`；其余丢弃。64 条基线全部是“短路/接触”，不含小间距
误升级。

## 5. 六层基线结果

实际命令：

```bash
PYTHONPATH=src python3 -m geotruth.cli check3 \
  tests/fixtures/sixlayer/fixed-node-6l.epru
```

关键字段：

```json
{
  "elements": 68,
  "element_counts": {"PAD": 64, "POUR": 4},
  "min_spacing": 6.0,
  "findings": 64
}
```

| 指标 | 数值 |
|---|---:|
| 不带 PAD_NET 的 PAD | 22 条（不参与） |
| 有网络冲突的 PAD | 64 条 |
| `FOREIGN_NET_SHORT` | 64 条 |
| `SPACING_VIOLATION` | 0 条 |
| `PAD`–`PAD` | 0 条 |
| `POUR`–`POUR` | 0 条 |
| `LINE` / `VIA` | 0 条（本 fixture Stage 1 未布线） |

按不同 POUR 的分布（pair 级）：

- GND L2（`e33`）：21 条
- GND L5（`e34`）：21 条
- 5V L3（`e35`）：15 条
- 3V3 L3（`e36`）：7 条

其中按 `PAD id`、网络与圆心可区分的不同位置共 27 个，给出了 64 个 pair
命中。同一焊盘可能同时压在 GND 和 5V/3V3 表面，因此 pair 数会大于物理位置数；
这不是把同一 finding 重复扫描。

## 6. 归因与可疑点

逐条看，可以确认：

- 64 条均在 `POUR` 的多边形内部或与其边框相交，不是 `SPACING_VIOLATION`。
- `layer_b=12` 全部来自 PAD：它们被设为多层（plated 通孔）。没有任何一条 finding
  来自 `layer_a=16` 的 POUR 与 `layer` 只有 `1` 的贴片。
- 所有 pair 的 `{net_a, net_b}` 均不同。数据里的 `GND` 与 `GND`、`5V` 与 `5V`、
  `3V3` 与 `3V3` 的 POUR/PAD 组合没有出现在结果里。
- 数量从 v1 的 8 个 PAD 修正后为 64；这个数量与本次的 `PAD_NET` 记录数一致。
  因此报告里的元素计数不是把 8 当成已处理完毕。

关于“误报”应分两层：

1. **实现/解析误报：0 条可归因。** 64 条不是由 `layerId=12` 的字符串比较、
   `layerId=1` 的表面焊盘误投影、pad id 重名造成的，也不是把阈值设成 0 产生
   的。上述 PAD 数量、层集合和数值都有 fixture 记录支撑。
2. **语义层不确定性（单独登记）：** 文件中的 `POUR` 是“填充区边界”，
   没有 `POURED`（编辑器计算的最终填充结果）和 pad 保护环/keepout 记录。
   因此 64 条都是“原始几何上的硬交集”；如果目标 EDA 在填充时按 DRC
   自动从 POUR 中扣掉异网焊盘，最终成板可能并不是实心短路。这个 caveat
   **不允许**在几何检查里把 64 条悄悄丢掉，也不能因此把阈值调成能容忍它们。
   它应作为“需要在编辑器 DRC/铜皮回读中抽样复核的待确认项”保留；若后续
   获得 `POURED` 或可靠 clearance，则再把该类分流。

## 7. 逐条明细（64 条）

表中 A/B 沿用 finding 的 `detail` 顺序；`clearance` 为 0.000 表示已判为接触/
重叠，负值表示带交叠的完整轮廓；两者都只在 `d <= 1e-6` 时归为
`FOREIGN_NET_SHORT`。行按 B 焊盘位置排序。

| # | A：POUR (net, layer) | B：PAD (id, net, 圆心 x/y) | clearance |
|---:|---|---|---:|
| 1 | `e33` (GND, L15) | `e1` (`SPK_P`, 1524.804/314.961) | 0.000 |
| 2 | `e34` (GND, L18) | `e1` (`SPK_P`, 1524.804/314.961) | 0.000 |
| 3 | `e35` (5V, L16) | `e1` (`SPK_P`, 1524.804/314.961) | 0.000 |
| 4 | `e33` (GND, L15) | `e2` (`SPK_N`, 1624.804/314.961) | -35.433 |
| 5 | `e34` (GND, L18) | `e2` (`SPK_N`, 1624.804/314.961) | -35.433 |
| 6 | `e35` (5V, L16) | `e2` (`SPK_N`, 1624.804/314.961) | -35.433 |
| 7 | `e33` (GND, L15) | `e1` (`5V`, 1002.363/629.922) | 0.000 |
| 8 | `e34` (GND, L18) | `e1` (`5V`, 1002.363/629.922) | 0.000 |
| 9 | `e35` (5V, L16) | `e2` (`GND`, 1102.363/629.922) | -35.433 |
| 10 | `e33` (GND, L15) | `e3` (`GPIO16`, 1202.363/629.922) | -35.433 |
| 11 | `e34` (GND, L18) | `e3` (`GPIO16`, 1202.363/629.922) | -35.433 |
| 12 | `e35` (5V, L16) | `e3` (`GPIO16`, 1202.363/629.922) | -35.433 |
| 13 | `e33` (GND, L15) | `e1` (`5V`, 2527.167/629.922) | 0.000 |
| 14 | `e34` (GND, L18) | `e1` (`5V`, 2527.167/629.922) | 0.000 |
| 15 | `e36` (3V3, L16) | `e1` (`5V`, 2527.167/629.922) | 0.000 |
| 16 | `e36` (3V3, L16) | `e2` (`GND`, 2627.167/629.922) | -35.433 |
| 17 | `e33` (GND, L15) | `e3` (`GPIO2`, 2727.167/629.922) | -35.433 |
| 18 | `e34` (GND, L18) | `e3` (`GPIO2`, 2727.167/629.922) | -35.433 |
| 19 | `e36` (3V3, L16) | `e3` (`GPIO2`, 2727.167/629.922) | -35.433 |
| 20 | `e33` (GND, L15) | `e4` (`GPIO17`, 2827.167/629.922) | -35.433 |
| 21 | `e34` (GND, L18) | `e4` (`GPIO17`, 2827.167/629.922) | -35.433 |
| 22 | `e36` (3V3, L16) | `e4` (`GPIO17`, 2827.167/629.922) | -35.433 |
| 23 | `e33` (GND, L15) | `e1` (`GPIO6`, 240.551/1102.363) | 0.000 |
| 24 | `e34` (GND, L18) | `e1` (`GPIO6`, 240.551/1102.363) | 0.000 |
| 25 | `e35` (5V, L16) | `e1` (`GPIO6`, 240.551/1102.363) | 0.000 |
| 26 | `e33` (GND, L15) | `e2` (`GPIO14`, 340.551/1102.363) | -35.433 |
| 27 | `e34` (GND, L18) | `e2` (`GPIO14`, 340.551/1102.363) | -35.433 |
| 28 | `e35` (5V, L16) | `e2` (`GPIO14`, 340.551/1102.363) | -35.433 |
| 29 | `e33` (GND, L15) | `e3` (`GPIO13`, 440.551/1102.363) | -35.433 |
| 30 | `e34` (GND, L18) | `e3` (`GPIO13`, 440.551/1102.363) | -35.433 |
| 31 | `e35` (5V, L16) | `e3` (`GPIO13`, 440.551/1102.363) | -35.433 |
| 32 | `e33` (GND, L15) | `e4` (`GPIO21`, 540.552/1102.363) | -35.433 |
| 33 | `e34` (GND, L18) | `e4` (`GPIO21`, 540.552/1102.363) | -35.433 |
| 34 | `e35` (5V, L16) | `e4` (`GPIO21`, 540.552/1102.363) | -35.433 |
| 35 | `e33` (GND, L15) | `e5` (`GPIO15`, 640.552/1102.363) | -35.433 |
| 36 | `e34` (GND, L18) | `e5` (`GPIO15`, 640.552/1102.363) | -35.433 |
| 37 | `e35` (5V, L16) | `e5` (`GPIO15`, 640.552/1102.363) | -35.433 |
| 38 | `e33` (GND, L15) | `e6` (`GPIO18`, 740.552/1102.363) | -35.433 |
| 39 | `e34` (GND, L18) | `e6` (`GPIO18`, 740.552/1102.363) | -35.433 |
| 40 | `e35` (5V, L16) | `e6` (`GPIO18`, 740.552/1102.363) | -35.433 |
| 41 | `e35` (5V, L16) | `e7` (`GND`, 840.552/1102.363) | -35.433 |
| 42 | `e33` (GND, L15) | `e8` (`5V`, 940.552/1102.363) | -35.433 |
| 43 | `e34` (GND, L18) | `e8` (`5V`, 940.552/1102.363) | -35.433 |
| 44 | `e33` (GND, L15) | `e1` (`5V`, 393.701/2047.245) | 0.000 |
| 45 | `e34` (GND, L18) | `e1` (`5V`, 393.701/2047.245) | 0.000 |
| 46 | `e33` (GND, L15) | `e2` (`GPIO11`, 472.441/2047.245) | -29.528 |
| 47 | `e34` (GND, L18) | `e2` (`GPIO11`, 472.441/2047.245) | -29.528 |
| 48 | `e35` (5V, L16) | `e2` (`GPIO11`, 472.441/2047.245) | -29.528 |
| 49 | `e33` (GND, L15) | `e3` (`GPIO12`, 551.181/2047.245) | -29.528 |
| 50 | `e34` (GND, L18) | `e3` (`GPIO12`, 551.181/2047.245) | -29.528 |
| 51 | `e35` (5V, L16) | `e3` (`GPIO12`, 551.181/2047.245) | -29.528 |
| 52 | `e35` (5V, L16) | `e4` (`GND`, 629.922/2047.245) | -29.528 |
| 53 | `e33` (GND, L15) | `e1` (`3V3`, 2724.017/2440.946) | 0.000 |
| 54 | `e34` (GND, L18) | `e1` (`3V3`, 2724.017/2440.946) | 0.000 |
| 55 | `e36` (3V3, L16) | `e2` (`GND`, 2824.017/2440.946) | -35.433 |
| 56 | `e33` (GND, L15) | `e3` (`SDA`, 2924.017/2440.946) | -35.433 |
| 57 | `e34` (GND, L18) | `e3` (`SDA`, 2924.017/2440.946) | -35.433 |
| 58 | `e36` (3V3, L16) | `e3` (`SDA`, 2924.017/2440.946) | -35.433 |
| 59 | `e33` (GND, L15) | `e4` (`SCL`, 3024.017/2440.946) | -35.433 |
| 60 | `e34` (GND, L18) | `e4` (`SCL`, 3024.017/2440.946) | -35.433 |
| 61 | `e36` (3V3, L16) | `e4` (`SCL`, 3024.017/2440.946) | -35.433 |
| 62 | `e33` (GND, L15) | `e1` (`5V`, 451.181/3188.978) | 0.000 |
| 63 | `e34` (GND, L18) | `e1` (`5V`, 451.181/3188.978) | 0.000 |
| 64 | `e35` (5V, L16) | `e2` (`GND`, 651.182/3188.978) | -49.213 |


## 7.1 汇总说明

表中的 64 行不是 64 个不同焊盘。按 `PAD id`、网络和圆心合并后，本 fixture
一共出现 27 个不同位置；部分位置同时位于两条 GND POUR 的包络内（L2 与 L5），
所以同一 PAD 有 2 条；位于 5V/3V3 与 GND 的位置有 3 条。例如 `SPK_P` 焊盘
同时报告 GND L2、GND L5 和 5V L3 三条。保留 pair 结果是为了让每一次“一个
POUR 与一个 PAD 的交集”都能单独追溯。

## 8. 回归测试

当前仓库测试清单（本环境没有 pytest；使用纯 Python runner 逐项调用）：

| 测试文件 | 数量 |
|---|---:|
| `tests/test_demo_fixture.py` | 2 |
| `tests/test_check1.py` | 4 |
| `tests/test_check2.py` | 9 |
| `tests/test_check3.py` | 7 |
| `tests/test_check4.py` | 5 |
| `tests/test_golden.py` | 4 |
| `tests/test_sixlayer_v2.py` | 4 |

v1 Demo fixture 的 golden 断言全部保持：`elements=12`、
`element_counts={"LINE": 7, "VIA": 1, "PAD": 4}`、默认零 finding；
`--min-spacing 10` 时仍只报 1 条 9.569 mil 的 `SPACING_VIOLATION`。新文件没有
进入 `test_golden.py` 的计数断言，因此没有放宽旧基线。

新增六层测试检查：

1. `PAD` 64 / `POUR` 4 的元素总数与 22 个已用网络；
2. 全层 PAD 的 `layers` 均为 `{1,2,15,16,17,18}`，表层 PAD 仅 `{1}`；
3. 表层 PAD 与 L3 POUR 不参与同层判定，全层 PAD 与 L3 POUR 参与；
4. 64 条 finding 都是异网 `POUR`/PAD 交叠，且没有表面 PAD 与内层 POUR 的混入；
5. 5V/3V3 两块 POUR 的几何距离为 78.74，仍大于默认 6.0。

## 9. 未覆盖与限制

- 本文件没有 `LINE` / `VIA`；同层走线间距仍由 v1 Demo fixture 覆盖。
- ARC / CARC 仍不做折线近似；FILL 继续不当作等价铜区。
- PAD 孔洞仍按 v1 的保守外轮廓处理；ELLIPSE 已按正圆处理；NGON / POLY 异形
  焊盘若在后续语料出现需要单独建模，当前不猜形状。
- POUR 的孔洞/异网落岛尚未建模；本 fixture 的 4 块 POUR 均为单规矩形，
  因此本基线不受影响。
- “同层”是二维几何判定：同层 PAD/POUR 相交即短路；本检查不判断电气连接
  拓扑、同网贯通或完整 DRC 规则库。

## 10. 复现

```bash
PYTHONPATH=src python3 -m geotruth.cli check3 \
  tests/fixtures/sixlayer/fixed-node-6l.epru --min-spacing 6
```

## 11. 提交

已按任务要求配置本地提交身份 `user.name=caiminqian`、
`user.email=caiminqian@gmail.com`，并在上述验证完成后创建本地提交；可用 `git log -1 --format='%h %s'` 查看最终
提交号。该提交只含本次检查③ v2 文件，未执行 push。
