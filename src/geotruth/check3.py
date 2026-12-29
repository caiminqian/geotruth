"""检查③ v2：PCB 编辑器源文件的异网几何间距与短路扫描（直解路）。

对一份 .epcb2 / .epru 的 PCB 文档做坐标级几何扫描。把不带板框、丝印等
非网络图形的铜图元还原成线段、圆（过孔）或多边形（焊盘 / 铺铜），逐对
计算最小间距，并给出两种发现：

- ``FOREIGN_NET_SHORT``：异网元素实际接触或重叠（铜包络间距 <= 0）；
- ``SPACING_VIOLATION``：异网间距 > 0 但小于给定的最小间距阈值。

LINE 走线的间距一律按铜包络计算：两个 LINE 相对时为中心线距离减去
两个 ``LINE.width / 2``，LINE 与圆/多边形相对时为中心线到铜包络的
距离再减去 ``LINE.width / 2``。``width`` 缺失或为 0 的源记录仍按零
宽度处理，不臆造铜皮。阈值本身没有任何调整。

同网元素永远不报。只有同一个物理铜层才进行间距比较；带 ``layerId`` 为
12（MULTI）且 ``plated=True`` 的通孔 / 多层焊盘除外，它是贯穿铜柱，按覆盖
的全部铜层参与判定，不会因为“12 不等于 15 / 16 / 18”而被错误跳过。

默认阈值 ``DEFAULT_MIN_SPACING = 6.0`` mil，取嘉立创 EDA 常规板的细线最小
间距量级（约 0.15 mm）；它是工艺通用值，不是任何一块板的 DRC 规则现算值。
调用方可用 ``min_spacing`` / ``--min-spacing`` 覆盖。

## POUR 的语义（v2.1）

``FOREIGN_NET_SHORT`` 描述的是**实体铜包络**的交集；一条 ``POUR`` 记录只声明
intended copper area，并不是编辑器算完覆盖后的最终铜皮。源记录实测没有
``clearance`` / ``antipad`` / ``spoke`` / ``thermal`` 字段，也没有
``POURED`` 结果层。若该平面几何包络完全包住另一网络的 PAD/VIA，真实 EDA 在铺铜
时有可能按间距规则先挖出 keepout，再填充；这种“声明意图”占位不能靠只看一条
POUR 多边形就断言最终有金属短路。

因此 v2.1 对**完全位于 POUR 包络内、且外包络到 POUR 外边框至少保留
``pour_clearance`` mil 余量**的 PAD / VIA 重叠，降为 WARN，并在
``detail`` 标注 ``pour-clearance-assumed``；LINE 走线的铜包络同样适用
（扣掉 ``LINE.width / 2`` 后再比较）。这里的 ``LINE.width / 2`` 只计算
anti-pad 留白，不会与成对判定的铜包络距离重复扣除：前者判“是否还能在
POUR 内挖出完整 keepout”，后者判“铜皮是否已经碰到 POUR 外框或对方
铜”，是两条独立的几何条件。对于只有中心线落在 POUR 内的 LINE，其几何
距离本身已为 0；扣半宽不会把同一个 LINE 再扣第二次，只会把负值保留为
重叠口径。
``pour_clearance`` 是默认 ``6.0`` mil、可用 ``--pour-clearance``
覆盖的假设参数；它不是几何判定阈值，也不改变 ``min_spacing``。同网元素
仍在成对循环前直接跳过。

## 余断层（HARD8）

``check_spacing`` 在默认情况下沿用 ``scan_elements`` 的几何判定，然后调用
``annotate_dispositions`` 队 findings 附带证据字段。``CopperIslandIndex``
用几何连接重建铜岛，只统计岛上声明的 net 标签数量：``multi_label_island``
表示“同一块铜上存在多个声明网络”，不是“这两个接触可合并”，因此该字段
永不改变 HARD。它不能豁免 ``min_spacing``，也不能把接触改判为同网。

``pour_outline_unresolved`` 标记 POUR 与 PAD/VIA/LINE 的零距离接触中，
``_pour_containment_margin()`` 返回 ``None`` 的情况：外包络没有完整落在
POUR 多边形内，或恰好碰到边界。该字段同样不是 WARN 判定；唯一允许的
POUR HARD→WARN 仍是既有的“完整包络 + keepout 余量 ≥ ``pour_clearance``”，
并带 ``pour-clearance-assumed`` 标签。``tag`` 字段继续只服务这个既有规则；
多标签 / 外框未解析的证据放在 ``evidence_tags`` 与 ``disposition``，避免
把两个不同概念混进同一个标识。

``ARC`` / ``CARC`` 段按“起点 + 有符号转角 + 端点”还原成采样折线
（逆时针为正），因此含圆角的 POUR/FILL 不会在首个圆弧处被截断。

## 语料与记录盘点（2026-12-12 实测）

### 五份 fixture 与本文件的范围

v1 的 `tests/fixtures/pcb_wired/PCB2.epcb2` 仍是逐条证据；本文件新增
`tests/fixtures/sixlayer/fixed-node-6l.epru` 作为六层验收语料。后者与生成器的
`~/workspace/xiangshu/fixed-node-pcb/gen_eda.py` 输出逐字节一致，640 行、
184,609 字节，SHA-256
`b62f80f4dbf9d3dee3e87ebe55f9a7adff9de29112e442a22251e589c25c74d8`。

### 文档切片

640 行按 ``DOCHEAD.docType`` 分成四类：

- 12 个 ``FOOTPRINT`` 块（397 行）：封装定义；镶脚几何在这里；
- 1 个 ``PCB`` 块（237 行）：网络、元件实例、``PAD_NET``、铺铜与板框；
- 1 个 ``BOARD`` 块（3 行）与 1 个 ``CONFIG`` 块（3 行）：非几何配置；
- 首尾 ``DOCHEAD`` 行把块围起来。

几何记录总数：``PAD`` 86、``POLY`` 12、``ATTR`` 90、``LAYER`` 251、
``PAD_NET`` 64、``COMPONENT`` 33、``POUR`` 4、``NET`` 25；另有 ``META``、
``CANVAS``、``META_MODIFY``、``LAYER_PHYS``、``ACTIVE_LAYER``、``UNIVERSAL``
等非几何记录（``geotruth scan`` 的完整分类计数见 `CHECK3_V2_REPORT.md`）。
不要把 12 个 FOOTPRINT 块里的 ``LAYER`` / ``CANVAS`` 重复记录当成 12 套
物理层。

### 层表与 layerId 映射

PCB 块 23 条 ``LAYER`` 记录（逐条实测）：

| layerId | layerType | layerName | 几何用途 |
|---:|---|---|---|
| 1 | TOP | Top Layer | L1 外层铜 |
| 2 | BOTTOM | Bottom Layer | L6 外层铜 |
| 3 / 4 | TOP_SILK / BOT_SILK | 丝印 | 非铜、无网络；不参与电气判定 |
| 5 / 6 | TOP_SOLDER_MASK / BOT_SOLDER_MASK | 阻焊 | 非铜、无网络 |
| 7 / 8 | TOP_PASTE_MASK / BOT_PASTE_MASK | 台浆 | 非铜、无网络 |
| 9 / 10 | TOP_ASSEMBLY / BOT_ASSEMBLY | 预装 | 非铜、无网络 |
| 11 | OUTLINE | Board Outline | 板框几何；本板唯一 `POLY`，`netName` 为空 |
| 12 | MULTI | Multi-Layer | 焊盘可用的“多层”选择位，**不是**一层物理铜；不是 copper layer |
| 13 / 14 | DOCUMENT / MECHANICAL | 文档 / 机械 | 非铜、无网络 |
| 15 | SIGNAL | In1.Cu (GND) | 内层 L2（电气地） |
| 16 | SIGNAL | In2.Cu (Power) | 内层 L3（5V / 3V3） |
| 17 | SIGNAL | In3.Cu | 内层 L4（信号） |
| 18 | SIGNAL | In4.Cu (GND) | 内层 L5（电气地） |
| 361–365 | SUBSTRATE | Dielectric 1–5 | 介质层；不产生铜几何 |

因此物理铜层集合由 LAYER 表推导为 {1, 2, 15, 16, 17, 18}，而不是使用层号
区间或硬编码 1..N。代码只读 PCB 块的 LAYER；FOOTPRINT 块里同样出现的 23 条
LAYER 表只定义封装内图层，不能作为电路层证据。

同一 PCB 块另有 17 条 ``LAYER_PHYS`` 记录，给出 6 层铜 + 5 层介质的堆叠
（1 / 15 / 16 / 17 / 18 / 2，以及 361–365）、厚度特征只用于解释材质堆叠；
几何判定只使用 LAYER 的铜层类型，不把 LAYER_PHYS 当作形状输入。

### 元件位置与变换

33 条 ``COMPONENT`` 记录：29 个器件 + 4 个 M3 安装孔。所有 33 条的
``layerId=1``、``angle=0``；没有 mirror / rotation 字段，也没有任何非零
旋转。这意味着本 fixture 的元件矩阵是恒等变换；本代码仍按
``absolute = COMPONENT(x,y) + R(angle)·local_pad_offset`` 实现，后续语料
带旋转时不会退化。壁纸/组件外框不参与判定。

### PAD 与 PAD_NET 关联（与 v1 的环-板设计不同）

64 条 ``PAD_NET``（head 形如
``["PAD_NET", 元件id, 网络编号, PAD图元id]``）全部有非空 ``padNet``；
涉及 22 个不同网络名。22 条 PAD 没有 ``PAD_NET``，不能被默认接成任何
网络；按“未分配网络”处理，不参与异网判定（其中包括未绑网的开发板 / 扩展器的
功能引脚和 4 个非镀铜安装孔）。PAD_NET 的第四段是**封装内部 PAD id**，不是全球唯一图元 id；例如
12 个封装中很多都使用 ``e1`` / ``e2`` … 作为第一个焊脚。因此 v1 按
``pad_id`` 全局建表的做法会把多个封装的焊盘互相覆盖，六层文件因此只留下
8 个几何元素。v2 改为按 FOOTPRINT 文档 UUID 分桶；组件到封装的链接来自
PCB 块 ATTR（``key="Footprint"``、``parentId=组件id``、值是封装文档 UUID，
本文件 33 条都存在），再用 ``PAD_NET`` 的 PAD id（或 pad number）在该封装
内回查。若后来的源文件没有 Footprint ATTR，仍保留“该 PAD id 全局唯一”
的兼容回退；否则宁可不猜，也不把 A 器件的焊盘算到 B 器件。

``PAD`` 共 86 条：

- 80 条 ``layerId=12``：79 条 ``plated=True`` 的通孔焊盘 + 1 条
  ``plated=False`` 的 3.2 mm 安装孔；
- 6 条 ``layerId=1``：贴片 / 端子表面的矩形 `RECT` 焊盘；
- 形状：15 条 `RECT`，71 条 `ELLIPSE`；其中 71 条椭圆均为宽≈高（圆形）。

本检查只把分配了网络、且具有电镀铜的焊盘纳入几何元素；未配网 PAD 保留在
结构盘点中但不参与判定，非电镀安装孔不生成铜画。79 条通孔 PAD 的
`defaultPad` 均为圆形或矩形外轮廓；孔洞仍按 v1 的保守口径**不从外轮廓中
挖掉**，因此真实孔壁附近的距离偏保守。这里不扩展到异形/多角焊盘：没有
证据证明它们在本 fixture 中出现，也不把未知形状猜成矩形。

### POUR / POLY 几何与网络

4 条 `POUR`（全部真实电镀实心平面，`pourType` 为 SOLID）：

| 记录 | netName | layerId | 外框 |
|---|---|---|---|
| e33 | GND | 15 (L2) | 39.3701 .. 3503.9389 mil，即 1 .. 89 mm |
| e34 | GND | 18 (L5) | 39.3701 .. 3503.9389 mil |
| e35 | 5V | 16 (L3) | x 39.3701 .. 2401.5761（1 .. 61 mm） |
| e36 | 3V3 | 16 (L3) | x 2480.3163 .. 3503.9389（63 .. 89 mm） |

路径均为一个闭合 `L` 多边形（V3 的 `POUR.path` 是“多边形列表”的嵌套格式，
本 fixture 每条只有一条单环壳体），所以可以无损取外环。两个不同网络的
POUR 同层：5V / 3V3 之间是 2 mm = 78.74 mil 的实际间隙；不同层的 GND
L2/L5 不是同层判定对象。POUR 参与同一套 `FOREIGN_NET_SHORT` /
`SPACING_VIOLATION` 判定；同网的 POUR-焊盘 / POUR-POUR 组合直接跳过。
   带网络名且落在真实铜层的 `FILL`（本 fixture 无）同样按 Polygon
   参与；无网络名的 `FILL` 不入判定，因为无法确定网络归属。

实测 POUR body 的键只有 ``partitionId``、``groupId``、``netName``、
 ``layerId``、``width``、``name``、``order``、``path``、
 ``pourType {pourType: SOLID, fineness: 8}``、``keepIsland``、``locked``、
 ``zIndex``；不存在 ``clearance`` / ``antipad`` / ``spoke`` / ``thermal``，
 也没有 ``POURED`` 结果层。``width`` 是勾边宽度而非开槽。

### POUR 避让语义的 LINE / VIA / PAD 形状差异

``POUR`` 只声明铺铜意图，不是编辑器 DRC/翻空之后的最终铜皮。对一个
**完全落在 POUR 外包络内**的异网元素，如果从元素铜包络到 POUR 边框
仍留有不少于 ``pour_clearance``（默认 6.0 mil）的余量，就能在 POUR
声明范围内完整挖出 anti-pad，因此只记录为 ``WARN`` +
``pour-clearance-assumed``，不把“铺铜意图”误写成最终铜皮接触。判定用的
包络与元素形状有关：

- PAD：圆形焊盘取圆半径；矩形焊盘取旋转后四顶点构成的凸多边形；
- VIA/圆形过孔：取 ``viaDiameter / 2``；``VIA`` 记录本身没有 ``layerId``
  （``layer_a`` 为 ``null``），但 ``layers`` 已列出全部铜层；
- LINE 走线：取线段到 POUR 边框的最短距离减去 ``LINE.width / 2``；
  宽度缺失或为 0 时仍按零宽度中心线处理，而不是猜测铜皮。``LINE.width``
  来自源记录，单位 mil，也是后续报告的铜宽证据。

完全落入但剩余余量小于 keepout、POUR 边界切穿元素/部分落入、LINE
沿 POUR 边界或越过边界、以及不同网络 POUR 之间的直接相交仍保持
``HARD``。VIA 与 PAD 的判断复用同一套包络逻辑；新旧 fixture 的
PAD-only 数字不因 LINE/VIA 分支而改变。

12 条 `POLY`：11 条在 FOOTPRINT 块、`layerId=3`（TOP_SILK）、`netName`
全空，是封装轮廓 / 丝印；1 条在 PCB 块、`layerId=11`（OUTLINE），是 90×90mm
板框。因此本 fixture 没有“网络化的简单多边形”可参与异网几何；模具里出现
的 `POLY` 不能仅因名字就当铜。这里仍保留对 PCB 块中“带网名、图层是铜层”
的简单多边形的支持，以免以后语料扩大时静默退化；丝印/贴盘/板框因无网且
（本语料）非铜层被排除。FOOTPRINT 块中的 `POLY` / `FILL` 只有在同时
提供可用网络与真实铜层时才参与；本 fixture 中无。

### POUR / 方向与可比较性

- 5V 与 3V3 同在 L3，矩形外框相距 2mm；不构成接触。它们都与某些不同网络的
  通孔焊盘发生几何重叠（见下节的基线说明），这是本 fixture 在布局阶段的真实
  几何关系，不是检查代码把层号取错的产物；报告会逐条列出。
- 5V / 3V3 平面与 GND 焊盘的关系：通孔焊盘因贯穿，物理上也出现在 L3；
  若 PAD 的 NET 不同，矩形/圆形外轮廓落在平面内即报
  `FOREIGN_NET_SHORT`。若把所有 `layerId=12` 盲目比作“层号 12”，
  该类对就在前一版被跳过；二者取舍见 `CHECK3_V2_REPORT.md` 的“成本与
  假设”一节。
- 两块 GND POUR（L2 / L5）覆盖全板内区；任何不同网络的通孔焊盘在这些
   层上的铜圈都与之同域。v2 的几何发现仍保留 64 条 ``FOREIGN_NET_SHORT``；
   它们是“原始 POUR 包络与异网焊盘包络相交”的几何事实，不是对编辑器最终
   铜皮已短路的断言。完整闭合的 PAD 的发现降为 WARN，并带
   ``pour-clearance-assumed``；该标签值得在编辑器 DRC/铜皮回读里抽查，不能
   把零告警写成已验证的干净铜皮。
- LINE 走线若完整落在 POUR 内、且线宽扣除后仍保留至少 keepout 的余量，
   同样可按 anti-pad 临时解释并降为 WARN；POUR 边缘切穿或剩余余量不足
   仍按 HARD 处理。VIA 与 PAD 的余量口径相同。
- `POUR` 的线宽字段（0.2）是勾边宽度而非电镀开槽；本检查用其中孔/多边形
  包络计算，不把描边向外扩，避免虚增铜。
- 平铺区域中的孔、异网落岛、有效铜清除（`island` / clearance）目前没有在
  path 中显式表达，或后续 source 会单独记录；本语料没有这类结构，因此
  多边形外轮廓可当作完整铜区。后续出现孔洞时，直接用外环会偏保守并可能
  报假阳性；必须按“外轮廓包含孔洞”另行建模，而不是本次把外框缩小。
- 目前仍与 v1 一致：FX / REGION / 无网络名的 FILL 不作为等价铜区；
  `NGON`/`POLY`-形焊盘未专门建模。不把这些“未知”伪装成零风险。带网络
  名且位于真实铜层的 FILL 已按闭合多边形参与；绘图样式不决定电气语义，
  网络名和铜层才是判别依据。`ARC` / `CARC` 的圆弧段按“起点 + 角度 +
  端点”方式采样成折线（逆时针为正），线宽不参与该近似。

### 距离与复杂度

距离计算沿用 v1 的无依赖实现：线段-线段、圆-圆、圆-线段、圆/线段-
多边形、多边形-多边形（含边相交、点在多边形内）；使用“点到线段最短
距离”及奇偶规则。LINE 的原始记录是中心线，判定间距时把 ``LINE.width``
作为铜包络的一半：LINE–LINE 相减两侧半宽，LINE–VIA/PAD/PLANE 相减
该 LINE 的半宽。半宽为 0 或源文件缺少宽度时仍按零宽度中心线处理，
不臆造铜皮。本 fixture 约 68 个几何元素（64 个有网焊盘 + 4 个 POUR），
成对约 2,300 次；没有增加 shapely 这类可选依赖。

对真实板的 ``scan_elements`` 采用粗筛双通道：先用包围盒长宽切分
``max(1, threshold)`` 的网格单元（长薄走线按实际占用单元落桶，不把所有
长线路都当“大元”；大面积多边形单独放进大元素列表），再对“包围盒
外扩阈值后相交”的候选做精确距离计算。候选表只做候选，绝不直接给
判定；大元素逐一比对与精确几何的最终结论保持不变。
"""


from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .check1 import Finding
from .parse import iter_records

EPS = 1e-6
# mil，嘉立创 EDA 常规两层板细线最小间距量级（约 0.15 mm）；可经参数覆盖
DEFAULT_MIN_SPACING = 6.0
# mil，POUR 与异网 PAD/VIA/LINE 被假定为 EDA 翻空/antipad 时要求的 keepout 宽度
DEFAULT_POUR_CLEARANCE = 6.0
_TOUCH_EPS = 1e-6

Point = tuple[float, float]


def _point_polygon_boundary_distance(point: Point,
                                     poly: Sequence[Point]) -> float:
    """Return the shortest distance from an interior point to a polygon edge."""
    return min(_point_segment_closest(point, a, b)[1]
               for a, b in zip(poly, poly[1:] + poly[:1]))


def _annulus_sample_inside(center, mid, boundary_distance,
                           point_inside) -> float:
    """环带 72 点取样在铜区计数（Round UI/UJ/UK）。

    边界点计半、过半（>36）判包住。短路优化
    （Round UL，UK 交叉残留）：计数只增不减，
    已过半或剩余点全内亦不过半时提前结束，
    过半决策与全量取样一致；弧采样边界凹舌
    形态下逐点边界距是主要成本。

    返回值口径（Round UM，UL 交叉残留）：短路
    时返回的是已取样部分计数、非全量 72 点计
    数——调用方只许以 ``> 36`` 判过半，不得把
    返回值当全量在铜区点数/比例引用。

    近半加密（Round UN）：椭圆洞环舌形旋转
    45° 时环带真铜占比约 50.5% 过半，72 点
    取样相位却恰得 36.0 判未包住，margin 随
    旋转在负值/None 间跳变。计数落近半带
    [30, 36] 时以 720 点错相位加密复核，加密
    过半返 36.5（只承载过半决策）；恰半形态
    加密仍恰半、不过半口径不变。计数 >36 已
    确定过半不加密，远离半数不加密保性能。
    """
    inside = 0.0
    for step in range(72):
        sample = (
            center[0] + mid * math.cos(step * math.pi / 36.0),
            center[1] + mid * math.sin(step * math.pi / 36.0))
        if boundary_distance(sample) <= _TOUCH_EPS:
            inside += 0.5
        elif point_inside(sample):
            inside += 1.0
        if inside > 36 or inside + (71 - step) <= 36:
            break
    if 30.0 <= inside <= 36.0:
        refined = 0.0
        for step in range(720):
            angle = (step + 0.5) * math.pi / 360.0
            sample = (
                center[0] + mid * math.cos(angle),
                center[1] + mid * math.sin(angle))
            if boundary_distance(sample) <= _TOUCH_EPS:
                refined += 0.5
            elif point_inside(sample):
                refined += 1.0
            if refined > 360 or refined + (719 - step) <= 360:
                break
        if refined > 360:
            return 36.5
    return inside


def _pour_containment_margin(element, pour) -> float | None:
    """Return the edge-to-pour-boundary margin when ``element`` is enclosed.

    ``None`` means the foreign element is not wholly inside ``pour`` (its
    boundary intersects the pour envelope or lies outside).  For a circle the
    margin is the shortest center-to-edge distance minus the radius; for a
    convex pad polygon it is the shortest pad-vertex-to-pour-edge distance.
    The latter is exact for the rectangles used here; for a general non-convex
    foreign polygon it still gives a conservative lower-bound-style margin.
    """
    # 洞环（Round TT）：余量到最近铜边（外环或洞环）
    # 计；整元素落洞内不在铜区、margin 为 None。
    holes = getattr(pour, "holes", ()) or ()

    def boundary_distance(point: Point) -> float:
        return min(
            _point_polygon_boundary_distance(point, ring)
            for ring in (pour.points, *holes))

    if isinstance(element, Circle):
        hole_radius = getattr(element, "hole_radius", 0.0) or 0.0
        if 0 < hole_radius < element.radius:
            # 环形圆 margin（Round UC）：此前按圆心到
            # 铜边距减外半径——pour 洞环落钻孔内时
            # 圆心在洞内 margin 恒 None、舌形铜边伸
            # 入孔内同样假 HARD，anti-pad 实际只需
            # 铜环到铜边净距够 keepout。现逐铜边段
            # 按段到圆心距离区间计净距：段全在孔内
            # 取内边距、全在外取外边距、穿铜环取负
            # 值（量级同 UB 口径只判符号）；铜环整
            # 体在铜区内（净距为正时铜环连通、取样
            # 点代表）才有 margin。
            center = element.center
            mid = (hole_radius + element.radius) / 2.0
            clearance = None
            for ring in (pour.points, *holes):
                for a, b in zip(ring, ring[1:] + ring[:1]):
                    dmin = _point_segment_closest(
                        center, a, b)[1]
                    dmax = max(_dist(a, center),
                               _dist(b, center))
                    if dmax < hole_radius:
                        value = hole_radius - dmax
                    elif dmin > element.radius:
                        value = dmin - element.radius
                    else:
                        lo = max(dmin, hole_radius)
                        hi = min(dmax, element.radius)
                        nearest_mid = min(max(mid, lo), hi)
                        value = -min(
                            nearest_mid - hole_radius,
                            element.radius - nearest_mid)
                    clearance = value if clearance is None \
                        else min(clearance, value)
            # 凹多边形舌形归因（Round UG）：此前取样
            # 点在铜外、圆心落舌形铜内且净距为负时
            # 仍返负 margin——环形圆大部在 pour 外
            # 却被归因「包住但余量不足」，与多边形/
            # 普通圆未包住返 None 口径不一致。
            # 环带多点取样（Round UI）：单取样点
            # (+mid,0) 使同一几何旋转后 margin 在
            # 负值/None 间跳变——小洞环恰盖住取样
            # 点时整环大部在铜内仍判未包住，洞环
            # 舌形自右侧伸入同理。现环带 72 点取样，
            # 过半在铜区才判包住返净距（净距为正
            # 时铜环连通、取样全同侧，口径不变；
            # 舌形自外伸入时环带大部在铜外仍返
            # None 维持 HARD）。
            # 边界取样点计半（Round UJ）：恰半环在
            # 铜内时边界点按全内计使对齐形态
            # 37/72 判包住、旋转 2.5° 同几何
            # 36/72 判未包住，margin 随旋转跳变。
            # 边界点计 0.5 后恰半环恒 36 不过半，
            # 过半/未过半两形态旋转一致。
            # clearance>0 精确单点判定（Round UP）：
            # 全部铜边段或全在钻孔内或全在外半径
            # 外，环带中圆不与铜边相交，连通的中
            # 圆或整圈在铜区或整圈在铜外——72 点
            # 取样与单点同决策。椭圆外框采样环可
            # 达 8192 点，逐点全边扫描是主要成本；
            # clearance<=0（边穿环带/相切）维持
            # 72 点+近半加密口径不变。
            if clearance is not None and clearance > 0:
                sample = (center[0] + mid, center[1])
                if _point_in_polygon_region(
                        sample, pour.points, holes):
                    return clearance
                return None
            inside = _annulus_sample_inside(
                center, mid, boundary_distance,
                lambda sample: _point_in_polygon_region(
                    sample, pour.points, holes))
            if inside > 36:
                return clearance
            return None
        if hole_radius >= element.radius and hole_radius > 0:
            return None
        if not _point_in_polygon_region(
                element.center, pour.points, holes):
            return None
        return boundary_distance(element.center) - element.radius
    if isinstance(element, Segment):
        if not _point_in_polygon_region(
                element.a, pour.points, holes) or \
                not _point_in_polygon_region(
                    element.b, pour.points, holes):
            return None
        boundary = min(
            _segment_segment_distance(element.a, element.b, a, b)
            for ring in (pour.points, *holes)
            for a, b in zip(ring, ring[1:] + ring[:1]))
        if boundary <= _TOUCH_EPS:
            return None
        # The line's copper envelope, not its centreline, is what must keep
        # the anti-pad inside the declared plane.
        return boundary - max(0.0, float(element.width)) / 2.0
    if isinstance(element, Polygon):
        if all(_point_in_polygon_region(p, pour.points, holes)
               for p in element.points):
            # 多环/凹口归因（Round TY）：此前只取顶点
            # 到铜边距离——元素边跨凹口/洞环、或整
            # 洞环被元素包住时顶点余量仍大，假降
            # WARN。现铜边顶点严格落元素内即未完整
            # 包住（None），余量按元素边到铜边段距
            # 计（边跨界段距为 0、维持 HARD）。
            if any(
                    _point_in_polygon_region(
                        vertex, element.points,
                        getattr(element, "holes", ()) or ())
                    and _point_polygon_boundary_distance(
                        vertex, element.points) > _TOUCH_EPS
                    for ring in (pour.points, *holes)
                    for vertex in ring):
                return None
            # 元素洞环边同入段距（Round TZ）：异网
            # 多边形带洞（环形焊盘）时此前只算外环
            # 边到铜边距离——pour 洞环落元素洞内且
            # 与元素洞边仅 2 mil 时 margin 误报
            # 42 mil 假降 WARN，anti-pad 实际挖不
            # 出。铜皮边界含洞环，段距取全部环。
            element_holes = getattr(element, "holes", ()) or ()
            return min(
                _segment_segment_distance(a, b, c, d)
                for ring in (pour.points, *holes)
                for element_ring in (
                        element.points, *element_holes)
                for a, b in zip(
                    element_ring,
                    element_ring[1:] + element_ring[:1])
                for c, d in zip(ring, ring[1:] + ring[:1]))
    return None


@dataclass
class PourFinding(Finding):
    """Finding with an explicit grading level.

    ``HARD`` is a defect assertion; ``WARN`` is a cue for manual review, not a
    silence.  The default keeps ordinary geometry findings conservative.
    """

    level: str = "HARD"

    @property
    def severity(self) -> str:
        """Alias for callers that use the check①/② vocabulary."""
        return self.level


# --------------------------------------------------------------------------
# Copper-island evidence used by the disposition layer
# --------------------------------------------------------------------------


def _net_identity(net: object) -> str:
    """声明网名的同一性口径：strip + casefold（Round TM）。

    此前同网豁免用精确字符串相等：GND 与 gnd / " GND" 两
    元素接触假报 FOREIGN_NET_SHORT，与 check1 标号分组、
    check2 网对账的 casefold 口径分裂。显示名仍用原样，
    只在同一性判定处归一。
    """
    return net.strip().casefold() if isinstance(net, str) else ""


class CopperIslandIndex:
    """Union-find index of geometrically connected copper elements.

    The index deliberately does not identify nets.  It records only the
    physical island an element belongs to and, separately, how many distinct
    declared net strings that island carries.  Two elements in one island can
    be a genuine short or a legal multi-net pour; the index is evidence about
    the copper, not permission to merge the two labels.
    """

    __slots__ = ("_parent", "_sizes", "_labels")

    def __init__(self, elements: Sequence) -> None:
        count = len(elements)
        parent = list(range(count))
        rank = [0] * count

        def find(item: int) -> int:
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item

        def union(a: int, b: int) -> None:
            root_a = find(a)
            root_b = find(b)
            if root_a == root_b:
                return
            if rank[root_a] < rank[root_b]:
                root_a, root_b = root_b, root_a
            parent[root_b] = root_a
            if rank[root_a] == rank[root_b]:
                rank[root_a] += 1

        candidate_indices = _candidate_indices(elements, _TOUCH_EPS)
        boxes = [_element_bbox(element) for element in elements]
        for i, neighbours in enumerate(candidate_indices):
            for j in neighbours:
                if j <= i:
                    continue
                if not _layers_compatible(elements[i], elements[j]):
                    continue
                if _bbox_gap(boxes[i], boxes[j]) > _TOUCH_EPS:
                    continue
                if _distance(elements[i], elements[j]) <= _TOUCH_EPS:
                    union(i, j)

        labels: dict[int, set[str]] = {}
        sizes: dict[int, int] = {}
        for i, element in enumerate(elements):
            root = find(i)
            # 标签计数与同网豁免同口径（Round TM）：GND/gnd/
            # " GND" 是同一声明网的变体，不计多标签。
            labels.setdefault(root, set()).add(
                _net_identity(element.net))
            sizes[root] = sizes.get(root, 0) + 1

        self._parent = parent
        self._labels = {root: frozenset(values) for root, values in labels.items()}
        self._sizes = sizes

    def root(self, item: int) -> int:
        parent = self._parent
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def labels(self, item: int) -> frozenset[str]:
        return self._labels.get(self.root(item), frozenset())

    def label_count(self, item: int) -> int:
        return len(self.labels(item))

    def size(self, item: int) -> int:
        return self._sizes.get(self.root(item), 0)

    def co_island(self, first: int, second: int) -> bool:
        return self.root(first) == self.root(second)


def _element_index(elements: Sequence) -> dict[tuple[str, str, str], list[tuple[Point, int]]]:
    """Index elements by the finding fields resolved from the same source."""
    index: dict[tuple[str, str, str], list[tuple[Point, int]]] = defaultdict(list)
    for i, element in enumerate(elements):
        index[(element.kind, element.primitive_id, element.net)].append(
            (_anchor(element), i))
    return index


def _resolve_indexed_element(index, kind: str, primitive_id: str,
                             net: str, center: Sequence[float]) -> int | None:
    candidates = index.get((str(kind), str(primitive_id), str(net)), [])
    if not candidates:
        return None
    target = (float(center[0]), float(center[1]))
    best = None
    best_distance = float("inf")
    for candidate_center, candidate_index in candidates:
        distance = _dist(candidate_center, target)
        if distance < best_distance:
            best_distance = distance
            best = candidate_index
    # Finding centers are rounded to three decimals; accept that rounding and
    # only a tiny neighbourhood of duplicate ids.
    return best if best is not None and best_distance <= 0.01 else None


# --------------------------------------------------------------------------
# Disposition layer
# --------------------------------------------------------------------------

# Stable disposition vocabulary.  These labels are evidence classes; they are
# not additional finding levels and never change ``finding.level`` here.
DISPOSITION_FOREIGN_NET_HARD = "foreign_net_hard"
DISPOSITION_MULTI_LABEL_REVIEW = "multi_label_island_review"
DISPOSITION_POUR_OUTLINE_REVIEW = "pour_outline_unresolved_review"
DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW = (
    "multi_label_island__pour_outline_review")
DISPOSITION_POUR_ASSUMED_WARN = "pour_clearance_assumed_warn"

_EVIDENCE_MULTI_LABEL = "multi_label_copper_island"
_EVIDENCE_POUR_OUTLINE = "pour_outline_unresolved"


def _finding_island_evidence(detail: dict, island_index: CopperIslandIndex,
                             index: dict) -> tuple[bool, int | None, int | None]:
    """Return ``(co_island, island_label_count, island_size)`` for a pair."""
    first = _resolve_indexed_element(
        index, detail.get("kind_a"), detail.get("primitive_id_a"),
        detail.get("net_a"), detail.get("center_a"))
    second = _resolve_indexed_element(
        index, detail.get("kind_b"), detail.get("primitive_id_b"),
        detail.get("net_b"), detail.get("center_b"))
    if first is None or second is None:
        return False, None, None
    same = island_index.co_island(first, second)
    if not same:
        return False, None, None
    return True, island_index.label_count(first), island_index.size(first)


def annotate_dispositions(findings: Sequence, elements: Sequence,
                          island_index: CopperIslandIndex | None = None
                          ) -> list:
    """Attach HARD7-style evidence tags and predicates to findings.

    For every finding the detail gains ``co_island`` / ``island_n_labels`` /
    ``island_size``, ``multi_label_island``, ``pour_outline_unresolved`` and
    ``evidence_tags``.  ``disposition`` names the review class, while
    ``disposition_predicate`` carries the exact record fields that produced it.
    This layer is deliberately annotation-only: a multi-label island is not
    same-net proof, a POUR outline that does not enclose the foreign geometry
    is not an anti-pad proof, and neither kind of evidence may loosen
    ``min_spacing`` or ``pour_clearance``.  The only HARD -> WARN transition is
    the existing full-enclosure keepout test performed by ``scan_elements``.
    """
    if not findings:
        return list(findings)
    if island_index is None:
        island_index = CopperIslandIndex(elements)
    index = _element_index(elements)

    for finding in findings:
        detail = finding.detail
        co_island, island_labels, island_size = _finding_island_evidence(
            detail, island_index, index)
        multi_label = bool(co_island and island_labels is not None
                           and island_labels >= 2)

        if detail.get("kind_a") == "POUR":
            foreign_kind = str(detail.get("kind_b") or "")
        elif detail.get("kind_b") == "POUR":
            foreign_kind = str(detail.get("kind_a") or "")
        else:
            foreign_kind = str(detail.get("foreign_kind") or "")
        has_pour = ("kind_a" in detail and detail.get("kind_a") == "POUR") or (
            "kind_b" in detail and detail.get("kind_b") == "POUR")
        margin = detail.get("containment_margin")
        # ``containment_margin`` is only computed for a zero-distance
        # POUR / PAD / VIA / LINE pair.  A None there means the foreign
        # envelope is not wholly inside this POUR outline (it crosses the
        # boundary, lies outside, or touches it); it is not an anti-pad
        # measurement.
        pour_unresolved = bool(
            has_pour and margin is None
            and _float(detail.get("clearance", 0.0)) <= _TOUCH_EPS
            and foreign_kind in ("PAD", "VIA", "LINE"))
        evidence_tags = []
        if multi_label:
            evidence_tags.append(_EVIDENCE_MULTI_LABEL)
        if pour_unresolved:
            evidence_tags.append(_EVIDENCE_POUR_OUTLINE)
        detail["co_island"] = co_island
        detail["island_n_labels"] = island_labels if co_island else None
        detail["island_size"] = island_size if co_island else None
        detail["multi_label_island"] = multi_label
        detail["pour_outline_unresolved"] = pour_unresolved
        detail["evidence_tags"] = evidence_tags

        level_before = detail.get("level_before", finding.level)
        threshold_used = detail.get("threshold")
        keepout = detail.get("pour_clearance")
        predicate = {
            "island_connected": co_island,
            "island_distinct_labels": island_labels if co_island else None,
            "island_size": island_size if co_island else None,
            "contains_pour": has_pour,
            "pour_id": detail.get("pour_id"),
            "foreign_kind": foreign_kind,
            "foreign_fully_inside_pour": (margin is not None),
            "containment_margin": margin,
            "pour_keepout": keepout,
            "spacing_threshold": threshold_used,
        }

        if (finding.level == "WARN"
                and detail.get("tag") == "pour-clearance-assumed"):
            # This is the pre-existing anti-pad assumption, not a new HARD8
            # downgrade.  Record the predicate it consumed so the report can
            # distinguish it from a silent label flattening.
            disposition = DISPOSITION_POUR_ASSUMED_WARN
            rule = "POUR_FULL_ENCLOSURE_AND_KEEPOUT"
            predicate["keepout_satisfied"] = bool(
                margin is not None and margin + _TOUCH_EPS >= (keepout or 0.0))
        elif multi_label and pour_unresolved:
            disposition = DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW
            rule = "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE"
        elif multi_label:
            disposition = DISPOSITION_MULTI_LABEL_REVIEW
            rule = "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET"
        elif pour_unresolved:
            disposition = DISPOSITION_POUR_OUTLINE_REVIEW
            rule = "POUR_OUTLINE_NOT_FULLY_ENCLOSED"
        else:
            disposition = DISPOSITION_FOREIGN_NET_HARD
            rule = "FOREIGN_NET_GEOMETRIC_CONTACT_OR_SPACING"

        detail["disposition"] = disposition
        detail["disposition_tag"] = disposition
        detail["disposition_rule"] = rule
        detail["disposition_predicate"] = predicate
        detail["disposition_changed"] = bool(level_before != finding.level)
        detail["level_after"] = finding.level

    return list(findings)


def summarize_dispositions(findings: Sequence) -> dict[str, object]:
    """Return tag/disposition totals used by report tables.

    ``raw_hard`` is the HARD count taken from the geometry-level scan (the
    value ``detail["level"]`` records); ``dispositioned_hard`` is the HARD
    count after the disposition annotations.  They are equal for the
    evidence-only tags in this module.  A non-zero *new* downgrade would be
    visible as ``dispositioned_hard < raw_hard`` and is intentionally not
    produced: a multi-label island or a POUR outline that does not enclose
    the foreign geometry is not the same-net/anti-pad proof that a WARN
    downgrade would require.
    """
    levels = defaultdict(int)
    dispositions = defaultdict(int)
    detail_keys = ("co_island", "multi_label_island",
                   "pour_outline_unresolved")
    tagged = {key: 0 for key in detail_keys}
    raw_hard = 0
    dispositioned_hard = 0
    downgraded = 0
    for finding in findings:
        detail = finding.detail or {}
        raw_level = detail.get("level", finding.level)
        if raw_level == "HARD":
            raw_hard += 1
        levels[finding.level] += 1
        if finding.level == "HARD":
            dispositioned_hard += 1
        value = detail.get("disposition")
        if value:
            dispositions[value] += 1
        for key in detail_keys:
            if detail.get(key):
                tagged[key] += 1
    if dispositioned_hard <= raw_hard:
        downgraded = raw_hard - dispositioned_hard
    return {
        "findings": len(findings),
        "levels": dict(levels),
        "raw_hard": raw_hard,
        "dispositioned_hard": dispositioned_hard,
        "hard_downgrades": downgraded,
        "dispositions": dict(dispositions),
        "evidence_tags": tagged,
    }


SPACING_BAND_LOW_MIL = 4.0
SPACING_BAND_HIGH_MIL = 6.0


def summarize_spacing_bands(findings: Sequence) -> dict[str, int]:
    """Return foreign-net clearance counts in the 4 mil / 6 mil report bands.

    These counters are a descriptive layer over the ``foreign_net_hard``
    disposition; they do not change ``DEFAULT_MIN_SPACING`` or any verdict.
    Multi-label-island and POUR findings are different evidence classes and
    are deliberately excluded: folding them into a "foreign" distribution
    would conflate unrelated classifications.  A zero-clearance contact is
    counted once as ``foreign_short`` and never enters a positive-distance
    band, so the six keys are additive over that disposition.

    The boundaries are reporting cut points, not tuning knobs.  A clearance
    strictly below 4 mil is ``lt_4_mil``; 4.0 through 6.0 inclusive is
    ``4_to_6_mil``; a value strictly above 6 mil is ``over_6_mil`` (which
    requires a caller to raise ``min_spacing`` above the default).  Values
    stored at exactly 6.0 because of a three-decimal rounding are also in the
    design-rule band, matching the corpus table in the spacing-tier report.
    """
    summary = {
        "foreign_total": 0,
        "foreign_short": 0,
        "lt_4_mil": 0,
        "4_to_6_mil": 0,
        "over_6_mil": 0,
    }
    for finding in findings:
        detail = finding.detail or {}
        if detail.get("disposition") != DISPOSITION_FOREIGN_NET_HARD:
            continue
        summary["foreign_total"] += 1
        clearance = _float(detail.get("clearance"))
        if clearance <= _TOUCH_EPS:
            summary["foreign_short"] += 1
        elif clearance < SPACING_BAND_LOW_MIL:
            summary["lt_4_mil"] += 1
        elif clearance <= SPACING_BAND_HIGH_MIL:
            summary["4_to_6_mil"] += 1
        else:
            summary["over_6_mil"] += 1
    return summary


def _lt4_element_key(detail: dict, side: str) -> tuple:
    center = detail.get(f"center_{side}")
    center_key = (tuple(center) if isinstance(center, (list, tuple))
                  else ())
    return (str(detail.get(f"kind_{side}") or ""),
            str(detail.get(f"primitive_id_{side}") or ""),
            str(detail.get(f"net_{side}") or ""), center_key)


def _lt4_geometry_key(detail: dict, clearance: float) -> tuple:
    sides = []
    for side in ("a", "b"):
        center = detail.get(f"center_{side}")
        center_key = (tuple(center) if isinstance(center, (list, tuple))
                      else ())
        sides.append((str(detail.get(f"kind_{side}") or ""),
                      str(detail.get(f"net_{side}") or ""), center_key,
                      repr(detail.get(f"layer_{side}")), clearance))
    return tuple(sorted(sides))


def _lt4_duplicate_sources(geometry_groups: dict) -> dict[str, int]:
    """Split duplicate-excess findings by source, per geometry group.

    Within one geometry identity (see :func:`_lt4_geometry_key`) the
    representative is the most frequent ordered variant -- ordered
    per-side ``(kind, net, center, layer)`` plus ordered
    ``primitive_id`` pair, ties broken by ``repr`` -- so the split is
    input-order independent.  Every finding beyond that one
    representative is classified against it: ``mirrored`` when the
    a/b side order is swapped (or the same two ids sit on opposite
    sides), else ``duplicate_source`` when the ordered primitive-id
    pair repeats exactly, else ``coincident_id`` when a distinct
    primitive id carries identical geometry.  Mirrored outranks
    coincident when both hold.  Counts sum to the duplicate excess;
    zero categories are omitted.
    """
    sources: dict[str, int] = {}
    for details in geometry_groups.values():
        if len(details) < 2:
            continue
        variants = []
        for detail in details:
            ordered_geometry = tuple(
                (str(detail.get(f"kind_{side}") or ""),
                 str(detail.get(f"net_{side}") or ""),
                 tuple(detail[f"center_{side}"])
                 if isinstance(detail.get(f"center_{side}"),
                               (list, tuple)) else (),
                 repr(detail.get(f"layer_{side}")))
                for side in ("a", "b"))
            ordered_ids = (str(detail.get("primitive_id_a") or ""),
                           str(detail.get("primitive_id_b") or ""))
            variants.append((ordered_geometry, ordered_ids))
        counts: dict[tuple, int] = {}
        for variant in variants:
            counts[variant] = counts.get(variant, 0) + 1
        representative = min(counts, key=lambda v: (-counts[v], repr(v)))
        rep_geometry, rep_ids = representative
        skipped_representative = False
        for variant in variants:
            if variant == representative and not skipped_representative:
                skipped_representative = True
                continue
            ordered_geometry, ordered_ids = variant
            if (ordered_geometry != rep_geometry
                    or (ordered_ids != rep_ids
                        and sorted(ordered_ids) == sorted(rep_ids))):
                source = "mirrored"
            elif ordered_ids == rep_ids:
                source = "duplicate_source"
            else:
                source = "coincident_id"
            sources[source] = sources.get(source, 0) + 1
    return dict(sorted(sources.items()))


def foreign_lt4_cluster_ledger(findings: Sequence) -> list[dict]:
    """Rank connected clusters of ``lt_4_mil`` foreign-net findings.

    Selection is exactly the ``lt_4_mil`` band of
    :func:`summarize_spacing_bands`: ``foreign_net_hard`` disposition with
    ``_TOUCH_EPS < clearance < 4.0`` mil (zero-clearance shorts stay in
    ``foreign_short`` and never cluster here).  Two selected findings join
    one cluster when they share an element identity
    ``(kind, primitive_id, net, center)`` on either side; clusters are the
    connected components of that sharing graph, so a single hub element
    fanning out against many partners is one ledger row, not many.  This
    is the same key the 2026-12-20 corpus ledger
    (``reports/foreign-lt4-20261220.json``) used: applied per board to its
    250 saved findings it reproduces 125 clusters / 56 multi-finding /
    69 isolated / 355 distinct elements exactly.

    Each row also carries ``distinct_geometry`` (distinct geometric
    pairs, ignoring ``primitive_id``: sorted per-side ``(kind, net,
    center, layer, clearance)``, as in the corpus ledger) and
    ``hub_verdict``, by this precedence, matching the saved clusters'
    ``verdict`` names: one finding is ``ISOLATED_PAIR``; else
    ``distinct_geometry < findings`` is ``DUPLICATE_GEOMETRY`` (duplicate
    emission outranks hub shape); else exactly one element occurring on
    at least two finding sides (a hub) is ``SINGLE_HUB_FANOUT``; else
    ``MULTI_HUB_CLUSTER``.  Applied per board to the saved 250 this
    reproduces their split exactly: 69 / 11 / 38 / 7, with
    ``distinct_geometry`` summing to 224.

    Rows whose findings overstate geometry additionally carry
    ``duplicate_excess`` (``findings - distinct_geometry``, the saved
    clusters' field name) and ``duplicate_sources``, the excess split
    into ``duplicate_source`` / ``coincident_id`` / ``mirrored`` (see
    :func:`_lt4_duplicate_sources`); both keys are absent when the
    excess is zero, so non-duplicate rows are unchanged.  On the saved
    250 the excess is 26 = 15 duplicate-source + 11 coincident-id,
    mirrored 0.  This is disclosure, not dedup: the geometry identity
    excludes level, finding kind, and primitive size/shape, and
    coincident ids are distinct primitives, so collapsing findings on
    it could drop a HARD or a primitive and would rewrite counts,
    ranking, and ``hub_verdict``; no finding is removed here.

    Descriptive only: no finding, level, or verdict changes.  Rows rank by
    finding count descending, then clearance minimum, kind-pair counts,
    net list, and smallest element key, so ordering is deterministic and
    independent of input order.  Each row also carries two 1-based ranks
    so duplicate-inflated clusters cannot silently outrank genuinely
    larger ones: ``findings_rank`` is the row's position in that order,
    and ``distinct_geometry_rank`` is its position under distinct
    geometry descending (finding count descending, then the same
    clearance / kind-pair / net / element-key tiebreaks).  A cluster
    whose ``distinct_geometry_rank`` is worse than its ``findings_rank``
    owes its place to duplicate geometry, not to more distinct pairs.
    """
    selected = []
    for finding in findings:
        detail = finding.detail or {}
        if detail.get("disposition") != DISPOSITION_FOREIGN_NET_HARD:
            continue
        clearance = _float(detail.get("clearance"))
        if _TOUCH_EPS < clearance < SPACING_BAND_LOW_MIL:
            selected.append((detail, clearance))
    parent = list(range(len(selected)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner: dict[tuple, int] = {}
    for i, (detail, _clearance) in enumerate(selected):
        for side in ("a", "b"):
            key = _lt4_element_key(detail, side)
            if key in owner:
                root_i, root_owner = find(i), find(owner[key])
                if root_i != root_owner:
                    parent[root_i] = root_owner
            else:
                owner[key] = i
    groups: dict[int, list[int]] = {}
    for i in range(len(selected)):
        groups.setdefault(find(i), []).append(i)
    rows = []
    for members in groups.values():
        kind_pairs: dict[str, int] = {}
        nets: set[str] = set()
        elements: set[tuple] = set()
        element_sides: dict[tuple, int] = {}
        geometry_groups: dict[tuple, list[dict]] = {}
        clearances = []
        for i in members:
            detail, clearance = selected[i]
            clearances.append(clearance)
            geometry_groups.setdefault(
                _lt4_geometry_key(detail, clearance), []).append(detail)
            pair = "-".join(sorted(
                (str(detail.get("kind_a") or ""),
                 str(detail.get("kind_b") or ""))))
            kind_pairs[pair] = kind_pairs.get(pair, 0) + 1
            for side in ("a", "b"):
                key = _lt4_element_key(detail, side)
                elements.add(key)
                element_sides[key] = element_sides.get(key, 0) + 1
                nets.add(str(detail.get(f"net_{side}") or ""))
        hubs = sum(1 for count in element_sides.values() if count >= 2)
        if len(members) == 1:
            hub_verdict = "ISOLATED_PAIR"
        elif len(geometry_groups) < len(members):
            hub_verdict = "DUPLICATE_GEOMETRY"
        elif hubs == 1:
            hub_verdict = "SINGLE_HUB_FANOUT"
        else:
            hub_verdict = "MULTI_HUB_CLUSTER"
        row = {
            "findings": len(members),
            "distinct_elements": len(elements),
            "distinct_geometry": len(geometry_groups),
            "hub_verdict": hub_verdict,
            "kind_pairs": dict(sorted(kind_pairs.items())),
            "nets": sorted(nets),
            "clearance_min": min(clearances),
            "clearance_max": max(clearances),
        }
        duplicate_excess = len(members) - len(geometry_groups)
        if duplicate_excess:
            row["duplicate_excess"] = duplicate_excess
            row["duplicate_sources"] = _lt4_duplicate_sources(
                geometry_groups)
        row["_tiebreak"] = repr(min(elements))
        rows.append(row)
    rows.sort(key=lambda row: (-row["findings"], row["clearance_min"],
                               tuple(row["kind_pairs"].items()),
                               tuple(row["nets"]), row["_tiebreak"]))
    for rank, row in enumerate(rows, 1):
        row["findings_rank"] = rank
    by_geometry = sorted(
        rows, key=lambda row: (-row["distinct_geometry"], -row["findings"],
                               row["clearance_min"],
                               tuple(row["kind_pairs"].items()),
                               tuple(row["nets"]), row["_tiebreak"]))
    for rank, row in enumerate(by_geometry, 1):
        row["distinct_geometry_rank"] = rank
    for row in rows:
        del row["_tiebreak"]
    return rows


def disclose_foreign_lt4_clusters(result: dict, findings: Sequence) -> dict:
    """Add ``foreign_lt4_clusters`` to ``result`` only when nonzero.

    Zero ``lt_4_mil`` findings leave the result dict untouched, so the
    serialized zero-case schema stays byte-identical to before the ledger
    existed (same dynamic-key pattern as the malformed-transform counts).
    """
    ledger = foreign_lt4_cluster_ledger(findings)
    if ledger:
        result["foreign_lt4_clusters"] = ledger
    return result


# --------------------------------------------------------------------------
# 几何原语
# --------------------------------------------------------------------------

def _dist(p: Point, q: Point) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _point_on_segment(p: Point, a: Point, b: Point) -> bool:
    if abs(_cross(a, b, p)) > EPS:
        return False
    return (min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS
            and min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS)


def _segments_touch(a: Point, b: Point, c: Point, d: Point) -> bool:
    """两线段相交、端点落在对方线上或共线重叠。"""
    if _point_on_segment(a, c, d) or _point_on_segment(b, c, d):
        return True
    if _point_on_segment(c, a, b) or _point_on_segment(d, a, b):
        return True
    d1, d2 = _cross(c, d, a), _cross(c, d, b)
    d3, d4 = _cross(a, b, c), _cross(a, b, d)
    return ((d1 > EPS) != (d2 > EPS)) and ((d3 > EPS) != (d4 > EPS))


def _rings_properly_cross(ring_a: Sequence[Point],
                          ring_b: Sequence[Point]) -> bool:
    """两环边是否严格交叉（Round TW）。

    相交（非嵌套）多环的包含深度分类不可靠：部
    分重叠的第二环既非洞亦非岛，分类按并集铜
    处理（口径不变），但此前零披露。严格交叉只
    认边内点相交——共享边/共顶点/顶点落边（岛
    环贴外环、keyhole 桥）不计，嵌套环不计。
    边以均匀网格哈希候选，大弧采样环不退化为
    O(n·m) 全对扫描。
    """
    def edges(ring):
        return [(ring[i], ring[(i + 1) % len(ring)])
                for i in range(len(ring))]

    edges_a, edges_b = edges(ring_a), edges(ring_b)
    if not edges_a or not edges_b:
        return False
    min_x = min(min(a[0], b[0]) for a, b in edges_b)
    max_x = max(max(a[0], b[0]) for a, b in edges_b)
    min_y = min(min(a[1], b[1]) for a, b in edges_b)
    max_y = max(max(a[1], b[1]) for a, b in edges_b)
    cell = max(max_x - min_x, max_y - min_y, 1e-9) / 64.0
    grid: dict[tuple[int, int], list[int]] = {}
    big: list[int] = []
    for index, (a, b) in enumerate(edges_b):
        x0 = int((min(a[0], b[0]) - min_x) // cell)
        x1 = int((max(a[0], b[0]) - min_x) // cell)
        y0 = int((min(a[1], b[1]) - min_y) // cell)
        y1 = int((max(a[1], b[1]) - min_y) // cell)
        if (x1 - x0 + 1) * (y1 - y0 + 1) > 4096:
            big.append(index)
            continue
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                grid.setdefault((gx, gy), []).append(index)

    def strictly_cross(a, b, c, d) -> bool:
        d1, d2 = _cross(c, d, a), _cross(c, d, b)
        d3, d4 = _cross(a, b, c), _cross(a, b, d)
        return (((d1 > EPS) != (d2 > EPS))
                and abs(d1) > EPS and abs(d2) > EPS
                and ((d3 > EPS) != (d4 > EPS))
                and abs(d3) > EPS and abs(d4) > EPS)

    for a, b in edges_a:
        if (max(a[0], b[0]) < min_x or min(a[0], b[0]) > max_x
                or max(a[1], b[1]) < min_y
                or min(a[1], b[1]) > max_y):
            continue
        x0 = int((min(a[0], b[0]) - min_x) // cell)
        x1 = int((max(a[0], b[0]) - min_x) // cell)
        y0 = int((min(a[1], b[1]) - min_y) // cell)
        y1 = int((max(a[1], b[1]) - min_y) // cell)
        candidates = set(big)
        if (x1 - x0 + 1) * (y1 - y0 + 1) <= 4096:
            for gx in range(x0, x1 + 1):
                for gy in range(y0, y1 + 1):
                    candidates.update(grid.get((gx, gy), ()))
        else:
            candidates.update(range(len(edges_b)))
        for index in candidates:
            c, d = edges_b[index]
            if strictly_cross(a, b, c, d):
                return True
    return False


def _point_segment_closest(p: Point, a: Point, b: Point) -> tuple[Point, float]:
    """点到线段的最近点与距离（含退化线段）。"""
    vx, vy = b[0] - a[0], b[1] - a[1]
    denom = vx * vx + vy * vy
    if denom <= EPS:
        return a, _dist(p, a)
    t = ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / denom
    t = max(0.0, min(1.0, t))
    q = (a[0] + t * vx, a[1] + t * vy)
    return q, _dist(p, q)


def _segment_segment_distance(a: Point, b: Point, c: Point, d: Point) -> float:
    """两条线段（不含端点所属概念）的无符号最小距离。接触/相交记 0。"""
    if _segments_touch(a, b, c, d):
        return 0.0
    return min(
        _point_segment_closest(a, c, d)[1],
        _point_segment_closest(b, c, d)[1],
        _point_segment_closest(c, a, b)[1],
        _point_segment_closest(d, a, b)[1],
    )


def _point_in_polygon(p: Point, poly: Sequence[Point]) -> bool:
    """奇偶规则；边界点视为内部。"""
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if _point_on_segment(p, a, b):
            return True
    inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            x_int = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if p[0] < x_int:
                inside = not inside
    return inside


def _ring_contains_all(ring: Sequence[Point],
                       other: Sequence[Point]) -> bool:
    """环全部顶点在另一环内（含边界，Round TV）。

    与逐点 ``_point_in_polygon`` 语义逐字一致（边
    界视为内部、奇偶规则），但弧线 POLY path 采样
    环可达 8192 点，逐点全边扫描是 O(n·m)——大弧
    洞环分类实测秒级、封顶形态十秒级。现先以包
    围盒预筛（环包围盒不落入对方包围盒即不可能
    全内），再按边 y 区间扫掠：每点只查 y 区间覆
    盖该点的边（边界判定与射线穿越的候选边必在
    其中），弧采样短边使候选集恒小。KiCad filled
    多环分类同用。
    """
    if not ring or not other:
        return False
    ring_xs = [point[0] for point in ring]
    ring_ys = [point[1] for point in ring]
    other_xs = [point[0] for point in other]
    other_ys = [point[1] for point in other]
    if (min(ring_xs) < min(other_xs) - EPS
            or max(ring_xs) > max(other_xs) + EPS
            or min(ring_ys) < min(other_ys) - EPS
            or max(ring_ys) > max(other_ys) + EPS):
        return False
    edges = [
        (a, b, min(a[1], b[1]), max(a[1], b[1]))
        for a, b in zip(other, other[1:] + other[:1])
    ]
    edges.sort(key=lambda edge: edge[2])
    active: list[tuple[Point, Point, float, float]] = []
    edge_index = 0
    for point in sorted(ring, key=lambda item: item[1]):
        while edge_index < len(edges) and \
                edges[edge_index][2] <= point[1] + EPS:
            active.append(edges[edge_index])
            edge_index += 1
        active = [edge for edge in active
                  if edge[3] >= point[1] - EPS]
        inside = False
        for a, b, _miny, _maxy in active:
            if _point_on_segment(point, a, b):
                inside = True
                break
            if (a[1] > point[1]) != (b[1] > point[1]):
                x_int = a[0] + (point[1] - a[1]) * \
                    (b[0] - a[0]) / (b[1] - a[1])
                if point[0] < x_int:
                    inside = not inside
        if not inside:
            return False
    return True


def _point_in_polygon_region(
        p: Point, poly: Sequence[Point],
        holes: Sequence[Sequence[Point]] = ()) -> bool:
    """点在多边形铜区内（Round TT）：外环内且不在
    任一洞环严格内部；洞环边界是铜边、视为铜区。
    此前多环 path 只取首环、洞环整段丢弃，落洞内
    的异网焊盘被当落 POUR 实心假报。"""
    if not _point_in_polygon(p, poly):
        return False
    for hole in holes:
        if _point_in_polygon(p, hole) and not any(
                _point_on_segment(p, a, b)
                for a, b in zip(hole, hole[1:] + hole[:1])):
            return False
    return True


def _ring_edges(poly: Sequence[Point],
                holes: Sequence[Sequence[Point]] = ()):
    for ring in (poly, *holes):
        yield from zip(ring, ring[1:] + ring[:1])


def _segment_polygon_distance(
        a: Point, b: Point, poly: Sequence[Point],
        holes: Sequence[Sequence[Point]] = ()) -> float:
    """线段到多边形铜区（外环减洞环）的最小距离；
    相交/落入铜区返回 0，整段在洞内按到洞边距。"""
    if _point_in_polygon_region(a, poly, holes) or \
            _point_in_polygon_region(b, poly, holes):
        return 0.0
    best = float("inf")
    for p, q in _ring_edges(poly, holes):
        d = _segment_segment_distance(a, b, p, q)
        if d <= _TOUCH_EPS:
            return 0.0
        if d < best:
            best = d
    return best


def _polygon_polygon_distance(
        poly_a: Sequence[Point], poly_b: Sequence[Point],
        holes_a: Sequence[Sequence[Point]] = (),
        holes_b: Sequence[Sequence[Point]] = ()) -> float:
    """两个多边形铜区（各减洞环）的无符号最小距离；
    交叉/包含返回 0，整块落对方洞内按到洞边距。"""
    # 边相交（外环与洞环边皆铜边）
    for a, b in _ring_edges(poly_a, holes_a):
        for c, d in _ring_edges(poly_b, holes_b):
            if _segments_touch(a, b, c, d):
                return 0.0
    # 任意顶点落入对方铜区（含整块包含）
    if any(_point_in_polygon_region(p, poly_b, holes_b)
           for p in poly_a):
        return 0.0
    if any(_point_in_polygon_region(p, poly_a, holes_a)
           for p in poly_b):
        return 0.0
    best = float("inf")
    for a, b in _ring_edges(poly_a, holes_a):
        for c, d in _ring_edges(poly_b, holes_b):
            best = min(best, _segment_segment_distance(a, b, c, d))
    return best


def _segment_circle_distance(a: Point, b: Point, center: Point,
                            radius: float) -> float:
    """线段到圆（过孔埋铜圈）的净间距：到线段距离减半径；穿过圆心内部则为负。"""
    _, d = _point_segment_closest(center, a, b)
    return d - radius


def _segment_circle_annulus_gap(a: Point, b: Point, center: Point,
                                radius: float, hole_radius: float = 0.0) -> float:
    """线段到电镀钻孔 PAD 铜环的间距。

    ``hole_radius`` 为 0 时退回普通圆盘的有符号距离。存在孔洞时，线段
    完全落在孔内（两端都在内径以内）不接触铜，其间距取到铜环内边的距离；
    只要线段的任何一段落在铜环内即返回 0，不能因为中心距很小而误报短路。
    """
    if hole_radius <= _TOUCH_EPS:
        # 保持实心圆盘原有的有符号距离口径（负值表示线段穿过圆盘）。
        return _segment_circle_distance(a, b, center, radius)
    gap = _point_segment_closest(center, a, b)[1]
    if gap >= radius - _TOUCH_EPS:
        return max(0.0, gap - radius)
    da = _dist(a, center)
    db = _dist(b, center)
    if (da <= hole_radius + _TOUCH_EPS
            and db <= hole_radius + _TOUCH_EPS):
        # 圆盘凸性保证整条线段都在孔洞内；孔内没有铜。
        return max(0.0, hole_radius - max(da, db))
    return 0.0


def _circle_circle_distance(c1: Point, r1: float,
                            c2: Point, r2: float) -> float:
    return _dist(c1, c2) - r1 - r2


def _circle_circle_annulus_gap(c1: Point, r1: float, h1: float,
                               c2: Point, r2: float,
                               h2: float) -> float:
    """两圆/铜环有符号间距（Round UA）。

    此前圆-圆距离忽略 ``hole_radius``：异网小圆整
    个落在环形焊盘钻孔内（与铜环内边相距 15 mil）
    仍按实心圆盘判 -35 假报 FOREIGN_NET_SHORT，
    与线段/多边形对铜环的既有口径分裂。分离只有
    三种形态——外部分离、一方整体落入另一方孔
    内、反之——有符号间距取三项最大值：任一分离
    成立时该项为正且即真实间隙，其余为负；铜区
    重叠时三项皆非正。两实心圆退化为原口径。
    负值量级口径（Round UB，UA 交叉残留）：负值
    是三分离项的最大者，只判符号（接触/重叠），
    量级不是重叠深度、跨形态不可比——如异网圆
    恰切铜环内外边（径向 20–30 全占）负值为
    -10 而非 0。finding clearance 负值同此口径，
    不作深度归因。
    """
    d = _dist(c1, c2)
    return max(d - r1 - r2, h1 - d - r2, h2 - d - r1)


def _polygon_circle_distance(
        poly: Sequence[Point], center: Point,
        radius: float,
        holes: Sequence[Sequence[Point]] = ()) -> float:
    if not poly:
        # 空多边形无铜：与 _segment_polygon_distance 的 inf
        # 口径一致，此前 min() 空序列裸崩（Round TI）。
        return float("inf")
    if _point_in_polygon_region(center, poly, holes):
        return -radius
    best = min(_point_segment_closest(center, a, b)[1]
               for a, b in _ring_edges(poly, holes))
    return best - radius


def _polygon_circle_annulus_gap(
        poly: Sequence[Point], center: Point,
        radius: float, hole_radius: float = 0.0,
        holes: Sequence[Sequence[Point]] = ()) -> float:
    """多边形到圆座 PAD 铜环的间距。

    完全落在钻孔内的多边形不接触铜；其余情况沿用原来的多边形—圆盘判定，
    避免在没有孔几何信息时把孔洞外推成更大的假铜。

    凹多边形元素舌形归因（Round UH）：此前只有
    整块落钻孔内按内边计间隙，其余退回圆盘判定
    ——圆心落凹元素铜内恒返 -radius，舌形自外
    伸入钻孔/凹口包环的负量级与真实穿环深度
    无关，clearance 归因误导（等级不变）。现逐
    铜边段（外环+洞环）按段到圆心距离区间计
    净距，同 UC POUR margin 公式：段全在孔内
    取内边距、全在外取外边距、穿铜环取负穿深
    （量级同 UB 口径只判符号）；铜环整环被包
    住而边净距为正返负半环宽。实心圆退回圆
    盘口径不变。
    包住判定取样（Round UK）：此前只取环带单
    取样点 (+mid,0)，与 POUR margin 的 72 点
    过半口径（UI/UJ）分裂——凹舌/洞环恰盖住
    取样点时归因依赖单点位置。现同口径环带
    72 点取样、边界点计半、过半在铜区才判包
    住；边净距为正时铜环连通、取样全同侧，
    既有形态（整环包住/整块落孔/舌形穿环）
    结果不变，旋转一致性 pin 锁定。边净距为
    正时改精确单点判定（Round UP，环带中圆
    不与铜边相交、整圈同侧），决策不变。
    """
    if hole_radius <= 0:
        return _polygon_circle_distance(
            poly, center, radius, holes)
    if not poly:
        return float("inf")
    mid = (hole_radius + radius) / 2.0
    clearance = None
    for a, b in _ring_edges(poly, holes):
        dmin = _point_segment_closest(center, a, b)[1]
        dmax = max(_dist(a, center), _dist(b, center))
        if dmax < hole_radius:
            value = hole_radius - dmax
        elif dmin > radius:
            value = dmin - radius
        else:
            lo = max(dmin, hole_radius)
            hi = min(dmax, radius)
            nearest_mid = min(max(mid, lo), hi)
            value = -min(
                nearest_mid - hole_radius,
                radius - nearest_mid)
        clearance = value if clearance is None \
            else min(clearance, value)
    if clearance is not None and clearance > 0:
        # 精确单点判定（Round UP）：同 POUR
        # margin——边段全在钻孔内或全在外半径
        # 外时环带中圆不与铜边相交，整圈同侧，
        # 单点与 72 点取样同决策；椭圆外框元
        # 素采样环逐点全边扫描成本免除。
        sample = (center[0] + mid, center[1])
        if _point_in_polygon_region(sample, poly, holes):
            return -min(mid - hole_radius, radius - mid)
    return clearance if clearance is not None \
        else float("inf")


# --------------------------------------------------------------------------
# 语义模型
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Segment:
    """直线走线（LINE 记录）。"""
    net: str
    a: Point
    b: Point
    layer: int | None = None
    primitive_id: str = ""
    kind: str = "LINE"
    # 覆盖的若干物理铜层；为空时回退到 ``layer``，仅表示“那一层”。
    layers: tuple[int, ...] = ()
    # LINE 的铜包络宽度（mil）。间距/接触判定用它把中心线换算成铜皮边缘；
    # 缺省 0 只表示源文件没有给宽度，此时按零宽度中心线处理。
    width: float = 0.0


@dataclass(frozen=True)
class Circle:
    """圆形过孔或圆形焊盘（VIA / 圆形 PAD）。"""
    net: str
    center: Point
    radius: float
    layer: int | None = None
    primitive_id: str = ""
    kind: str = "VIA"
    # 给出全部覆盖铜层；为空时回退到 ``layer``（VIA 允许无显式层）。
    layers: tuple[int, ...] = ()
    # 电镀孔焊盘的钻孔半径；0 表示实心圆。线/圆距离判定据此区分铜环
    # 与可通过的孔洞，不能把整块圆盘当成实心铜。
    hole_radius: float = 0.0


@dataclass(frozen=True)
class Polygon:
    """多边形元素：矩形焊盘、带网络的 POLY 轮廓或 POUR 平面。"""
    net: str
    points: tuple[Point, ...]
    layer: int | None = None
    primitive_id: str = ""
    kind: str = "PAD"
    # 背景/矩形、圆焊盘或 POUR 平面覆盖的铜层；同上，空值回退到 ``layer``。
    layers: tuple[int, ...] = ()
    # 洞环（Round TT）：多环 path 中落外环内的环为
    # 挖空，铜区 = 外环减洞环；此前只取首环、洞环
    # 丢弃，落洞内异网元素假报。空表示实心。
    holes: tuple[tuple[Point, ...], ...] = ()
    # KiCad zone 优先级（Round TU）：仅 KiCad zone
    # 元素带此值（outline POUR / filled FILL），
    # 其余来源 None。异网 zone 外框重叠时高优先
    # 级 fill 胜出、低优先级被切，意图重叠不是
    # 实体短路；scan_elements 据此降 WARN 披露。
    zone_priority: int | None = None

    def center(self) -> Point:
        if not self.points:
            return (0.0, 0.0)
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return (sum(xs) / len(xs), sum(ys) / len(ys))


@dataclass
class _Component:
    x: float
    y: float
    angle: float
    mirror: bool


@dataclass
class _PadDef:
    center_x: float
    center_y: float
    width: float
    height: float
    # Absolute pad rotation in degrees; ``relativeAngle`` is not added here.
    angle: float
    layer: int | None
    number: str
    plated: bool
    hole_diameter: float | None
    # 钻孔的短边/长边直径；SLOT 的孔可沿长轴延伸，只用短边作为保守的
    # 圆孔近似，避免把洞外的实际铜圈误算成孔洞。
    hole_min_diameter: float | None = None
    hole_width: float | None = None
    hole_height: float | None = None
    shape: str = ""


@dataclass
class _PadLink:
    component_id: str
    number: str
    pad_id: str
    net: str
    footprint_id: str | None = None


def _json_id(value: object) -> list:
    if not isinstance(value, str) or not value.startswith("["):
        return []
    try:
        out = json.loads(value)
    except (json.JSONDecodeError, ValueError):
        return []
    return out if isinstance(out, list) else []


def _float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        out = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return default
    if not math.isfinite(out):
        return default
    return out


_COORDINATE_BOUND = 1e9


def _transform_angle(value: object,
                     stats: dict[str, int] | None = None,
                     key: str = "malformed_rotation_inputs",
                     bound: float | None = None) -> float:
    """变换角只认有限 JSON 数字（int/float，非 bool）。

    ``None`` 视为未设（语料 ATTR rotation 有 null 形态），不计数；
    字符串数字、bool、NaN/inf 等畸形值不猜角度：计数披露并回退
    既有默认 0.0。此前 ``_float()`` 会静默接受 ``"90"`` 与
    ``True``（当 1°）。计数键懒创建：零畸形时 stats 不新增键。
    超大 int（``10**400``）的 ``math.isfinite``/``float`` 均抛
    ``OverflowError``（Round RN，与 check1 RL/check2 RM 同款）：
    先转换再判有限，按畸形计数回退，不让未捕获溢出中断整批
    （PAD/VIA/LINE/折线等未包裹调用方此前整批中断；COMPONENT
    此前靠构造 try 整行丢弃，现与其余畸形形态同口径保留回退）。
    """
    if value is None:
        return 0.0
    result: float | None = None
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            result = None
    if result is None or not math.isfinite(result) \
            or (bound is not None and abs(result) > bound):
        # bound（Round RP）：坐标/几何量入口钳制，超大有限值进
        # 几何乘法/平方溢出 inf、叉积 nan 误判；超界与畸形同
        # 口径计数回退 0.0。角度站点 Round RR 起同传 bound：
        # comp.angle+pad.angle 双角各 1e308 相加溢出 inf，
        # math.cos(radians(inf)) 抛 ValueError 中断整批。
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1
        return 0.0
    return result


def _pad_angle(value: object,
               stats: dict[str, int] | None = None) -> float:
    """PAD 自身旋转 ``padAngle`` 与变换角同口径严格判定（Round OE）。

    此前走 ``_float`` 静默回退：``"90"`` 被当 90°、``True`` 被当
    1°、垃圾值静默变 0°，均无披露（NW caveat）。计数键与器件
    变换分开（``malformed_pad_angle_inputs``），避免混口径。
    """
    return _transform_angle(value, stats, "malformed_pad_angle_inputs",
                            _COORDINATE_BOUND)


def _strict_coordinate(value: object,
                       stats: dict[str, int] | None,
                       key: str) -> float | None:
    """坐标严格判定共用核（Round RS/RT）：``None`` 未设回退 0.0
    不计数；已计数畸形/超界（字符串、bool、NaN/inf、超大 int、
    |值|>1e9）逐坐标计数并返回 ``None``，由 loader 整条跳过，
    不回退 0.0 搬原点造假几何。含界 1e9 合法。"""
    if value is None:
        return 0.0
    result: float | None = None
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            result = None
    if result is None or not math.isfinite(result) \
            or abs(result) > _COORDINATE_BOUND:
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1
        return None
    return result


def _component_position(value: object,
                        stats: dict[str, int] | None = None) -> float | None:
    """COMPONENT 位置 x/y 严格判定（Round OF，RS 整器件跳过）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露（NT/NW caveat 最后一项）。计数键
    独立（``malformed_position_inputs``，按坐标逐个计），避免与
    旋转/镜像/padAngle 混口径。``None`` 视为未设：回退 0.0 不计数
    （既有口径不变）。已计数畸形/超界返回 ``None``，由 loader
    整器件跳过（Round RS，与 check1/2/extract 坐标整条跳过
    对齐）：此前回退 0.0 把器件搬到原点，合成量化实测双器件
    畸形造 1 条假 FOREIGN_NET_SHORT、仅 x 畸形造 3 条
    （clearance -5.0）。计数口径不变，仍逐坐标计。
    """
    return _strict_coordinate(value, stats, "malformed_position_inputs")


def _pad_center(value: object,
                stats: dict[str, int] | None = None) -> float | None:
    """PAD 中心 centerX/centerY 严格判定（Round OH，RT 整 pad 跳过）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露（残余静默 ``_float`` 字段第一族）。
    计数键独立（``malformed_pad_center_inputs``，按坐标逐个计），
    避免与旋转/镜像/padAngle/器件位置混口径；``None`` 视为未设
    回退 0.0 不计数。已计数畸形/超界返回 ``None``，由 loader
    整 pad 定义跳过（Round RT，与 RS 器件位置同口径）：此前
    回退 0.0 把焊盘搬到器件原点，合成量化实测全 pad 畸形造
    2 条假 FOREIGN_NET_SHORT；封装模板 PAD 被多器件共享时
    一处畸形（计数 1）波及全部实例（2 器件造 2 条假 SHORT，
    clearance 0.0），跳过后各实例同失该 pad、不造假几何。
    """
    return _strict_coordinate(value, stats, "malformed_pad_center_inputs")


def _pad_size(value: object,
              stats: dict[str, int] | None = None) -> float:
    """PAD 外形 ``defaultPad`` width/height 严格判定（Round OI）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0（焊盘随之消失），均无披露。计数键独立
    （``malformed_pad_size_inputs``，按字段逐个计）；回退值仍为
    既有默认 0.0，``None`` 视为未设不计数。
    """
    return _transform_angle(value, stats, "malformed_pad_size_inputs",
                            _COORDINATE_BOUND)


def _pad_hole_size(value: object,
                   stats: dict[str, int] | None = None) -> float:
    """PAD 钻孔 ``hole`` width/height 严格判定（Round OI）。

    与外形同族但计数键分开（``malformed_pad_hole_inputs``，按字段
    逐个计），避免外形与钻孔混口径；回退值仍为既有默认 0.0，
    ``None`` 视为未设不计数。只对实际读取的字段判定：hole width
    未设时 height 不读、亦不计数（既有链语义不变）。
    """
    return _transform_angle(value, stats, "malformed_pad_hole_inputs",
                            _COORDINATE_BOUND)


def _via_center(value: object,
                stats: dict[str, int] | None = None) -> float | None:
    """VIA 中心 centerX/centerY 严格判定（Round OJ，RU 整 via 跳过）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_via_center_inputs``，按坐标逐个计）；``None`` 视为
    未设回退 0.0 不计数。已计数畸形/超界返回 ``None``，由 loader
    整 via 跳过（Round RU，与 RS 器件/RT 焊盘同口径）：此前回退
    0.0 把过孔搬到原点，合成量化实测几何同合法零中心、与原点
    异网过孔造 1 条假 FOREIGN_NET_SHORT。只对带 netName 且直径
    合法为正的 VIA 判定（其余记录不进几何、亦不计数）。
    """
    return _strict_coordinate(value, stats, "malformed_via_center_inputs")


def _via_diameter(value: object,
                  stats: dict[str, int] | None = None) -> float:
    """VIA 直径 ``viaDiameter`` 严格判定（Round OJ）。

    与中心同族但计数键分开（``malformed_via_diameter_inputs``，按
    字段逐个计）；回退值仍为既有默认 0.0（直径变 0 时该 VIA 被
    跳过，与此前垃圾值行为一致，只是现在计数披露），``None``
    视为未设不计数。无 netName 的 VIA 记录不进几何、亦不计数。
    """
    return _transform_angle(value, stats, "malformed_via_diameter_inputs",
                            _COORDINATE_BOUND)


def _line_endpoint(value: object,
                   stats: dict[str, int] | None = None) -> float:
    """LINE 端点 startX/startY/endX/endY 严格判定（Round OK）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_line_endpoint_inputs``，按坐标逐个计）；回退值仍
    为既有默认 0.0，``None`` 视为未设不计数。只对带 netName 的
    LINE 判定（无网名记录不进几何、亦不计数）；端点在退化
    （a == b）检查之前读取，故回退致退化被丢弃的 netted LINE
    端点仍计数披露（与 OJ 直径同口径）。
    """
    return _transform_angle(value, stats, "malformed_line_endpoint_inputs",
                            _COORDINATE_BOUND)


def _line_width(value: object,
                stats: dict[str, int] | None = None) -> float:
    """LINE 线宽 ``width`` 严格判定（Round OK）。

    与端点同族但计数键分开（``malformed_line_width_inputs``，按
    字段逐个计）；回退值仍为既有默认 0.0，``None`` 视为未设不
    计数。width 在退化（a == b）检查之后才读：退化 LINE 不进
    几何，其 width 不读、亦不计数（既有读序不变）。
    """
    return _transform_angle(value, stats, "malformed_line_width_inputs",
                            _COORDINATE_BOUND)


def _polyline_token(value: object,
                    stats: dict[str, int] | None = None) -> float:
    """折线 path/ARC 数值 token 严格判定（Round OL）。

    此前 ``_parse_polyline`` 对数值 token 走 ``_float``（R 快捷键走
    ``float``）静默回退：``"1000"`` 被当 1000、``True`` 被当 1、
    垃圾值/NaN 变 0，均无披露。现只认有限非 bool JSON 数字；``None``
    视为未设不计数，畸形值逐 token 计数（``malformed_path_token_inputs``）
    并回退既有默认 0.0。同一 token 只读一次，故 ARC 采样不重复计数；
    只对已通过网名/铜层过滤、真正进入几何解析的记录计数（读序不变）。
    """
    return _transform_angle(value, stats, "malformed_path_token_inputs",
                            _COORDINATE_BOUND)


def _layer_id(value: object,
              stats: dict[str, int] | None = None,
              unset: int | None = None,
              fallback: int | None = 0) -> int | None:
    """``layerId`` 严格判定（Round OQ）。

    层号在语料/层表中恒为整数（与铜层集合、``MULTI``=12 比较），
    故只认非 bool 整数或整数值有限 float（如 ``15.0``，与此前
    ``int(_float(...))`` 结果一致）；``"1000"``/``True``/``1.5``
    此前被静默猜成 1000/1/1（截断），垃圾值/NaN 静默变 0，均无
    披露。现畸形值逐个计数（``malformed_layer_id_inputs``）并回退
    调用方既有默认 ``fallback``；``None``/缺失视为未设，返回
    ``unset`` 不计数。只对实际取用的记录判定（见各调用点读序）。
    超大 int（``10**400``）的 ``math.isfinite`` 抛
    ``OverflowError``（Round RN）：先转换再判有限，按畸形计数
    回退，不让未捕获溢出中断整批。
    """
    if value is None:
        return unset
    result: float | None = None
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            result = None
    if result is None or not math.isfinite(result) \
            or int(value) != value:  # type: ignore[arg-type]
        if stats is not None:
            stats["malformed_layer_id_inputs"] = \
                stats.get("malformed_layer_id_inputs", 0) + 1
        return fallback
    return int(value)  # type: ignore[arg-type]


def _transform_mirror(value: object,
                      stats: dict[str, int] | None = None) -> bool:
    """镜像只认 JSON 布尔 ``true``（与参照表严格 bool 同口径）。

    ``None`` 视为未设，不计数；``"false"``/``"true"``/1/0 等畸形值
    不猜镜像：计数披露并按非镜像处理。此前 ``bool("false")`` 为
    True，会把非镜像器件误翻转。
    """
    if value is True:
        return True
    if value is False or value is None:
        return False
    if stats is not None:
        stats["malformed_mirror_inputs"] += 1
    return False


def _pad_num(value: object,
             stats: dict[str, int] | None = None) -> str:
    """PAD body ``num`` 严格判定（Round PG）。

    焊盘编号落 ``_PadDef.number``，是 PAD_NET 按编号回退
    解析（``_resolve_pad_link`` by_number）的连接键。此前
    ``str(body.get("num", ""))`` 静默强制：int ``1`` ->
    ``"1"`` 可误连 PAD_NET 编号 ``"1"``，bool/list/dict
    亦成互异字符串；``None`` -> ``"None"``，与缺失/``""``
    的 ``""`` 不一致，均无披露。现只认字符串原样返回
    （含 ``""``）；缺失/``None`` 视为未设，返回既有默认
    ``""`` 不计数。在场但非字符串的畸形值逐取用 PAD
    记录计数（``malformed_check3_pad_num_inputs``）并回退
    ``""``，不猜编号。PAD 分支在 primitive_id 为空时
    先行跳过（既有读序不变），被跳过记录的 ``num`` 未
    取用不计数；同 id 后写覆盖时先写记录已取用仍计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_pad_num_inputs"] = \
            stats.get("malformed_check3_pad_num_inputs", 0) + 1
    return ""


def _pad_net_number(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` head-id 焊盘号段 ``parts[2]`` 严格判定（Round PI）。

    焊盘号段落 ``_PadLink.number``，是 PAD_NET 按编号回退
    解析（``_resolve_pad_link`` by_number）的连接键，与
    Round PG 的 PAD ``num`` 互为两侧。此前
    ``str(parts[2]) if parts[2] is not None else ""`` 静默
    强制：int ``1`` -> ``"1"`` 可误连合法焊盘号 ``"1"``，
    bool/list/dict/float 亦成互异字符串，均无披露。现只认
    字符串原样返回（含 ``""``，不 strip）；``None`` 视为
    未设，返回既有默认 ``""`` 不计数（与改前 ternary 的
    ``""`` 一致）。在场但非字符串的畸形段逐取用 PAD_NET
    记录计数（``malformed_check3_padnet_number_inputs``）
    并回退 ``""``，不猜编号。只对实际取用的记录判定：
    PAD_NET 分支在 PCB 文档门（``doc_type != "PCB"`` 先行
    跳过）、head id 段数 ``>= 4``、``pad_id`` 非空三门之后
    才读本段（既有读序不变），被跳过记录不计数；重复链接
    逐条计数（元素去重不撤销取用）；空 ``padNet``、元件
    不存在、pad_id 命中（编号未被回退解析取用）的链接在
    读取时已取用，仍计数，与 Round PG/PH 的取用口径一致。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_padnet_number_inputs"] = \
            stats.get("malformed_check3_padnet_number_inputs", 0) + 1
    return ""


def _pad_net_pad_id(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` head-id 焊盘 id 段 ``parts[3]`` 严格判定（Round PJ）。

    焊盘 id 段落 ``_PadLink.pad_id``，是 ``_resolve_pad_link``
    的主连接键（封装图、未限定桶、全局唯一三路），且其非空
    本身就是链接的取用门。此前 ``str(parts[3]) if
    parts[3] is not None else ""`` 静默强制：int ``123`` ->
    ``"123"`` 可误连 id 字面为 ``"123"`` 的焊盘，bool/list/
    dict/float 亦成互异字符串（``"True"``、``"['123']"``），
    ``0``/``False`` 更强制成真值串使本应跳过的链接被取用
    并走按编号回退，均无披露。现只认字符串原样返回（含
    ``""``，不 strip）；``None`` 视为未设，返回既有默认
    ``""`` 不计数（与改前 ternary 的 ``""`` 一致）。在场但
    非字符串的畸形段逐条计数
    （``malformed_check3_padnet_pad_id_inputs``）并回退
    ``""``，不猜 id；回退的 ``""`` 触发既有空 pad_id 门，
    整条链接被丢弃——含按编号回退一并放弃（畸形 id 不再
    靠合法焊盘号段挽救链接，取舍见 ROUND_PJ_REPORT）。
    只对实际读到本段的记录判定：PAD_NET 分支在 PCB 文档
    门（``doc_type != "PCB"`` 先行跳过）与 head id 段数
    ``>= 4`` 两门之后才读本段（既有读序不变），被跳过
    记录不计数；重复链接逐条计数（元素去重不撤销取用）。
    本段先于焊盘号段 ``parts[2]``（Round PI）求值：畸形
    pad_id 使链接在号段被读之前丢弃，故同一记录的畸形
    号段不计数——与空/``None`` pad_id 记录的号段不计数
    同口径（号段未被取用）；pad_id 合法非空时号段照常
    独立判定。两计数器各管一段、每段至多计一次，不双计。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_padnet_pad_id_inputs"] = \
            stats.get("malformed_check3_padnet_pad_id_inputs", 0) + 1
    return ""


def _pad_net_component_id(value: object,
                          stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` head-id 元件 id 段 ``parts[1]`` 严格判定（Round PK）。

    元件 id 段落 ``_PadLink.component_id``，是
    ``_resolve_pad_link`` 的元件连接键（查不到元件整条链接
    不解析），且同值还查 ``component_footprints`` 取封装
    id。此前两处读点各写 ``str(parts[1])`` 静默强制，且
    无 ``None`` ternary：int ``123`` -> ``"123"`` 可误连
    id 字面为 ``"123"`` 的元件（并拉其封装图），``None``
    -> ``"None"`` 可误连 id 字面为 ``"None"`` 的元件，
    bool/list/dict/float 亦成互异字符串，均无披露。现只认
    字符串原样返回（含 ``""``，不 strip）；``None`` 视为
    未设，返回 ``""`` 不计数（与 Round PI/PJ 相邻段同
    口径；相对改前 ``"None"`` 是已披露的行为变化）。在场
    但非字符串的畸形段逐取用记录计数
    （``malformed_check3_padnet_component_id_inputs``）并
    回退 ``""``，不猜 id；回退的 ``""`` 查不到元件，
    ``_resolve_pad_link`` 直接返回 ``None``——链接仍进
    ``pad_links``（取用口径不变），但焊盘 id 连接与按编号
    回退一并放弃（取舍见 ROUND_PK_REPORT）。只对实际读到
    本段的记录判定：PAD_NET 分支在 PCB 文档门、head id
    段数 ``>= 4``、``pad_id`` 非空（Round PJ）三门之后才
    读本段，畸形/空/``None`` pad_id 使链接在本段被读
    之前丢弃，故同一记录的畸形元件段不计数——与 PJ 遮蔽
    号段同方向；pad_id 合法非空时本段与号段 ``parts[2]``
    （Round PI）各自独立判定、互不遮蔽（本段畸形不丢
    链接，号段照常读）。本段只求值一次，``component_id``
    与封装查找共用同一严格值，不双计；重复链接逐条计数
    （元素去重不撤销取用）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_padnet_component_id_inputs"] = \
            stats.get("malformed_check3_padnet_component_id_inputs", 0) + 1
    return ""


def _pad_net_net(value: object,
                 stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` body ``padNet`` 严格判定（Round PL）。

    网络名落 ``_PadLink.net``，是焊盘展开
    （``_pad_element``）的网络标签，决定焊盘与异网元素
    的间距归因。此前 ``str(body.get("padNet") or "")``
    静默强制：真值畸形 int ``123`` -> ``"123"``、bool
    ``True`` -> ``"True"``、list ``["NET1"]`` ->
    ``"['NET1']"`` 可误连字面同名的真实网络，假值畸形
    ``0``/``False``/``[]`` 则塌缩为 ``""``，均无披露。
    现只认字符串原样返回（含 ``""``，不 strip）；
    ``None``/缺失视为未设，返回既有默认 ``""`` 不计数
    （与 check4 Round OW ``_pad_net`` 同口径）。在场但
    非字符串的畸形值（含 ``0``/``False``）逐取用记录
    计数（``malformed_check3_padnet_pad_net_inputs``）
    并回退 ``""``，不猜网络名；回退的 ``""`` 使链接在
    展开时被 ``if not link.net`` 跳过（与空/未设同
    后果），焊盘不进几何。只对实际取用的记录判定：
    PAD_NET 分支在 PCB 文档门、head id 段数 ``>= 4``、
    ``pad_id`` 非空（Round PJ）三门之后才读本字段，
    畸形/空/``None`` pad_id 使链接在本字段被读之前
    丢弃，故同一记录的畸形 padNet 不计数——与 PJ 遮蔽
    号段/元件段同方向。pad_id 合法非空时本字段与元件
    段 ``parts[1]``（Round PK）、号段 ``parts[2]``
    （Round PI）各自独立判定、互不遮蔽，三者可同记录
    各计一次；元件查不到、焊盘解析不到的链接在读取时
    已取用，仍计数。重复链接逐条计数（元素去重不撤销
    取用）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_padnet_pad_net_inputs"] = \
            stats.get("malformed_check3_padnet_pad_net_inputs", 0) + 1
    return ""


def _net_name(value: object,
              stats: dict[str, int] | None = None) -> str:
    """LINE/VIA/POLY/POUR/FILL body ``netName`` 严格判定
    （Round PM）。

    同一字段三处读点（LINE、VIA、POLY/POUR/FILL 共用
    一支）此前均为 ``str(body.get("netName") or "")``，
    后接 ``if not net: continue``：真值畸形 int ``123``
    -> ``"123"``、bool ``True`` -> ``"True"``、list
    ``["NET1"]`` -> ``"['NET1']"`` 可误连字面同名的真实
    网络进间距判定，假值畸形 ``0``/``False``/``[]`` 则
    塌缩为 ``""`` 使元素被丢弃，均无披露。现三类共用
    本 helper 与一个计数键：只认字符串原样返回（含
    ``""``，不 strip）；``None``/缺失视为未设，返回
    既有默认 ``""`` 不计数（元素如今日被跳过，与
    check4 Round OS ``_net_name``、本模块 Round PL
    ``_pad_net_net`` 同口径）。在场但非字符串的畸形值
    （含 ``0``/``False``）逐取用记录计数
    （``malformed_check3_net_name_inputs``）并回退
    ``""``，不猜网络名；回退使元素被 ``if not net``
    跳过，不进几何。计数在 ``netName`` 读取处、下游
    几何门之前：三类读点均在 PCB 文档门之后，故非
    PCB 文档的记录不读不计数；合法网名但随后被下游门
    丢弃（退化 LINE、非正 VIA 直径、非铜层 POLY）的
    记录已取用本字段——合法值本就不计数，畸形值则在
    到达下游门之前已计数并跳过。下游畸形计数
    （LINE 端点/线宽、VIA 直径/中心、POLY 层/路径）
    只对合法非空网名的记录可达：畸形网名同记录的
    下游畸形字段不读不计数。重复记录逐条计数（元素
    去重不撤销取用）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_net_name_inputs"] = \
            stats.get("malformed_check3_net_name_inputs", 0) + 1
    return ""


def _layer_type(value: object,
                stats: dict[str, int] | None = None) -> str:
    """PCB LAYER body ``layerType`` 严格判定（Round PN）。

    ``layerType`` 决定铜层成员资格（``TOP``/``BOTTOM``/
    ``SIGNAL`` 进 ``copper_ids``），进而门控 POLY/POUR/FILL
    入场与 LINE/VIA/PAD 层集。此前
    ``str(body.get("layerType") or "")`` 静默强制：真值畸形
    int ``123`` -> ``"123"``、list ``["TOP"]`` ->
    ``"['TOP']"``，假值畸形 ``0``/``False`` 塌缩为 ``""``，
    该层静默失去铜层资格、其元素被丢弃或失去层归属，均无
    披露。无 JSON 非字符串能强制成
    ``TOP``/``BOTTOM``/``SIGNAL``，故畸形只能减铜、不能造
    铜，本修复纯披露、脏几何不变。现与 Round PL/PM 同口
    径：只认字符串原样返回（铜或非铜均合法，非铜合法类型
    如丝印层是常态，不 strip）；``None``/缺失视为未设，
    返回既有默认 ``""`` 不计数（非铜，与今日一致）。在场
    但非字符串的畸形值（含 ``0``/``False``）逐取用 PCB
    LAYER 记录计数（``malformed_check3_layer_type_inputs``）
    并回退 ``""``（非铜），不猜层型。计数在 ``layerType``
    读取处、``layer_id`` 解析之后：非 PCB 文档的 LAYER 记
    录在此之前已被文档门跳过，不读不计数；body
    ``layerId`` 仅回退路径（head refs 缺失/不可解析）才取
    用，故同记录两者皆畸形时两键各计一次，head refs 在场
    时 body ``layerId`` 不读不计数、``layerType`` 仍计数。
    重复 LAYER 记录逐条计数（``copper_ids`` 只增不减：合
    法铜层记录后同 id 畸形记录仍计数且不撤销铜层资格，
    畸形后合法铜层记录则使该层成铜）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_layer_type_inputs"] = \
            stats.get("malformed_check3_layer_type_inputs", 0) + 1
    return ""


def _doc_type(value: object,
              stats: dict[str, int] | None = None) -> str:
    """DOCHEAD body ``docType`` 严格判定（Round PO）。

    ``docType`` 是 ``_load_elements`` 的主门：只有 ``"PCB"``
    放行 LAYER/LINE/VIA/POLY 与 COMPONENT/ATTR，只有
    ``"FOOTPRINT"`` 把 PAD 定义按 ``doc_uuid`` 分桶。此前
    ``str(body.get("docType", ""))`` 静默强制（无 ``or``）：
    int ``123`` -> ``"123"``、显式 ``null`` -> ``"None"``、
    list ``["PCB"]`` -> ``"['PCB']"``，整档被门掉或焊盘落
    匿名桶，下游计数器因无记录被取用而全静默，均无披露。
    无 JSON 非字符串能强制成 ``"PCB"``/``"FOOTPRINT"``，故
    畸形只能减取用、不能造取用，本修复纯披露、脏几何不变。
    现与 Round PL/PM/PN 同口径：只认字符串原样返回（不
    strip，``" PCB"``/``"pcb"`` 仍非 PCB，与今日一致）；
    ``None``/缺失视为未设，返回 ``""`` 不计数（今日
    ``"None"`` 同为非 PCB/非 FOOTPRINT，几何不变）。在场
    但非字符串的畸形值（含 ``0``/``False``）逐取用 DOCHEAD
    记录计数（``malformed_check3_doc_type_inputs``）并回退
    ``""``，不猜档型。``uuid`` 仅 ``doc_type=="FOOTPRINT"``
    时才读，故畸形 ``docType`` 先于同记录 ``uuid`` 读取
    （uuid 不取用）；重复 DOCHEAD 逐条计数、档状态后写
    覆盖，畸形后合法 PCB 只恢复其后文档的取用。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_doc_type_inputs"] = \
            stats.get("malformed_check3_doc_type_inputs", 0) + 1
    return ""


def _pad_type(value: object,
              stats: dict[str, int] | None = None) -> str:
    """PAD ``defaultPad.padType`` 外形类严格判定（Round PP）。

    ``_PadDef.shape`` 在 ``_pad_is_copper_free`` 与
    ``_pad_element`` 中 upper 后与 ``RECT``/``ELLIPSE``/
    ``ROUND`` 比较，决定矩形/圆形外轮廓还是保守口径（异形
    不猜外形、元素不建）。此前
    ``str(default_pad.get("padType", ""))`` 静默强制（无
    ``or``）：int ``123`` -> ``"123"``、显式 ``null`` ->
    ``"None"``、list ``["RECT"]`` -> ``"['RECT']"``，焊盘
    静默失去声明的外形类，均无披露。无 JSON 非字符串经
    upper 后能强制成 ``RECT``/``ELLIPSE``/``ROUND``，故畸形
    只能减外形类、不能造外形类，本修复纯披露、脏几何不变。
    现与 Round PL/PM/PN/PO 同口径：只认字符串原样返回（不
    strip，既有 upper 比较不变，``"rect"`` 仍为矩形、
    ``" RECT"`` 仍非特殊外形）；``None``/缺失视为未设，
    返回 ``""`` 不计数（今日 ``"None"`` 同为非特殊外形，
    几何不变）。在场但非字符串的畸形值（含 ``0``/``False``）
    逐取用 PAD 记录计数
    （``malformed_check3_pad_type_inputs``）并回退 ``""``，
    不猜外形。空 primitive-id 的 PAD 在读点之前被跳过、
    非 dict ``defaultPad`` 被换成 ``{}``，两者均不取用本
    字段、不计数；PAD 在任何 doc 类型下都被取用（分桶不
    门控读取），重复记录逐条计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_pad_type_inputs"] = \
            stats.get("malformed_check3_pad_type_inputs", 0) + 1
    return ""


def _attr_key(value: object,
              stats: dict[str, int] | None = None) -> str:
    """ATTR body ``key`` 严格判定（Round PQ）。

    PCB 文档的 ATTR 分支把 ``key`` strip/lower 后与
    ``footprint``/``footprintuuid``/``footprintid`` 比较，
    命中才把 ``value`` 记为元件实例到封装文档的链接
    （``component_footprints``）。此前
    ``str(body.get("key") or "").strip().lower()`` 静默
    强制：int ``123`` -> ``"123"``、list ``["Footprint"]``
    -> ``"['footprint']"``，永不命中，链接静默丢失、焊盘
    回退匿名/全局唯一解析，均无披露；假值 ``0``/``False``/
    ``[]`` 经 ``or`` 同样落 ``""``。无 JSON 非字符串经
    strip/lower 后能强制成三个 footprint 名，故畸形只能
    减链接、不能造链接，本修复纯披露、脏几何不变。现与
    Round PL/PM/PN/PO/PP 同口径：只认字符串原样返回
    （既有 strip/lower 比较不变，``" Footprint "`` 仍
    命中）；``None``/缺失视为未设，返回 ``""`` 不计数。
    在场但非字符串的畸形值（含 ``0``/``False``/``[]``）
    逐取用 ATTR 记录计数
    （``malformed_check3_attr_key_inputs``）并回退 ``""``，
    不猜键名。ATTR 仅在 PCB 文档被取用（FOOTPRINT/
    SYMBOL 文档的畸形 key 不计数）；``parentId`` 先于
    ``key`` 读取但不门控 key 读取（parent 为空时畸形 key
    仍计数），``value`` 仅 parent 与 key 均命中时才读，
    故畸形 key 先于同记录 value 读取；重复记录逐条
    计数、链接后写覆盖，畸形记录不撤销既有链接。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_attr_key_inputs"] = \
            stats.get("malformed_check3_attr_key_inputs", 0) + 1
    return ""


def _attr_parent_id(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """ATTR body ``parentId`` 严格判定（Round PW）。

    仅 PCB 文档的 ATTR 分支取用，且在 ``key`` 门控之前无条件
    读取：返回值是元件实例 id，是元件到封装链接
    （``component_footprints[parent]``）的 join 键，也是
    ``_resolve_pad_link`` 中 ``link.component_id`` 查表与
    查 ``component_footprints`` 的同一 id 的另一半。此前
    ``str(body.get("parentId") or "")`` 静默强制：真值畸形
    ``123`` 变 ``"123"``，可与 id 同样被强制的合法字符串
    id ``"123"`` 元件对上、伪造源文件未写为字符串的
    元件→封装 join（否则链接永不使用、静默丢失）；``["c1"]``
    变 ``"['c1']"`` 永不命中 ``c1``，却能命中字面名为
    ``"['c1']"`` 的元件；假值畸形 ``0``/``False``/``[]``
    与显式 ``null``/缺失经 ``or`` 同落 ``""``，父键为空使
    同记录 ``value`` 门控关闭，链接静默丢失。现与
    Round PL-PV 同口径：只认字符串原样返回（不 strip，
    ``" c1 "`` 与今日一致不命中 ``"c1"``；合法 ``""`` 为
    空父键、门控关闭、不计数）；``None``/缺失同为未设，
    返回 ``""`` 不计数（与 PL-PQ 的 ``None`` 未设口径
    一致；fixture 的 7 条 PCB ATTR parentId 全为合法
    字符串、仅 2 条 Footprint 键，无未设形态可循）。
    在场但非字符串的畸形值（含 ``0``/``False``/``[]``）
    逐取用 PCB ATTR 记录计数
    （``malformed_check3_attr_parent_id_inputs``）并回退
    ``""``，不猜 parentId、不按真值/强制结果成链。
    计数范围：parentId 在 key 门控之前读取，故非
    footprint 键（及畸形 key）记录上的畸形 parentId
    仍计数；回退 ``""`` 使门控
    ``if parent and key in ...`` 关闭，同记录畸形/
    合法 ``value`` 不再读取、亦不计 value；非 PCB 文档
    ATTR 不读 parentId、不计数；重复 ATTR 逐条计数，
    链接按后写覆盖。回退方向须明说：拆除字面量伪造
    join（``parentId=123`` 对合法字符串 id ``"123"``
    元件）会使该元件的封装链接消失，其同 id 重复焊盘
    不再消歧、铜面可消失——这是拆除强制伪造的已披露
    代价（同 PU/PV）；焊盘 id 全局唯一时仍按全局唯一
    回退解析，几何不变。畸形/空 parent 回退关掉同记录
    value 门控，原本经强制 parent 存下的链接（仅
    伪造情形）消失，且同记录畸形 value 不再被读入
    计数（父键已不可信，先于 key 门控的错误披露）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_attr_parent_id_inputs"] = \
            stats.get("malformed_check3_attr_parent_id_inputs", 0) + 1
    return ""


def _attr_value(value: object,
                stats: dict[str, int] | None = None) -> str:
    """ATTR body ``value`` 严格判定（Round PV）。

    仅 PCB 文档的 ATTR 分支取用，且先经 ``parentId`` 真值与
    PQ 严格 ``key`` 命中 ``footprint``/``footprintuuid``/
    ``footprintid`` 双重门控：返回值为元件实例到封装文档的
    链接目标（``component_footprints[parent]``），在
    ``_resolve_pad_link`` 中先按该 uuid 查桶再限桶解析。
    此前 ``str(body.get("value") or "").strip()`` 静默强制：
    真值畸形 ``123`` 变 ``"123"``，在 PU 之后仍能命中名为
    ``"123"`` 的合法字符串 uuid 桶、伪造源文件从未声明为
    字符串的 join；``["fp1"]`` 变 ``"['fp1']"`` 永不命中，
    链接静默丢失；真值畸形还会覆盖既有合法链接；假值畸形
    ``0``/``False``/``[]`` 与 ``null``/缺失经 ``or`` 同落
    ``""``，不存链接、不覆盖既有。现与 Round PL-PS 同口径：
    只认字符串原样返回，调用方既有 ``.strip()`` 不变
    （``" fp1 "`` 仍命中 ``"fp1"``；strip 后为空串/纯空白
    不存链接、不计数）；``None``/缺失同为未设，返回 ``""``
    不计数（与 PL-PQ 的 ``None`` 未设口径一致；fixture 的
    29 条 ATTR value 全为字符串、7 条 PCB ATTR 全为字符串、
    2 条 Footprint 值为合法字符串 uuid，无未设形态可循）。
    在场但非字符串的畸形值（含 ``0``/``False``/``[]``）
    逐取用且过门控的 ATTR 记录计数
    （``malformed_check3_attr_value_inputs``）并回退 ``""``，
    不猜 value、不按真值/强制结果成链。回退 ``""`` 等于
    未设：调用方 ``if value:`` 不存链接，既有链接保留
    （畸形记录不覆盖、不撤销合法链接；此前真值畸形会把
    链接覆盖成垃圾串而静默丢链，假值/未设则本就跳过）。
    非 PCB 文档、非 footprint 键、空/缺失 parent 均不读
    value、不计数；畸形 ``key`` 已由 PQ 回退 ``""`` 不命中，
    先于同记录 value 读取、不计 value；重复 ATTR 逐条计数，
    链接按最后的非空合法值后写覆盖（空/缺失/畸形跳过）。
    回退方向须明说：拆除伪造 join（``value=123`` 对合法
    ``"123"`` 桶）会使同 id 歧义焊盘不再消歧、铜面可消失，
    这是拆除强制伪造的已披露代价（同 PU）；焊盘 id 全局
    唯一时仍按全局唯一回退解析，几何不变。畸形记录不再
    覆盖既有链接则恢复被今日真值强制覆盖丢掉的链接、
    多出可见 finding，属间距安全侧；``""`` 亦使畸形与
    未设/缺失同义。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_attr_value_inputs"] = \
            stats.get("malformed_check3_attr_value_inputs", 0) + 1
    return ""


def _pad_plated(value: object,
                stats: dict[str, int] | None = None) -> bool:
    """PAD body ``plated`` 严格判定（Round PT）。

    ``_PadDef.plated`` 门控全部焊盘铜面：``_pad_element``
    对非电镀焊盘直接返回 ``None``（单层焊盘亦然），
    ``MULTI``（12）电镀焊盘则经 ``_pad_copper_layers``
    贯穿全部铜层。此前 ``bool(body.get("plated", True))``
    静默强制：真值畸形 ``"false"``/``"0"``/``[False]``/
    ``1`` 造出电镀通孔，假值畸形 ``0``/``""``/``[]`` 与
    显式 ``null`` 则静默去电镀、整块铜面消失，缺失却
    默认电镀——三种未设形态三种后果，均无披露。现只认
    JSON 布尔原样返回（显式 ``False`` 是安装孔等合法
    去电镀的唯一形态）；``None``/缺失同为未设，返回
    既有默认 ``True`` 不计数（与全模块 ``None`` 未设
    口径一致，相对改前 ``null`` 去电镀是已披露的变化）。
    在场但非布尔的畸形值逐取用 PAD 记录计数
    （``malformed_check3_pad_plated_inputs``）并回退
    ``True``，不猜电镀状态。回退方向取间距安全侧：
    去电镀删铜、会藏短路，造电镀只可能多报可见的
    finding，且与缺失默认 ``True`` 同向；真值畸形几何
    与改前一致、仅新增计数，假值畸形则恢复铜面。
    空 primitive-id 的 PAD 在读点之前被跳过，不计数；
    PAD 在任何 doc 类型下都被取用（分桶不门控读取），
    重复记录逐条计数、同 id 后写覆盖不撤销先写取用。
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return True
    if stats is not None:
        stats["malformed_check3_pad_plated_inputs"] = \
            stats.get("malformed_check3_pad_plated_inputs", 0) + 1
    return True


def _doc_uuid(value: object,
              stats: dict[str, int] | None = None) -> str:
    """DOCHEAD body ``uuid`` 严格判定（Round PU）。

    仅 ``doc_type == "FOOTPRINT"`` 时取用：返回值是该
    文档 PAD 定义的分桶键（``footprint_pads[doc_uuid]``），
    也是 PCB ATTR Footprint ``value`` 链接的 join 目标。
    此前 ``str(body.get("uuid") or "")`` 静默强制：真值
    畸形 ``123``/``["fp1"]`` 落入 ``"123"``/``"['fp1']"``
    桶，合法 ATTR ``value`` 永不命中（除非导出方另写
    同字面字符串、伪造 join 并在同 id 歧义时消歧）；
    焊盘 id 全局唯一时仍被 ``_resolve_pad_link`` 的全局
    唯一回退救回，歧义时则整块铜面静默消失。假值畸形
    ``0``/``False``/``[]`` 与显式 ``null``/缺失经 ``or``
    同落匿名桶 ``""``，后果相同、亦无披露。现与
    Round PL-PS 同口径：只认字符串原样返回（不 strip，
    ``" fp1 "`` 仍不命中已 strip 的 ATTR value，与今日
    一致；``""`` 是合法匿名桶）；``None``/缺失同为未设，
    返回 ``""`` 不计数（与 PL-PQ 的 ``None`` 未设口径
    一致，fixture 的 DOCHEAD uuid 全为字符串、无未设
    形态可循）。在场但非字符串的畸形值（含 ``0``/
    ``False``）逐取用 FOOTPRINT DOCHEAD 记录计数
    （``malformed_check3_doc_uuid_inputs``）并回退 ``""``
    匿名桶，不猜 uuid、不按真值/强制结果分桶。回退
    方向须明说：匿名桶焊盘 id 全局唯一时照常解析，
    故唯一焊盘几何与今日一致、仅新增计数；但不同畸形
    值（及畸形与未设/``""``）的文档自此并入同一匿名
    桶，同 id 后写覆盖，原本两桶歧义而消失的焊盘可
    变为全局唯一而恢复铜面——多报可见 finding 的间距
    安全侧（同 PT 的回退论证）；反之字面量伪造 join
    （``uuid=123`` 对 ATTR ``"123"``）被拆除，歧义时
    该焊盘不再消歧、铜面可消失，这是拆除强制伪造的
    已披露代价，计数使导出方 bug 可见。非 FOOTPRINT
    文档（含畸形 ``docType`` 回退 ``""``，PO 已计数）
    不读 uuid、不计数；重复 DOCHEAD 逐条计数、档状态
    后写覆盖，先前文档已分桶的焊盘保留原桶，后写
    畸形头不撤销先前合法分桶。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_doc_uuid_inputs"] = \
            stats.get("malformed_check3_doc_uuid_inputs", 0) + 1
    return ""


def _component_id(value: object,
                  stats: dict[str, int] | None = None) -> str:
    """COMPONENT head/body ``id`` 严格判定（Round PX）。

    仅 PCB 文档的 COMPONENT 分支取用：返回值是
    ``components`` 的字典键，是 ATTR ``parentId``
    （PW 起只认字符串）与 PAD_NET 元件段（PK 起只认
    字符串）共同命中的 join 键。此前
    ``str(rec.head.get("id", body.get("id", "")))``
    静默强制：真值畸形 ``123`` 变 ``"123"``，合法字符串
    parentId/PAD_NET 段 ``"123"`` 仍可命中、从另一侧
    伪造 PW 已拆除的元件→封装 join；``["c1"]`` 变
    ``"['c1']"`` 可命中同字面字符串键；假值畸形
    ``0``/``False`` 并不塌陷（与 ``or ""`` 站点不同），
    而是变真值串 ``"0"``/``"False"`` 成互异键；显式
    ``None`` head id 因 ``.get`` 默认值只在键缺失时
    生效而变 ``"None"``、阻断 body 回退，缺失却落
    body——两种未设形态后果不同，均无披露。现与
    Round PL-PW 及 check4 PF 同口径：只认字符串原样
    返回（不 strip，``" c1 "`` 与今日一致；合法 ``""``
    为空键、不计数）；head 缺失/``None`` 同为未设、
    落 body id（body 自身同规则判定：缺失/``None``
    未设不计数）；在场但非字符串的畸形值（head 或
    实际取用的 body，含 ``0``/``False``/``[]``）逐
    取用 PCB COMPONENT 记录计数
    （``malformed_check3_component_id_inputs``）并
    回退 ``""``，不猜 id。调用方决定回退链：head
    在场且非 ``None`` 时只判 head（畸形计一次、body
    不读不计，不同命名空间不猜身份；合法 ``""``
    亦不落 body，与今日一致）；head 缺失/``None``
    时才判 body（双异常不双计）。回退 ``""`` 与
    合法空键/未设同落 ``components[""]``（同 PU
    匿名桶的收敛口径，不新增空 id 跳过：今日空键
    元件本就存入，跳过会连带改变合法 ``""``/缺失
    的几何与同记录 x/y/angle/mirror 的取用计数）：
    畸形与未设/``""`` 元件同键后写覆盖，空
    parentId 本就关门存不了封装链接，但空 PAD_NET
    元件段（合法空串或畸形回退、后者另计）仍可
    命中该收敛键、唯一焊盘照常全局解析——多报
    可见 finding 的间距安全侧，计数披露收敛。
    反之字面量伪造 join（head ``123`` 对合法字符串
    ``"123"``）被拆除：``components`` 无 ``"123"``
    键，``_resolve_pad_link`` 先查元件即落空，该
    元件铜面消失（焊盘 id 全局唯一亦救不回，唯一
    回退只救封装链接缺失、不救元件身份缺失）——
    拆除强制伪造的已披露代价。非 PCB 文档
    COMPONENT 不读 id、不计数；重复记录逐条计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_component_id_inputs"] = \
            stats.get("malformed_check3_component_id_inputs", 0) + 1
    return ""


def _pad_id(value: object,
            stats: dict[str, int] | None = None) -> str:
    """PAD head/body ``id`` 严格判定（Round PX）。

    PAD 分支无 doc_type 门、任何文档下取用：返回值
    是封装桶 ``footprint_pads[doc_uuid]``（或未限定
    桶 ``unqualified_pads``）的字典键，是 PAD_NET
    焊盘 id 段（PJ 起只认字符串）的 join 目标；
    元素去重身份则取链接侧 ``link.pad_id``，本键
    只决定焊盘定义能否被链接命中。此前
    ``str(rec.head.get("id", body.get("id", "")))``
    静默强制：``123`` 变 ``"123"`` 可被合法字符串
    PAD_NET 段 ``"123"`` 命中、伪造 join；``["p1"]``
    变 ``"['p1']"`` 同理；假值畸形 ``0``/``False``
    变真值串 ``"0"``/``"False"`` 不触发空 id 跳过；
    显式 ``None`` head id 变 ``"None"`` 阻断 body
    回退（``.get`` 默认值只在键缺失时生效），缺失
    却落 body；只有合法 ``""``/双缺失才落 ``""``
    被 ``if not primitive_id: continue`` 静默跳过。
    现与 Round PL-PW 及 check4 PE 同口径：只认
    字符串原样返回（不 strip；合法 ``""`` 触发既有
    空 id 跳过、不计数）；head 缺失/``None`` 同为
    未设、落 body id（body 自身同规则判定：缺失/
    ``None`` 未设不计数）；在场但非字符串的畸形值
    （head 或实际取用的 body，含 ``0``/``False``/
    ``[]``）逐取用 PAD 记录计数
    （``malformed_check3_pad_id_inputs``）并回退
    ``""``——触发既有空 id 跳过、整条 PAD 定义
    丢弃，不猜 id。调用方决定回退链：head 在场且
    非 ``None`` 时只判 head（畸形计一次、body 不读
    不计；合法 ``""`` 亦不落 body，与今日一致）；
    head 缺失/``None`` 时才判 body（双异常不双计）。
    跳过时同记录 num/layerId/plated 等字段未取用
    不计数（既有读序不变）。回退方向须明说：畸形
    焊盘定义消失后，合法链接在该封装桶内只能靠
    编号回退（by_number）或落空；同 id 焊盘在
    其他桶重复时，原本歧义而消失的链接可因全局
    唯一变为命中另一桶、铜面移位/恢复（间距
    安全侧多报）；焊盘 id 本就唯一时定义消失即
    铜面消失、全局唯一回退救不回——拆除字面量
    伪造 join（head ``123`` 对合法 ``"123"`` 段）
    的已披露代价，计数使导出方 bug 可见。重复
    记录逐条计数、同 id 后写覆盖不撤销先写取用。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_pad_id_inputs"] = \
            stats.get("malformed_check3_pad_id_inputs", 0) + 1
    return ""


def _line_id(value: object,
             stats: dict[str, int] | None = None) -> str:
    """LINE head ``id`` 严格判定（Round PY）。

    PCB 文档 LINE 分支在元素实际建成时取用（无网名、
    退化 a==b 的记录在此之前跳过、id 不读不计数；
    非铜层 LINE 仍建元素、照常取用）：返回值是
    ``Segment.primitive_id``，即 ``_exact_element_key``
    的精确去重身份，也原样进 finding 明细。此前
    ``str(rec.head.get("id", ""))`` 静默强制：畸形
    ``123`` 变 ``"123"``，与合法 ``"123"`` 的重合
    LINE 成精确重复、被静默去重丢弃（元素/island
    计数少一）；``["l1"]`` 变 ``"['l1']"`` 同理；
    假值畸形 ``0``/``False`` 变真值串 ``"0"``/
    ``"False"`` 成互异身份；显式 ``None`` 变
    ``"None"``（可与合法 ``"None"`` 去重合并），
    缺失却落 ``""`` 无名、去重豁免——两种未设形态
    后果不同，均无披露，finding 还把强制字面量当
    源文件原样披露。现与 Round PL-PX 同口径：只认
    字符串原样返回（不 strip，``" l1 "`` 与今日
    一致；合法 ``""`` 无名、不计数）；缺失/``None``
    同为未设、回退 ``""`` 不计数（无 body 回退，
    今日亦不读 body id；``"None"`` 是 ``str()``
    伪影、不是身份）；在场但非字符串的畸形值
    （含 ``0``/``False``/``[]``）逐取用 LINE 记录
    计数（``malformed_check3_line_id_inputs``）并
    回退 ``""`` 无名，不猜 id。无名元素去重豁免：
    此前被强制字面量吞掉的重合元素恢复保留
    （可见侧多报），两条畸形重合 LINE 亦双双
    保留、逐条计数。重复记录逐条计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_line_id_inputs"] = \
            stats.get("malformed_check3_line_id_inputs", 0) + 1
    return ""


def _via_id(value: object,
            stats: dict[str, int] | None = None) -> str:
    """VIA head ``id`` 严格判定（Round PY）。

    PCB 文档 VIA 分支在元素实际建成时取用（无网名、
    viaDiameter<=0 的记录在此之前跳过、id 不读
    不计数）：返回值是 ``Circle.primitive_id``，
    即 ``_exact_element_key`` 的精确去重身份，也
    原样进 finding 明细。此前
    ``str(rec.head.get("id", ""))`` 静默强制：畸形
    ``123`` 变 ``"123"``，与合法 ``"123"`` 的重合
    VIA 成精确重复、被静默去重丢弃；``["v1"]`` 变
    ``"['v1']"`` 同理；假值畸形 ``0``/``False`` 变
    真值串 ``"0"``/``"False"``；显式 ``None`` 变
    ``"None"``（可与合法 ``"None"`` 去重合并），
    缺失却落 ``""`` 无名、去重豁免——两种未设形态
    后果不同，均无披露。现与 Round PL-PX 同口径：
    只认字符串原样返回（不 strip；合法 ``""``
    无名、不计数）；缺失/``None`` 同为未设、回退
    ``""`` 不计数（无 body 回退，今日亦不读 body
    id）；在场但非字符串的畸形值（含 ``0``/
    ``False``/``[]``）逐取用 VIA 记录计数
    （``malformed_check3_via_id_inputs``）并回退
    ``""`` 无名，不猜 id。无名元素去重豁免：此前
    被强制字面量吞掉的重合元素恢复保留（可见侧
    多报），两条畸形重合 VIA 亦双双保留、逐条
    计数。重复记录逐条计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_via_id_inputs"] = \
            stats.get("malformed_check3_via_id_inputs", 0) + 1
    return ""


def _poly_id(value: object,
             stats: dict[str, int] | None = None) -> str:
    """POLY/POUR/FILL head ``id`` 严格判定（Round PY）。

    PCB 文档 POLY/POUR/FILL 分支在元素实际建成时
    取用（无网名、非铜层、path 解析不足 3 点的
    记录在此之前跳过、id 不读不计数）：返回值是
    ``Polygon.primitive_id``，即
    ``_exact_element_key`` 的精确去重身份（kind
    仍区分 POLY/POUR/FILL），也原样进 finding
    明细。此前 ``str(rec.head.get("id", ""))``
    静默强制：畸形 ``123`` 变 ``"123"``，与合法
    ``"123"`` 的同 kind 重合多边形成精确重复、被
    静默去重丢弃；``["p1"]`` 变 ``"['p1']"`` 同理；
    假值畸形 ``0``/``False`` 变真值串 ``"0"``/
    ``"False"``；显式 ``None`` 变 ``"None"``（可与
    合法 ``"None"`` 去重合并），缺失却落 ``""``
    无名、去重豁免——两种未设形态后果不同，均无
    披露。现与 Round PL-PX 同口径：只认字符串
    原样返回（不 strip；合法 ``""`` 无名、不
    计数）；缺失/``None`` 同为未设、回退 ``""``
    不计数（无 body 回退，今日亦不读 body id）；
    在场但非字符串的畸形值（含 ``0``/``False``/
    ``[]``）逐取用 POLY/POUR/FILL 记录计数
    （``malformed_check3_poly_id_inputs``，一键
    覆盖同分支三 kind）并回退 ``""`` 无名，不猜
    id。无名元素去重豁免：此前被强制字面量吞掉
    的重合元素恢复保留（可见侧多报），两条畸形
    重合多边形亦双双保留、逐条计数。重复记录
    逐条计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check3_poly_id_inputs"] = \
            stats.get("malformed_check3_poly_id_inputs", 0) + 1
    return ""


def _pad_polygon(center: Point, width: float, height: float,
                 angle_deg: float) -> tuple[Point, ...]:
    """把焊盘外形近似成以中心点旋转 ``angle_deg`` 的矩形（逆时针为正）。"""
    half_w, half_h = width / 2.0, height / 2.0
    if half_w <= 0 or half_h <= 0:
        return (center,)
    rad = math.radians(angle_deg)
    cosr, sinr = math.cos(rad), math.sin(rad)
    local = [(-half_w, -half_h), (half_w, -half_h),
             (half_w, half_h), (-half_w, half_h)]
    return tuple((center[0] + x * cosr - y * sinr,
                  center[1] + x * sinr + y * cosr) for x, y in local)


def _ellipse_polygon(center: Point, width: float, height: float,
                     angle_deg: float) -> tuple[Point, ...]:
    """椭圆 PAD 外轮廓采样多边形（Round TQ）。

    此前 ELLIPSE/ROUND 宽≠高时 ``_pad_element`` 整条返回
    None，椭圆（oval）焊盘铜皮对判定完全不可见、异网
    接触漏报。采样步数按长半轴弦高上限自适应（同 ARC
    口径 0.02 mil、封顶 8192），旋转口径同 RECT。
    """
    half_w, half_h = width / 2.0, height / 2.0
    if half_w <= 0 or half_h <= 0:
        return (center,)
    radius = max(half_w, half_h)
    steps = 72
    if radius > _ARC_MAX_SAGITTA_MIL:
        seg_rad = 2.0 * math.acos(
            max(-1.0, 1.0 - _ARC_MAX_SAGITTA_MIL / radius))
        if seg_rad > 0.0:
            steps = max(steps, int(math.ceil(
                2.0 * math.pi / seg_rad)))
    steps = min(steps, _ARC_MAX_STEPS)
    steps += (-steps) % 4  # 四象限轴端点必采样
    rad = math.radians(angle_deg)
    cosr, sinr = math.cos(rad), math.sin(rad)
    points = []
    for i in range(steps):
        t = 2.0 * math.pi * i / steps
        x, y = half_w * math.cos(t), half_h * math.sin(t)
        points.append((center[0] + x * cosr - y * sinr,
                       center[1] + x * sinr + y * cosr))
    return tuple(points)


def _pad_is_copper_free(pad: _PadDef) -> bool:
    """PAD 的钻孔是否已经吞掉全部铜面（几何上没有铜可以短路）。

    PAD 的 ``hole`` 是钻孔，外轮廓减去孔洞才是真实铜。圆形 PAD 若孔的短边
    已经不小于外径，则孔洞覆盖整个圆面，外圈铜环的宽度为零；矩形 PAD
    若孔的两个方向都达到或超过外形，同样没有铜。两类场景下把 PAD 仍当作
    实心/圆盘参与距离计算，会把穿过空洞的走线误报为接触。
    """
    if not pad.hole_width:
        return False
    shape = pad.shape.upper()
    if shape in ("ELLIPSE", "ROUND") and abs(pad.width - pad.height) <= EPS:
        return (pad.hole_min_diameter is not None
                and pad.hole_min_diameter >= pad.width - _TOUCH_EPS)
    if shape in ("ELLIPSE", "ROUND"):
        # 非圆椭圆（Round TQ）：孔两方向都达到外形才无铜，
        # 与 RECT 同口径；只吞一向时椭圆铜环仍在。
        return (pad.hole_width is not None
                and pad.hole_height is not None
                and pad.hole_width >= pad.width - _TOUCH_EPS
                and pad.hole_height >= pad.height - _TOUCH_EPS)
    if shape == "RECT":
        return (pad.hole_width is not None
                and pad.hole_height is not None
                and pad.hole_width >= pad.width - _TOUCH_EPS
                and pad.hole_height >= pad.height - _TOUCH_EPS)
    # 异形 / 槽形焊盘仍按既有“不猜外形”的保守口径处理。
    return False


_HEADS_WITH_ARC = frozenset(("ARC", "CARC"))
_ARC_SAMPLE_STEP_DEG = 5.0
# 弧采样弦高上限（mil，Round TM）：固定 5° 步长下弦高随半径
# 线性放大，r=10000 mil 时每段弦高约 9.5 mil——弧帽区元素
# 被假报 SHORT 或真接触漏报。现步长随半径自适应，弦高
# 压到 0.02 mil（远低于 6 mil 间距带），步数封顶防爆炸。
# 精度限定（Round TN，TM 交叉残留）：0.02 mil 保证只在
# 所需步数不超过封顶时成立；半径大到封顶绑定后弦高随
# 半径回升（约 r·(sweep/8192)²/8），超大弧帽区判定精度
# 相应退化，不宣称全半径恒定弦高。
_ARC_MAX_SAGITTA_MIL = 0.02
_ARC_MAX_STEPS = 8192


def _arc_samples(start: Point, end: Point, sweep_deg: float) -> list[Point]:
    """Return points on a circular arc from ``start`` to ``end``.

    The PCB path format stores ``startX startY ARC angle endX endY``; the
    angle is a signed sweep in degrees (counter-clockwise positive).  The
    radius is recovered from the chord and the sweep, and the circle centre
    is chosen on the correct side of the current tangent.  The caller keeps
    the preceding segment, so reusing its direction here is what makes a
    corner arc cheap and unambiguous to sample.
    """
    dx, dy = end[0] - start[0], end[1] - start[1]
    chord = math.hypot(dx, dy)
    if chord <= EPS:
        return []
    half = math.radians(sweep_deg) / 2.0
    denominator = abs(math.sin(half))
    if denominator <= 1e-12:
        return [end]
    radius = chord / (2.0 * denominator)
    tangent = math.atan2(dy, dx) - half
    if sweep_deg >= 0.0:
        center = (start[0] - radius * math.sin(tangent),
                  start[1] + radius * math.cos(tangent))
    else:
        center = (start[0] + radius * math.sin(tangent),
                  start[1] - radius * math.cos(tangent))
    start_angle = math.atan2(start[1] - center[1],
                             start[0] - center[0])
    steps = max(1, int(math.ceil(abs(sweep_deg) / _ARC_SAMPLE_STEP_DEG)))
    if radius > _ARC_MAX_SAGITTA_MIL:
        # 每段弦高 r(1-cos(seg/2)) <= 上限 => seg 上限反解。
        seg_rad = 2.0 * math.acos(
            max(-1.0, 1.0 - _ARC_MAX_SAGITTA_MIL / radius))
        if seg_rad > 0.0:
            steps = max(steps, int(math.ceil(
                abs(math.radians(sweep_deg)) / seg_rad)))
    steps = min(steps, _ARC_MAX_STEPS)
    points: list[Point] = []
    delta = math.radians(sweep_deg) / steps
    for step in range(1, steps + 1):
        angle = start_angle + delta * step
        points.append((center[0] + radius * math.cos(angle),
                       center[1] + radius * math.sin(angle)))
    # Force the exact endpoint; the last sampled point is otherwise only a
    # floating-point approximation generated by the trig formula.
    points[-1] = end
    return points


def _parse_polygon_rings(
        raw: object,
        stats: dict[str, int] | None = None) -> list[list[Point]]:
    """解析 path 全部环（Round TT）。

    V3 嵌套路径是多边形列表：此前只取首环，洞环
    与并列岛环整段丢弃（落洞内假报、岛铜不可见
    漏报）。现逐环解析，分类（外环/洞环/岛）由
    调用方按包含深度判。单环平坦形态返回一环。
    """
    if not isinstance(raw, list) or not raw:
        return []
    if isinstance(raw[0], list):
        rings = []
        for item in raw:
            ring = _parse_single_ring(item, stats)
            if ring:
                rings.append(ring)
        return rings
    ring = _parse_single_ring(raw, stats)
    return [ring] if ring else []


def _parse_polyline(raw: object,
                    stats: dict[str, int] | None = None) -> list[Point] | None:
    """解析简单闭合多边形 path（首环，兼容入口）。

    ``ARC`` / ``CARC`` 段按“起点、角度、端点”采样制成折线；``C``
    等其他曲线仍不采样，因此该函数不会把未支持的曲线静默当成
    零长度直线。``stats`` 为可选 out-param：path/ARC 数值 token
    的畸形值按 token 逐个计数披露（Round OL），畸形回退既有
    默认 0.0。多环全量入口见 ``_parse_polygon_rings``。
    """
    rings = _parse_polygon_rings(raw, stats)
    return rings[0] if rings else None


def _parse_single_ring(raw: object,
                       stats: dict[str, int] | None = None
                       ) -> list[Point] | None:
    if not isinstance(raw, list) or not raw:
        return None
    if isinstance(raw[0], list):
        return None
    if len(raw) < 4:
        return None
    points: list[Point] = []
    # 矩形快捷写法 R 会给出 x,y,width,height,rot；当前只用角点，
    # 其余曲线指令不做无损近似。
    if raw and raw[0] == "R":
        if len(raw) >= 7:
            x = _polyline_token(raw[1], stats)
            y = _polyline_token(raw[2], stats)
            w = _polyline_token(raw[3], stats)
            h = _polyline_token(raw[4], stats)
            rot = _polyline_token(raw[5], stats)
            pts = _pad_polygon((x, y), w, h, rot)
            if len(pts) >= 3:
                return list(pts)
        return None
    if raw and not isinstance(raw[0], (int, float)):
        i = 1 if raw[0] in ("M", "L", "ARC", "CARC", "C") else 0
    else:
        i = 0
    x = _polyline_token(raw[i], stats) if i < len(raw) else 0.0
    y = (_polyline_token(raw[i + 1], stats)
         if i + 1 < len(raw) else 0.0)
    points.append((x, y))
    i += 2
    while i + 1 < len(raw):
        token = raw[i]
        if token == "L":
            i += 1
            if i + 1 >= len(raw):
                break
            points.append((_polyline_token(raw[i], stats),
                           _polyline_token(raw[i + 1], stats)))
            i += 2
            continue
        if token in ("ARC", "CARC"):
            # ``start arc-angle endX endY``：角度固定当前切线的净转角。
            # 先从当前历史点采样整段弧，再落地记录中的精确端点；
            # 若弧参数不完整，则保持已经采集的折线并停止。
            if i + 3 >= len(raw):
                break
            arc_angle = _polyline_token(raw[i + 1], stats)
            arc_end = (_polyline_token(raw[i + 2], stats),
                       _polyline_token(raw[i + 3], stats))
            arc_points = _arc_samples(points[-1], arc_end, arc_angle)
            # 整圆 ARC（Round TQ）：转角为 360° 整数倍时
            # 起终点重合、半径无从由弦长恢复（弦长为零），
            # 此前整段弧静默丢失、整圆浇铜外框不可见且
            # 零披露。不猜半径，计数披露动态键；弦长
            # 非零的整倍转角与几何不一致同计、按弦落地。
            if arc_angle and abs(
                    arc_angle / 360.0
                    - round(arc_angle / 360.0)) <= 1e-9 \
                    and stats is not None:
                stats["unsupported_full_circle_arc_inputs"] = \
                    stats.get(
                        "unsupported_full_circle_arc_inputs", 0) + 1
            if arc_points:
                points.extend(arc_points)
            else:
                points.append(arc_end)
            i += 4
            continue
        if token == "C":
            break
        # 隐式坐标对：剩余 token 均按数值位置严格判定（畸形计数并
        # 回退既有默认 0.0，同合法零值几何；未知字符串不再静默截断
        # 反而漏披露）。
        points.append((_polyline_token(token, stats),
                       _polyline_token(raw[i + 1], stats)))
        i += 2
        continue
    # 去重
    out: list[Point] = []
    for p in points:
        if not out or _dist(p, out[-1]) > EPS:
            out.append(p)
    # A path that returns exactly to its starting point must remain a closed
    # polygon; storing the repeated vertex as an extra zero-length edge would
    # make later segment/index code see a phantom segment.
    if len(out) >= 2 and _dist(out[-1], out[0]) <= EPS:
        out.pop()
    return out if len(out) >= 2 else None


def _polygon_collinear(points: Sequence[Point]) -> bool:
    """全部顶点共线（零面积细缝）：无铜面，不应当零宽线判短路。

    自交 bowtie 两叶面积抵消但顶点不共线，不在此列，仍按
    奇偶规则判叶内铜（Round TI pin）。
    """
    if len(points) < 3:
        return True
    origin = points[0]
    far = max(points, key=lambda q: _dist(origin, q))
    span = _dist(origin, far)
    if span <= EPS:
        return True
    return all(abs(_cross(origin, far, q)) <= EPS * span
               for q in points)


class _Model:
    def __init__(self, elements: list) -> None:
        self.elements = elements


def _pad_copper_layers(layer_id: int | None, plated: bool,
                       copper_layers: set[int]) -> tuple[int, ...]:
    """返回焊盘覆盖的物理铜层。

    ``MULTI`` (12) 是多层通孔的选择位；若 PAD 明确 ``plated=True``，它
    贯穿 PCB 的铜层，按全部铜层参与判定。非电镀孔没有铜，不返回铜层。
    层号 1 / 2 / 15 / 16 等才是一层物理铜。
    """
    if plated and layer_id == 12 and copper_layers:
        return tuple(sorted(copper_layers))
    if layer_id is not None and layer_id in copper_layers:
        return (layer_id,)
    return ()


def _pad_element(net: str, pad: _PadDef, comp: _Component,
                 copper_layers: tuple[int, ...], pad_id: str) -> Segment | Circle | Polygon | None:
    """把一个 PAD 定义落到画布，并按其外形选最小的几何基元。"""
    if not pad.plated or not (pad.width > 0 and pad.height > 0):
        return None
    local = (-pad.center_x if comp.mirror else pad.center_x,
             pad.center_y)
    rad = math.radians(comp.angle)
    cosr, sinr = math.cos(rad), math.sin(rad)
    center = (comp.x + local[0] * cosr - local[1] * sinr,
              comp.y + local[0] * sinr + local[1] * cosr)
    layers = _pad_copper_layers(pad.layer, pad.plated, set(copper_layers))
    if _pad_is_copper_free(pad):
        # 孔径等于甚至超过外轮廓：外圈铜环为零，没有可短路的铜面。
        return None
    shape = pad.shape.upper()
    if shape in ("ELLIPSE", "ROUND") and abs(pad.width - pad.height) <= EPS:
        # 圆形 / 正圆焊盘；矩形外接口径会把方位角 45° 的角点算进去，
        # 导致与远处平面之间出现并不存在的接触。这里直接用圆半径。
        # 有钻孔的电镀 PAD 是铜环而非实心圆盘；孔中心可以让异网线
        # 穿过而不短路。SLOT 只采短边，属于保守近似。
        hole_radius = ((pad.hole_min_diameter or 0.0) / 2.0
                       if pad.hole_min_diameter else 0.0)
        return Circle(net, center, pad.width / 2.0, pad.layer,
                      pad_id, "PAD", layers, hole_radius=hole_radius)
    if shape in ("ELLIPSE", "ROUND"):
        # 非圆椭圆（Round TQ）：此前整条丢弃铜皮不可见。
        # 采样多边形进判定；钻孔不挖洞同 RECT 口径
        # （孔吞全铜已由 _pad_is_copper_free 先行排除）。
        poly = _ellipse_polygon(center, pad.width, pad.height,
                                comp.angle + pad.angle)
        if len(poly) >= 3:
            return Polygon(net, poly, pad.layer,
                           pad_id, "PAD", layers)
        return None
    if shape == "RECT":
        poly = _pad_polygon(center, pad.width, pad.height,
                            comp.angle + pad.angle)
        if len(poly) >= 3:
            return Polygon(net, poly, pad.layer,
                           pad_id, "PAD", layers)
        return None
    # NGON / POLY / 其他异形焊盘：不猜外形，宁可不判，也不把未知形状当成
    # 最大内切圆或外接矩形（后者会虚增 SHORT 面积）。
    return None


def _resolve_pad_link(link: _PadLink, components: dict[str, _Component],
                      footprint_pads: dict[str, dict[str, _PadDef]],
                      component_footprints: dict[str, str],
                      unqualified_pads: dict[str, _PadDef]) -> tuple[_Component, _PadDef] | None:
    """按封装文档 UUID → PAD id / pad number 的顺序解析 PAD_NET。"""
    comp = components.get(link.component_id)
    if comp is None:
        return None
    pad_maps: list[dict[str, _PadDef]] = []
    footprint_id = link.footprint_id or component_footprints.get(link.component_id)
    if footprint_id:
        pads = footprint_pads.get(footprint_id)
        if pads:
            pad_maps.append(pads)
    # 兼容没有 Footprint ATTR 的旧源文件：只在该 PAD id 全局唯一时采用。
    if link.pad_id and not pad_maps:
        matches = [pads for pads in footprint_pads.values()
                  if link.pad_id in pads]
        if len(matches) == 1:
            pad_maps.extend(matches)
    if not pad_maps:
        pad = unqualified_pads.get(link.pad_id)
        if pad is not None:
            return comp, pad
        if link.pad_id:
            matches = [pads[link.pad_id] for pads in footprint_pads.values()
                       if link.pad_id in pads]
            if len(matches) == 1:
                return comp, matches[0]
        return None
    for pads in pad_maps:
        if link.pad_id in pads:
            return comp, pads[link.pad_id]
    # PAD id 对不上时，封装内按 pad number 找（仍限定在同一 footprint）。
    for pads in pad_maps:
        by_number = [p for p in pads.values() if p.number == link.number]
        if len(by_number) == 1:
            return comp, by_number[0]
    return None


def _exact_element_key(element) -> tuple | None:
    """Exact-identity key for one loaded element, or ``None`` if unnamed.

    Two elements are exact duplicates only when ``primitive_id`` (non-empty),
    kind, net, layer, covered layers, and the full unrounded geometry
    signature all match: segment endpoints (order-free) + width, circle
    center + radius + hole radius, or polygon points canonicalized over
    rotation/reversal.  Center/layer/size alone would also collapse e.g. a
    segment rotated about its center, so they are not sufficient.  A
    distinct ``primitive_id`` at identical geometry (coincident primitive)
    keeps a distinct key and is never collapsed here; an empty id proves
    nothing about identity, so unnamed elements are never collapsed.
    """
    if not element.primitive_id:
        return None
    if isinstance(element, Segment):
        geometry = (tuple(sorted((element.a, element.b))), element.width)
    elif isinstance(element, Circle):
        geometry = (element.center, element.radius, element.hole_radius)
    elif isinstance(element, Polygon):
        points = list(element.points)
        variants = []
        for seq in (points, list(reversed(points))):
            variants.extend(tuple(seq[k:] + seq[:k])
                            for k in range(len(seq)))
        geometry = (min(variants) if variants else (),
                    tuple(sorted(
                        tuple(sorted(hole))
                        for hole in element.holes)))
    else:  # pragma: no cover - load only builds the three shapes above
        return None
    return (element.primitive_id, element.kind, element.net, element.layer,
            tuple(sorted(set(element.layers))), geometry)


def _dedup_exact_elements(elements: Sequence) -> list:
    """Collapse exact-duplicate elements, keeping first occurrence order.

    Repeated source rows (LINE/VIA/POLY/POUR/FILL records, or repeated
    ``PAD_NET`` links expanding the same pad) otherwise enter the element
    list once per row: findings already dedup at emission (Round MY), but
    element counts and copper-island ``island_size`` counted rows, not
    physical primitives.  Exact duplicates share kind/net/layers/geometry,
    so removing later copies cannot change any pair's clearance, finding
    kind, HARD/WARN level, or net pair, nor island label sets; coincident
    distinct-id primitives and unnamed elements are retained untouched.
    """
    seen: set[tuple] = set()
    kept = []
    for element in elements:
        key = _exact_element_key(element)
        if key is not None:
            if key in seen:
                continue
            seen.add(key)
        kept.append(element)
    return kept


def _load_elements(path: str | Path,
                   stats: dict[str, int] | None = None) -> list:
    path = Path(path)
    components: dict[str, _Component] = {}
    footprint_pads: dict[str, dict[str, _PadDef]] = {}
    unqualified_pads: dict[str, _PadDef] = {}
    component_footprints: dict[str, str] = {}
    pad_links: list[_PadLink] = []
    # 层表预扫（Round TK）：铜层集合须与记录顺序无关。此前
    # copper_ids 随流增补，LAYER 记录之前的 POUR 被入场门
    # 静默丢弃、VIA 只覆盖已见铜层，异网重叠静默漏报
    # SHORT（合成证明：POUR 在 LAYER 前整层丢失、VIA 在
    # BOTTOM 定义前对底铜走线零 finding）。预扫不计数
    # （stats=None），主循环 LAYER 分支照常逐条计数披露。
    # 同 id 重复定义：后写显式类型胜（TOP 后改 TOP_SILK
    # 不再是铜，此前 copper_ids 只增不减仍按铜判定）；
    # 畸形/未设（""）不撤销既有资格（Round PN 口径不变）。
    # layerType 大小写/首尾空白归一（"top" 此前非铜：
    # POUR 被门丢、LINE 却经 layer 回退照常判定，口径分裂）。
    layer_types: dict[int, str] = {}
    _scan_doc = ""
    for _rec in iter_records(path):
        if _rec.type == "DOCHEAD":
            _scan_doc = _doc_type(_rec.body.get("docType"))
            continue
        # DOCHEAD 位置无关（Round TL，TK 交叉残留）：LAYER 在
        # PCB DOCHEAD 之前此前被预扫跳过，丝印层经 layer 回退
        # 按铜判定假报 SHORT。首个 DOCHEAD 之前的 LAYER 与
        # PCB 文档内同收；显式非 PCB 文档（FOOTPRINT 等）内
        # 的 LAYER 仍排除，不污染层表。
        if _rec.type != "LAYER" or _scan_doc not in ("", "PCB"):
            continue
        _refs = _json_id(_rec.head.get("id"))
        try:
            _lid = int(_refs[-1]) if _refs else _layer_id(
                _rec.body.get("layerId"), unset=0, fallback=0)
        except (TypeError, ValueError, IndexError, OverflowError):
            _lid = _layer_id(_rec.body.get("layerId"),
                             unset=0, fallback=0)
        _ltype = _layer_type(_rec.body.get("layerType")) \
            .strip().upper()
        if _ltype:
            layer_types[_lid] = _ltype
    copper_ids: set[int] = {lid for lid, lt in layer_types.items()
                            if lt in ("TOP", "BOTTOM", "SIGNAL")}
    elements: list = []
    doc_type = ""
    doc_uuid = ""
    for rec in iter_records(path, stats):
        kind = rec.type
        body = rec.body
        if kind == "DOCHEAD":
            doc_type = _doc_type(body.get("docType"), stats)
            doc_uuid = _doc_uuid(body.get("uuid"), stats) \
                if doc_type == "FOOTPRINT" else ""
            continue
        if kind == "COMPONENT" and doc_type == "PCB":
            # head id 在场且非 None 时只判 head（畸形计
            # head 一次、不读 body id，Round PX）；head
            # 缺失/None 视为未设，落 body id（自身按同
            # 规则判定）。回退 "" 与合法空键同存
            # components[""]，不新增空 id 跳过。
            if "id" in rec.head and rec.head.get("id") is not None:
                component_id = _component_id(rec.head.get("id"), stats)
            else:
                component_id = _component_id(body.get("id"), stats)
            try:
                # 先全部求值再决定入表：x/y/angle/mirror 计数口径
                # 与 RS 前逐字不变。任一坐标已计数畸形/超界（None）
                # 则整器件不入 components 表（Round RS），其
                # PAD_NET 链接随之不可解析、不进几何，避免回退
                # 0.0 搬原点造假 SHORT/SPACING。同 id 既有合法
                # 记录不被畸形行覆盖（此前畸形行以原点位置覆盖）。
                comp_x = _component_position(body.get("x"), stats)
                comp_y = _component_position(body.get("y"), stats)
                # 只对回退链实际取用的值严格判定并计数，不双计：
                # angle 在场时 rotation 不读，isMirror 在场时
                # mirror 不读（既有链语义不变）。
                comp_angle = _transform_angle(
                    body.get("angle", body.get("rotation", 0)), stats,
                    bound=_COORDINATE_BOUND)
                comp_mirror = _transform_mirror(
                    body.get("isMirror", body.get("mirror", False)),
                    stats)
                if comp_x is not None and comp_y is not None:
                    components[component_id] = _Component(
                        x=comp_x, y=comp_y, angle=comp_angle,
                        mirror=comp_mirror)
            except (TypeError, ValueError, OverflowError):
                # 构造失败（含超大 int 的 OverflowError）的畸形
                # COMPONENT 行整行丢弃：不静默，逐行计数披露。
                if stats is not None:
                    stats["malformed_check3_component_inputs"] = \
                        stats.get("malformed_check3_component_inputs", 0) + 1
            continue
        if kind == "ATTR" and doc_type == "PCB":
            # Footprint 是“元件实例 → 封装文档”的链接。本 fixture 的 value
            # 是 FOOTPRINT 块的 uuid；保留原始字符串，解析时按 uuid 查。
            parent = _attr_parent_id(body.get("parentId"), stats)
            key = _attr_key(body.get("key"), stats).strip().lower()
            if parent and key in ("footprint", "footprintuuid", "footprintid"):
                value = _attr_value(body.get("value"), stats).strip()
                if value:
                    component_footprints[parent] = value
            continue
        if kind == "PAD":
            # head id 在场且非 None 时只判 head（畸形计
            # head 一次、不读 body id，Round PX）；head
            # 缺失/None 视为未设，落 body id（自身按同
            # 规则判定）。回退 "" 触发既有空 id 跳过。
            if "id" in rec.head and rec.head.get("id") is not None:
                primitive_id = _pad_id(rec.head.get("id"), stats)
            else:
                primitive_id = _pad_id(body.get("id"), stats)
            if not primitive_id:
                continue
            default_pad = body.get("defaultPad")
            if not isinstance(default_pad, dict):
                default_pad = {}
            width = _pad_size(default_pad.get("width"), stats)
            height = _pad_size(default_pad.get("height"), stats)
            hole = body.get("hole")
            hole_diameter = None
            hole_min_diameter = None
            hole_width = None
            hole_height = None
            if isinstance(hole, dict) and hole.get("width") is not None:
                hole_width = _pad_hole_size(hole.get("width"), stats)
                hole_diameter = hole_width
                hole_min_diameter = hole_width
                if hole.get("height") is not None:
                    hole_height = _pad_hole_size(hole.get("height"), stats)
                    hole_min_diameter = min(hole_min_diameter, hole_height)
            # PAD 定义在读取时即消费 layerId（与 center/size 同口径）；
            # 畸形回退未设 None（此前垃圾值经 0 归一化亦为 None）。
            layer_id = _layer_id(body.get("layerId"), stats,
                                 unset=None, fallback=None)
            if layer_id == 0:
                layer_id = None
            # 先全部求值再决定入表（Round RT）：各字段计数口径与
            # 改前逐字不变；任一中心坐标已计数畸形/超界（None）
            # 则整 pad 定义不入表，PAD_NET 链接不可解析、不进
            # 几何，避免回退 0.0 搬器件原点造假 SHORT。封装
            # 模板共享时一处畸形波及全部实例同失该 pad；同 id
            # 既有合法定义不被畸形行覆盖（此前以原点中心覆盖）。
            center_x = _pad_center(body.get("centerX"), stats)
            center_y = _pad_center(body.get("centerY"), stats)
            pad_angle = _pad_angle(body.get("padAngle"), stats)
            pad_number = _pad_num(body.get("num"), stats)
            pad_plated = _pad_plated(body.get("plated"), stats)
            pad_shape = _pad_type(default_pad.get("padType"), stats)
            if center_x is None or center_y is None:
                continue
            pad = _PadDef(
                center_x=center_x,
                center_y=center_y,
                width=width,
                height=height,
                # Only ``padAngle`` is the pad's own rotation. Real source
                # pads also carry a ``relativeAngle`` (90 here), but adding
                # it doubles the corner rotation of pads whose width is
                # already the narrow edge: a 7.874 mil wide / 26.181 mil
                # high pad at a 0.5 mm pitch would become 26.181 mil wide
                # and overlap its neighbour. Pads in the same footprint with
                # relativeAngle null and with 90 share identical width /
                # height and adjacent geometry; treating it as a rotation
                # makes them collide. Keep the absolute pad angle only.
                angle=pad_angle,
                layer=layer_id,
                number=pad_number,
                plated=pad_plated,
                hole_diameter=hole_diameter,
                hole_min_diameter=hole_min_diameter,
                hole_width=hole_width,
                hole_height=hole_height,
                shape=pad_shape,
            )
            # PAD 图元实际归封装文档所有。没有 DOCHEAD uuid 的异常源文件
            # 仍放在匿名桶里，后续只有“全局 ID 唯一”时才会采用。
            if doc_type == "FOOTPRINT":
                footprint_pads.setdefault(doc_uuid, {})[primitive_id] = pad
            else:
                unqualified_pads[primitive_id] = pad
            continue
        if doc_type != "PCB":
            continue
        if kind == "LAYER":
            refs = _json_id(rec.head.get("id"))
            # head refs 在场时 body layerId 不取用、亦不计数；仅回退
            # 到 body 时才严格判定，畸形/未设均回退既有默认 0。
            try:
                layer_id = int(refs[-1]) if refs else _layer_id(
                    body.get("layerId"), stats, unset=0, fallback=0)
            except (TypeError, ValueError, IndexError):
                layer_id = _layer_id(body.get("layerId"), stats,
                                     unset=0, fallback=0)
            # 层表已预扫（Round TK）：此处只逐条计数披露，
            # 不再随流增补 copper_ids。
            _layer_type(body.get("layerType"), stats)
            continue
        if kind == "PAD_NET":
            parts = _json_id(rec.head.get("id"))
            if len(parts) >= 4:
                pad_id = _pad_net_pad_id(parts[3], stats)
                if pad_id:
                    component_id = _pad_net_component_id(parts[1], stats)
                    pad_links.append(_PadLink(
                        component_id=component_id,
                        number=_pad_net_number(parts[2], stats),
                        pad_id=pad_id,
                        net=_pad_net_net(body.get("padNet"), stats),
                        footprint_id=component_footprints.get(component_id),
                    ))
            continue
        if kind == "LINE":
            net = _net_name(body.get("netName"), stats)
            if not net:
                continue
            a = (_line_endpoint(body.get("startX"), stats),
                 _line_endpoint(body.get("startY"), stats))
            b = (_line_endpoint(body.get("endX"), stats),
                 _line_endpoint(body.get("endY"), stats))
            # layerId/width 在端点之后读：零长 LINE 此前整条
            # 静默丢弃，但 width>0 的零长线是直径=width 的铜点
            # （Gerber 圆头描点），异网铜压上会静默漏报 SHORT
            # （Round TI 合成证明：近零长 0.001 报 SHORT、恰
            # 零长不报）。现零长且 width>0 按圆铜点入模；
            # width<=0/未设仍无铜丢弃。畸形回退既有垃圾值
            # 默认 0（非铜层），未设为 None。
            layer_i = _layer_id(body.get("layerId"), stats,
                                unset=None, fallback=0)
            layers = (layer_i,) if layer_i in copper_ids else ()
            width = _line_width(body.get("width"), stats)
            if layer_i in layer_types and layer_i not in copper_ids:
                # 已知非铜层（丝印等）带网 LINE 此前经 layer
                # 回退参与判定、同层异网假报 SHORT，与 POLY
                # 入场门口径分裂（Round TK 合成证明）。层表
                # 未知层（无 LAYER 表的旧档）维持回退判定，
                # 不整档丢铜。width 已读计数、id 不读，
                # 与 POLY 门同口径。
                continue
            if a == b:
                if width > 0:
                    elements.append(Circle(
                        net, a, width / 2.0, layer_i,
                        _line_id(rec.head.get("id"), stats),
                        "LINE", layers))
                continue
            elements.append(Segment(net, a, b, layer_i,
                                    _line_id(rec.head.get("id"), stats),
                                    "LINE", layers,
                                    width))
        elif kind == "VIA":
            net = _net_name(body.get("netName"), stats)
            if not net:
                continue
            diameter = _via_diameter(body.get("viaDiameter"), stats)
            if diameter <= 0:
                continue
            # 先全部求值再决定入模（Round RU）：计数逐坐标不变；
            # 任一中心已计数畸形/超界（None）整 via 跳过，不回退
            # 0.0 搬原点造假 SHORT；id 随之不读、不计数。
            center_x = _via_center(body.get("centerX"), stats)
            center_y = _via_center(body.get("centerY"), stats)
            if center_x is None or center_y is None:
                continue
            center = (center_x, center_y)
            # 目前 EDA 记录没有可靠的盲孔/埋孔层字段；VIA 按贯穿铜柱处理，
            # 覆盖全部铜层。不得的 blind/buried via 以后另行建模。
            layers = tuple(sorted(copper_ids))
            elements.append(Circle(net, center, diameter / 2.0, None,
                                   _via_id(rec.head.get("id"), stats),
                                   "VIA", layers))
        elif kind in ("POLY", "POUR", "FILL"):
            net = _net_name(body.get("netName"), stats)
            if not net:
                continue
            # layerId 是 POLY/POUR/FILL 的入场门（非铜层即丢弃）：
            # 畸形回退既有垃圾值默认 0 被门丢弃，但仍计数披露
            # （与 Round OO VIA holeDiameter 同口径）；无网名记录
            # 在此之前已跳过，不计数。未设为 None，同样不过门。
            layer_i = _layer_id(body.get("layerId"), stats,
                                unset=None, fallback=0)
            # POUR 是声明铺铜意图的平面；FILL 只有带网络名且落在真实铜层时
            # 才把它当作铜皮。空网名的 FILL（多落在焊盘描画层 50/51）不是网络图元。
            if layer_i not in copper_ids:
                continue
            rings = _parse_polygon_rings(body.get("path"), stats)
            valid = [ring for ring in rings
                     if len(ring) >= 3
                     and not _polygon_collinear(ring)]
            # 部分退化环计数（Round TU，TT 交叉残留）：
            # 多环中部分环退化（<3 点/全共线）此前
            # 随 valid 过滤静默丢弃、只在全部退化时
            # 计一条。现逐退化环计入同一动态键，有
            # 效环照常进几何；无环 path 不计。
            if stats is not None and len(valid) < len(rings):
                stats["malformed_degenerate_polygon_inputs"] = \
                    stats.get(
                        "malformed_degenerate_polygon_inputs",
                        0) + (len(rings) - len(valid))
            # 重复环去重（Round TU）：同一环重复出现
            # （含旋转起点/反向/闭合点变体）此前按
            # 包含深度互判——重复外环两环深度皆奇
            # 整铜消失、重复洞环深度变偶成铜假报。
            # 按规范签名只留首环，奇偶分类口径不变。
            seen_ring_keys: set[tuple] = set()
            deduped: list = []
            for ring in valid:
                trimmed = ring[:-1] if len(ring) > 3 \
                    and ring[0] == ring[-1] else ring
                key = _polygon_key(tuple(trimmed))
                if key in seen_ring_keys:
                    continue
                seen_ring_keys.add(key)
                deduped.append(ring)
            valid = deduped
            # 相交多环披露（Round TW）：环边严格交叉
            # 的环对包含深度分类不可靠（部分重叠环
            # 按并集铜判、口径不变），此前零披露；
            # 现逐对计动态键。嵌套/共享边/共顶点
            # 不计。
            if stats is not None and len(valid) > 1:
                crossing_pairs = sum(
                    1 for i in range(len(valid))
                    for j in range(i + 1, len(valid))
                    if _rings_properly_cross(
                        valid[i], valid[j]))
                if crossing_pairs:
                    stats["intersecting_polygon_ring_inputs"] = \
                        stats.get(
                            "intersecting_polygon_ring_inputs",
                            0) + crossing_pairs
            if valid:
                # 多环分类（Round TT）：包含深度偶数环
                # 为外环（并列岛各自成元素）、奇数环为
                # 其最近外环祖先的洞环；此前只取首环，
                # 洞内异网假报、岛铜漏报。单环口径不变。
                poly_id = _poly_id(rec.head.get("id"), stats)

                def ring_depth(index: int) -> int:
                    return sum(
                        1 for other, ring in enumerate(valid)
                        if other != index
                        and _ring_contains_all(
                            valid[index], ring))

                depths = [ring_depth(i) for i in range(len(valid))]
                # 洞环只挂最近偶深度祖先（Round TV，
                # TU 交叉残留）：四层嵌套岛洞此前按
                # depth+1 过滤，严格嵌套时等价；环
                # 相交/多父时同一洞环可双挂外环与岛
                # 环，岛洞内异网假 SHORT、岛铜重复
                # HARD。现逐洞环在包含它的偶深度环
                # 中取深度最大者（同深度取面积最小
                # 者），只挂一处。
                def ring_area(index: int) -> float:
                    pts = valid[index]
                    return abs(sum(
                        pts[i][0] * pts[(i + 1) % len(pts)][1]
                        - pts[(i + 1) % len(pts)][0] * pts[i][1]
                        for i in range(len(pts)))) / 2.0

                holes_by_parent: dict[int, list[int]] = {}
                for hole_index in range(len(valid)):
                    if not depths[hole_index] % 2:
                        continue
                    parents = [
                        index for index in range(len(valid))
                        if not depths[index] % 2
                        and _ring_contains_all(
                            valid[hole_index], valid[index])]
                    if not parents:
                        continue
                    parent = min(
                        parents,
                        key=lambda index: (
                            -depths[index], ring_area(index)))
                    holes_by_parent.setdefault(
                        parent, []).append(hole_index)
                for index, ring in enumerate(valid):
                    if depths[index] % 2:
                        continue
                    holes = tuple(
                        tuple(valid[hole_index])
                        for hole_index
                        in holes_by_parent.get(index, ()))
                    elements.append(Polygon(
                        net, tuple(ring), layer_i, poly_id,
                        kind, (layer_i,), holes=holes))
            # 全部退化时 valid 为空、整条不进几何，
            # 计数已在上方逐环计入（Round TI/TU）。

    # ---- 焊盘：按封装 → PAD 图元 → 网络的顺序同步到画布 ----
    for link in pad_links:
        if not link.net:
            continue
        pair = _resolve_pad_link(link, components, footprint_pads,
                                 component_footprints, unqualified_pads)
        if pair is None:
            continue
        comp, pad = pair
        poly = _pad_element(link.net, pad, comp, tuple(sorted(copper_ids)), link.pad_id)
        if poly is not None:
            elements.append(poly)
    # Repeated rows/links are one physical primitive, not several; see
    # _dedup_exact_elements.  Coincident distinct-id primitives stay.
    return _dedup_exact_elements(elements)


def _element_layer_set(element) -> frozenset[int] | None:
    """元素覆盖的单层或多层物理铜层；``None`` 表示源记录没有给出层。"""
    layers = getattr(element, "layers", ())
    if layers:
        return frozenset(layers)
    layer = getattr(element, "layer", None)
    if layer is None:
        return None
    return frozenset((layer,))


def _layers_compatible(a, b) -> bool:
    """两个几何元素有没有同一物理铜层。

    多层通孔 / 加铜过孔用 ``layers`` 显式列出全部覆盖铜层；单层元素只带
    一个 ``layer``。某一侧完全未知层（``None``）时保持兼容，按“无法证明
    异层”处理，避免对缺层记录的旧源文件静默判死。
    """
    la = _element_layer_set(a)
    lb = _element_layer_set(b)
    if la is None or lb is None:
        return True
    return bool(la & lb)


def _line_half_width(element) -> float:
    """LINE 单侧铜半宽（mil）。

    ``Segment.width`` 为 0 只表示源记录没有给宽度；这类记录仍按零宽度
    中心线参与判定，避免把字段缺失伪装成无限细的铜皮。
    """
    return max(0.0, float(element.width)) / 2.0


def _element_bbox(element) -> tuple[float, float, float, float]:
    """返回 ``(min_x, min_y, max_x, max_y)`` 的几何包围盒。

    LINE 的包围盒包含半宽铜皮；这只用于候选粗筛，最终仍由精确距离函数
    判定。只按中心线包围盒会漏掉“中心线距阈值稍远、但宽线铜皮已接触”
    的宽线，因此这里围绕中心线、外扩一个半宽。
    """
    if isinstance(element, Segment):
        half = _line_half_width(element)
        xs = (min(element.a[0], element.b[0]) - half,
              max(element.a[0], element.b[0]) + half)
        ys = (min(element.a[1], element.b[1]) - half,
              max(element.a[1], element.b[1]) + half)
    elif isinstance(element, Circle):
        cx, cy = element.center
        xs = (cx - element.radius, cx + element.radius)
        ys = (cy - element.radius, cy + element.radius)
    else:
        if not element.points:
            # 空多边形无铜：包围盒退化为原点点盒，精确距离
            # 恒 inf 不产生 finding；此前 min() 空序列裸崩。
            return (0.0, 0.0, 0.0, 0.0)
        xs = tuple(p[0] for p in element.points)
        ys = tuple(p[1] for p in element.points)
    return (min(xs), min(ys), max(xs), max(ys))


def _bbox_gap(a, b) -> float:
    """两个包围盒在 x/y 方向的最小欧氏间隔；重叠时为 0。"""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)


def _candidate_indices(elements: Sequence, threshold: float) -> list[set[int]]:
    """返回每个元素的候选近邻下标集（粗筛，返回后仍做精确距离）。

    统一网格按包围盒分桶；跨度远大于一个阈值单元的大元素（铺铜
    多边形、长走线）单独放在 ``large`` 列表里，避免一个大包围盒
    插入成千个网格单元。查询时对每个元素扫描它包围盒外扩一个
    ``threshold`` 范围内的网格单元，并补上所有大元素；后续仍用精确
    几何距离判定，因此不会因分桶漏掉候选。
    """
    if not elements:
        return []
    cell = max(1.0, float(threshold))
    buckets: dict[tuple[int, int], list[int]] = {}
    large: list[int] = []
    boxes = [_element_bbox(element) for element in elements]
    for i, box in enumerate(boxes):
        width = box[2] - box[0]
        height = box[3] - box[1]
        # 一个横向很长的细走线只有几十个单元，直接入桶更省；只有
        # 真正的大面积多边形（铺铜 / 大块 FILL）才进 large 列表。
        cells_covered = (max(1, math.ceil(width / cell))
                         * max(1, math.ceil(height / cell)))
        if cells_covered > 1024:
            large.append(i)
            continue
        x0 = math.floor(box[0] / cell)
        x1 = math.floor(box[2] / cell)
        y0 = math.floor(box[1] / cell)
        y1 = math.floor(box[3] / cell)
        for ix in range(x0, x1 + 1):
            for iy in range(y0, y1 + 1):
                buckets.setdefault((ix, iy), []).append(i)
    large_set = set(large)
    candidates: list[set[int]] = []
    for i, box in enumerate(boxes):
        found: set[int] = set()
        x0 = math.floor((box[0] - threshold) / cell)
        x1 = math.floor((box[2] + threshold) / cell)
        y0 = math.floor((box[1] - threshold) / cell)
        y1 = math.floor((box[3] + threshold) / cell)
        for ix in range(x0, x1 + 1):
            for iy in range(y0, y1 + 1):
                found.update(buckets.get((ix, iy), ()))
        found.difference_update(large_set)
        if large:
            found.update(large)
        found.discard(i)
        candidates.append(found)
    return candidates


def _distance(a, b) -> float:
    # 无铜环（Round UB）：hole_radius 不小于 radius 时
    # 钻孔吞全铜，源头 _pad_is_copper_free 已排除建
    # 元素，但 scan_elements 公开复用面直构元素此前
    # 仍按环间隙报 SPACING（合成坐实假报 1.0 mil）。
    # 无铜即无距离归因，恒 inf（同空多边形口径）。
    for element in (a, b):
        if isinstance(element, Circle) \
                and element.hole_radius > 0 \
                and element.hole_radius >= element.radius:
            return float("inf")
    # LINE 的几何对象是“线中心线”；间距判定必须使用它的铜包络，
    # 即中心线距离减去两侧（或两端各自的）半宽。宽度为 0 或记录缺失时
    # 仍按零宽度处理，不猜测或臆造铜皮。
    if isinstance(a, Segment) and isinstance(b, Segment):
        return (_segment_segment_distance(a.a, a.b, b.a, b.b)
                - _line_half_width(a) - _line_half_width(b))
    if isinstance(a, Circle) and isinstance(b, Circle):
        return _circle_circle_annulus_gap(
            a.center, a.radius, a.hole_radius,
            b.center, b.radius, b.hole_radius)
    if isinstance(a, Segment) and isinstance(b, Circle):
        return (_segment_circle_annulus_gap(a.a, a.b, b.center, b.radius,
                                           b.hole_radius)
                - _line_half_width(a))
    if isinstance(a, Circle) and isinstance(b, Segment):
        return (_segment_circle_annulus_gap(b.a, b.b, a.center, a.radius,
                                           a.hole_radius)
                - _line_half_width(b))
    if isinstance(a, Polygon) and isinstance(b, Segment):
        return (_segment_polygon_distance(b.a, b.b, a.points,
                                          a.holes)
                - _line_half_width(b))
    if isinstance(a, Segment) and isinstance(b, Polygon):
        return (_segment_polygon_distance(a.a, a.b, b.points,
                                          b.holes)
                - _line_half_width(a))
    if isinstance(a, Polygon) and isinstance(b, Circle):
        return _polygon_circle_annulus_gap(a.points, b.center, b.radius,
                                            b.hole_radius, a.holes)
    if isinstance(a, Circle) and isinstance(b, Polygon):
        return _polygon_circle_annulus_gap(b.points, a.center, a.radius,
                                            a.hole_radius, b.holes)
    if isinstance(a, Polygon) and isinstance(b, Polygon):
        return _polygon_polygon_distance(a.points, b.points,
                                         a.holes, b.holes)
    return float("inf")


def _anchor(geom) -> Point:
    if isinstance(geom, Segment):
        return ((geom.a[0] + geom.b[0]) / 2.0, (geom.a[1] + geom.b[1]) / 2.0)
    if isinstance(geom, Circle):
        return geom.center
    return geom.center()


def check_spacing(path: str | Path,
                  min_spacing: float = DEFAULT_MIN_SPACING,
                  pour_clearance: float = DEFAULT_POUR_CLEARANCE,
                  attach_dispositions: bool = True,
                  stats: dict[str, int] | None = None
                  ) -> list[Finding]:
    """扫描 ``path`` 的异网元素，返回 Finding 列表（按几何发现顺序）。

    ``min_spacing`` 是普通距离型规则阈值；``pour_clearance`` 只用于 POUR
    的 anti-pad 假设，二者单位均为 mil，不能互换。默认在 ``scan_elements``
    的几何判定上附加铜岛与 POUR 外框证据；这个附加层只写 detail 字段，
    不会通过把多标签岛屿或未解析外框改名成 WARN 来放宽阈值。
    ``attach_dispositions=False`` 可严格关闭这层附注（只做几何判定）。
    ``stats`` 为可选 out-param，语义同 ``load_elements``（畸形变换
    输入计数披露，旧调用签名兼容）。
    """
    elements = _load_elements(path, stats)
    return scan_elements(elements, min_spacing, pour_clearance,
                         attach_dispositions=attach_dispositions)


def _round3(value: float) -> float:
    rounded = round(float(value), 3)
    return 0.0 if rounded == 0 else rounded


def _point_key(point: Point) -> tuple[float, float]:
    return (_round3(point[0]), _round3(point[1]))


def _polygon_key(points: tuple[Point, ...]) -> tuple:
    """Order-invariant polygon signature (rotation + reversal).

    Booth 最小旋转（Round TV）：此前枚举全部 n 个
    旋转变体 O(n²) 时间/内存，弧采样环 8192 点时
    签名构造秒级且变体集 67M 元组。Booth 线性求
    字典序最小旋转，与枚举 min 逐字等价，正/反
    两向取小口径不变。
    """
    pts = [_point_key(p) for p in points]
    if not pts:
        return ()

    def min_rotation(seq: list) -> tuple:
        n = len(seq)
        i, j, k = 0, 1, 0
        while i < n and j < n and k < n:
            a = seq[(i + k) % n]
            b = seq[(j + k) % n]
            if a == b:
                k += 1
            elif a > b:
                i = i + k + 1
                if i <= j:
                    i = j + 1
                k = 0
            else:
                j = j + k + 1
                if j <= i:
                    j = i + 1
                k = 0
        start = min(i, j)
        return tuple(seq[start:] + seq[:start])

    return min(min_rotation(pts),
               min_rotation(list(reversed(pts))))


def _element_identity_key(element) -> tuple:
    """Geometric identity of an element, ignoring ``primitive_id``.

    Repeated source records and coincident pads under different ids denote
    the same physical copper; the ledger's distinct-pair identity is
    geometric, so the dedup key is too.  Kind, net, covered layers and the
    full geometry signature must all match — elements that merely share an
    anchor but differ in size/shape keep distinct keys.
    """
    layers = tuple(sorted(set(element.layers))) or (
        (element.layer,) if element.layer is not None else ())
    if isinstance(element, Segment):
        geometry = (tuple(sorted((_point_key(element.a),
                                   _point_key(element.b)))),
                    _round3(element.width))
    elif isinstance(element, Circle):
        geometry = (_point_key(element.center), _round3(element.radius),
                    _round3(element.hole_radius))
    elif isinstance(element, Polygon):
        geometry = (_polygon_key(element.points),
                    tuple(sorted(_polygon_key(hole)
                                 for hole in element.holes)))
    else:  # pragma: no cover - scan only receives the three shapes above
        geometry = (repr(element),)
    return (element.kind, _net_identity(element.net), layers, geometry)


def scan_elements(elements: Sequence,
                  min_spacing: float = DEFAULT_MIN_SPACING,
                  pour_clearance: float = DEFAULT_POUR_CLEARANCE,
                  attach_dispositions: bool = True
                  ) -> list[Finding]:
    """对已还原的几何元素列表跑同一套异网间距/短路判定。

    与 ``check_spacing`` 共用判定语义（同网跳过、铜层兼容、POUR 降级），
    供其它源格式（如 KiCad .kicad_pcb，见 kicad.py）复用：调用方负责把
    自己的记录还原成 Segment/Circle/Polygon（坐标单位 mil），本函数只判
    几何，不关心来源格式。``min_spacing`` / ``pour_clearance`` 单位 mil。
    默认附加铜岛/POUR 外框证据；``attach_dispositions=False`` 只保留几何
    判定，供需要原始 finding 结构的只读分析使用。
    """
    # 阈值参数面（Round TM）：inf 此前在网格分桶处裸崩
    # ValueError（cannot convert float NaN）、nan 静默退化为
    # 0 阈值漏报间距、bool 静默当 1。直接调用本函数不受 CLI
    # 参数守卫保护，现统一校验：有限非负数（bool 不算）。
    for name, value in (("min_spacing", min_spacing),
                        ("pour_clearance", pour_clearance)):
        if (isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value) or value < 0):
            raise ValueError(
                f"{name} must be a finite non-negative number, "
                f"got {value!r}")
    threshold = float(min_spacing)
    keepout = float(pour_clearance)
    boxes = [_element_bbox(element) for element in elements]
    candidates = _candidate_indices(elements, threshold)
    findings: list[Finding] = []
    seen_pairs: set[tuple] = set()
    identity_keys = [_element_identity_key(element) for element in elements]
    for i, a in enumerate(elements):
        for j in sorted(candidates[i]):
            if j <= i:
                continue
            b = elements[j]
            if _bbox_gap(boxes[i], boxes[j]) > threshold + _TOUCH_EPS:
                continue
            # 同网豁免须网名非空（Round TN，TM 交叉残留）：
            # 两元素网名皆空/纯空白时 _net_identity 同为 ""，
            # 此前被当同网豁免——未声明网络的接触恰是最该
            # 报的异网短路候选，不猜同网。
            net_identity = _net_identity(a.net)
            if net_identity and net_identity == _net_identity(b.net):
                continue
            if not _layers_compatible(a, b):
                continue
            d = _distance(a, b)
            if d <= _TOUCH_EPS:
                kind = "FOREIGN_NET_SHORT"
            elif d < threshold:
                kind = "SPACING_VIOLATION"
            else:
                continue
            # Emission-time dedup: repeated/coincident source records give
            # the same geometric pair several element indices; emit it once
            # (first in deterministic (i, j) order).  Identical geometry
            # yields identical clearance/kind, so no distinct finding is
            # swallowed.
            pair_key = tuple(sorted((identity_keys[i], identity_keys[j]),
                                    key=repr))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            pour = a if a.kind == "POUR" else (b if b.kind == "POUR" else None)
            foreign = b if pour is a else a
            margin = None
            level = "HARD"
            level_before = level
            tag = None
            if (pour is not None and d <= _TOUCH_EPS
                    and foreign.kind in ("PAD", "VIA", "LINE")):
                margin = _pour_containment_margin(foreign, pour)
                if (margin is not None
                        and margin + _TOUCH_EPS >= keepout):
                    # A keepout of at least ``pour_clearance`` can be carved
                    # wholly inside the declared plane; the fill is only an
                    # intention until the editor's DRC/reserved-area pass runs.
                    level = "WARN"
                    tag = "pour-clearance-assumed"
            # KiCad zone 优先级（Round TU）：异网 zone
            # 外框（POUR 意图）与另一 zone（外框或
            # filled 实际铜皮）重叠/近距时，此前一律
            # HARD——但 KiCad fill 按 priority 裁决，
            # 高优先级胜出、低优先级外框被切，重叠
            # 是正常设计意图而非实体短路。双方优先
            # 级皆声明且不同、且至少一侧是未填充外
            # 框时降 WARN 披露；同优先级（裁决未定）
            # 与 filled-filled（实际铜皮相交）维持
            # HARD，其余来源无优先级口径不变。
            # 方向口径（Round TY）：降级只许被切的
            # 是低优先级外框意图——低优先级 FILL
            # 实际铜皮落入高优先级外框是陈旧填充
            # 实体铜，此前不分方向同样降 WARN 假
            # 绿，现维持 HARD；高优先级 FILL 对低
            # 优先级外框、双外框仍 WARN。
            priority_a = getattr(a, "zone_priority", None)
            priority_b = getattr(b, "zone_priority", None)
            if (level == "HARD"
                    and priority_a is not None
                    and priority_b is not None
                    and priority_a != priority_b
                    and a.kind in ("POUR", "FILL")
                    and b.kind in ("POUR", "FILL")
                    and "POUR" in (a.kind, b.kind)
                    and not (a.kind == "FILL"
                             and priority_a < priority_b)
                    and not (b.kind == "FILL"
                             and priority_b < priority_a)):
                level = "WARN"
                tag = "zone-priority-resolved"
            anchor = _anchor(a)
            detail = {
                "kind_a": a.kind,
                "primitive_id_a": a.primitive_id,
                "net_a": a.net,
                "layer_a": getattr(a, "layer", None),
                "layers_a": sorted(set(a.layers)) or (
                    ([a.layer] if a.layer is not None else [])),
                "center_a": [round(_anchor(a)[0], 3), round(_anchor(a)[1], 3)],
                "kind_b": b.kind,
                "primitive_id_b": b.primitive_id,
                "net_b": b.net,
                "layer_b": getattr(b, "layer", None),
                "layers_b": sorted(set(b.layers)) or (
                    ([b.layer] if b.layer is not None else [])),
                "center_b": [round(_anchor(b)[0], 3), round(_anchor(b)[1], 3)],
                "clearance": round(d, 3),
                "threshold": threshold,
                "level": level,
                "level_before": level_before,
                "pour_clearance": keepout,
            }
            if pour is not None:
                detail["pour_id"] = pour.primitive_id
                detail["pour_net"] = pour.net
                detail["foreign_kind"] = foreign.kind
                detail["containment_margin"] = (
                    None if margin is None else round(margin, 3))
            if tag is not None:
                detail["tag"] = tag
                if tag == "pour-clearance-assumed":
                    detail["pour_clearance_assumed"] = True
                    detail["assumed_keepout_mil"] = keepout
                elif tag == "zone-priority-resolved":
                    detail["zone_priority_a"] = priority_a
                    detail["zone_priority_b"] = priority_b
            if kind == "FOREIGN_NET_SHORT":
                if level == "WARN" and tag == "zone-priority-resolved":
                    message = (f"异网 zone {a.kind} {a.net!r}"
                               f"（priority {priority_a}）与 "
                               f"{b.kind} {b.net!r}"
                               f"（priority {priority_b}）外框重叠；"
                               f"fill 按优先级裁决、低优先级被切，"
                               f"待人工复核")
                elif level == "WARN":
                    message = (f"POUR {pour.primitive_id!r} 的 {pour.net!r} "
                               f"铜包络与 {foreign.kind} {foreign.primitive_id!r} "
                               f"（{foreign.net!r}）重叠；按假定 keepout "
                               f"{keepout:g} mil 处理由 fill 意图叠合，待人工复核")
                else:
                    message = (f"异网元素 {a.kind} {a.net!r} 与 {b.kind} {b.net!r} "
                               f"接触/重叠（间距 {d:.3g} mil）")
            else:
                message = (f"异网间距 {d:.3f} mil 小于阈值 {threshold:g} mil："
                           f"{a.net!r} 的 {a.kind} 与 {b.net!r} 的 {b.kind}")
            findings.append(PourFinding(kind, message,
                                        net=a.net, x=anchor[0], y=anchor[1],
                                        level=level, detail=detail))
    # 相交环重叠区重复 finding 去重（Round TU，TT
    # 交叉残留）：同一 POLY/POUR/FILL 记录的多环
    # 相交时，异网元素落重叠区会对每环各报一条
    # 同 kind、同 primitive_id 对的 finding（甚至
    # WARN+HARD 并存）。同记录同异网元素只留最
    # 强 level 一条（位置取首条）；异网元素以其
    # 中心区分，不同位置的同 id 实例不误吞。
    # 跨 kind 同样去重（Round TX）：异网元素落一
    # 环内（SHORT）又近另一环边（SPACING）此前
    # 两条并存、同一物理接触重复归因；现按
    # (level, kind) 强弱只留一条，SHORT 不被
    # SPACING 吞、HARD 不被 WARN 吞。
    deduped_findings: list[Finding] = []
    record_pair_index: dict[tuple, int] = {}
    for finding in findings:
        detail = finding.detail or {}
        kind_a = detail.get("kind_a")
        kind_b = detail.get("kind_b")
        id_a = detail.get("primitive_id_a") or ""
        id_b = detail.get("primitive_id_b") or ""
        if not (id_a and id_b
                and (kind_a in ("POLY", "POUR", "FILL")
                     or kind_b in ("POLY", "POUR", "FILL"))):
            deduped_findings.append(finding)
            continue
        if kind_a in ("POLY", "POUR", "FILL") \
                and kind_b not in ("POLY", "POUR", "FILL"):
            foreign_center = tuple(detail.get("center_b") or ())
        elif kind_b in ("POLY", "POUR", "FILL") \
                and kind_a not in ("POLY", "POUR", "FILL"):
            foreign_center = tuple(detail.get("center_a") or ())
        else:
            foreign_center = tuple(sorted((
                tuple(detail.get("center_a") or ()),
                tuple(detail.get("center_b") or ()))))
        # 去重键带层标识（Round TV，TU 交叉残
        # 留）：同 primitive_id 记录复用在两铜
        # 层时，此前两层 finding 被吞成一条，
        # 另一层短路无披露。层对入键后同层相
        # 交环仍去重、跨层各报一条。
        key = (tuple(sorted((id_a, id_b))),
               tuple(sorted((detail.get("net_a") or "",
                             detail.get("net_b") or ""))),
               tuple(sorted((
                   tuple(detail.get("layers_a") or ()),
                   tuple(detail.get("layers_b") or ())))),
               foreign_center)
        def _strength(item) -> tuple[int, int]:
            return (
                2 if getattr(item, "level", "HARD") == "HARD"
                else 1,
                2 if item.kind == "FOREIGN_NET_SHORT" else 1,
            )

        existing = record_pair_index.get(key)
        if existing is None:
            record_pair_index[key] = len(deduped_findings)
            deduped_findings.append(finding)
            continue
        # 多环 margin 归因（Round TY）：同一 POUR
        # 记录相交多环并集铜下，异网元素完整包
        # 住于一环且余量达 keepout（WARN 假定
        # anti-pad）时，另一环的内部边余量不足/
        # 切穿元素报 HARD 是并集内部边归因——
        # anti-pad 在包住环内即可挖、并集边界更
        # 远，此前去重只留最强 HARD 假报。现同
        # 记录 SHORT 对中 pour-clearance-assumed
        # WARN 优先于 HARD；异记录各报不变，
        # SPACING 不参与此优先（TX 口径不变）。
        # 仲裁须在强度比较前（Round TZ，TY 交叉
        # 残留）：此前先按强度替换、后仲裁，WARN
        # 先到 HARD 后到时 WARN 已被覆盖、仲裁无
        # 从恢复，逆序假报 HARD。
        kept = deduped_findings[existing]
        arbitrated = None
        for candidate, other in (
                (finding, kept), (kept, finding)):
            if (candidate.kind == "FOREIGN_NET_SHORT"
                    and getattr(candidate, "level", "")
                    == "WARN"
                    and (candidate.detail or {}).get("tag")
                    == "pour-clearance-assumed"
                    and other.kind == "FOREIGN_NET_SHORT"
                    and getattr(other, "level", "")
                    == "HARD"
                    and (candidate.detail or {}).get(
                        "pour_id")
                    == (other.detail or {}).get(
                        "pour_id")):
                arbitrated = candidate
                break
        if arbitrated is not None:
            deduped_findings[existing] = arbitrated
        elif _strength(finding) > _strength(kept):
            deduped_findings[existing] = finding
    findings = deduped_findings
    if attach_dispositions and findings:
        annotate_dispositions(findings, elements)
    return findings


def summarize_elements(elements: Iterable) -> dict[str, int]:
    """返回 {kind: count}，供 CLI 输出/测试盘点。"""
    counts: dict[str, int] = {}
    for e in elements:
        counts[e.kind] = counts.get(e.kind, 0) + 1
    return counts


def load_elements(path: str | Path,
                  stats: dict[str, int] | None = None) -> list:
    """公开入口：返回一份 .epcb2 里参与几何计算的元素列表（无同网配对语义）。

    ``stats`` 为可选 out-param（NU 先例）：传入
    ``{"malformed_rotation_inputs": 0, "malformed_mirror_inputs": 0}``
    时，PCB COMPONENT 实际取用的 angle/rotation、isMirror/mirror
    畸形值计数写入其中（回退既有默认、不猜几何）；不传时行为与
    严格化前一致（畸形值同样回退默认，只是不披露计数）。

    Exact-duplicate rows/links (same non-empty ``primitive_id``, kind,
    net, layers, and full geometry) collapse to their first occurrence,
    so counts are physical primitives, not source rows; coincident
    distinct-id primitives are retained (Round OA).
    """
    return _load_elements(path, stats)
