"""检查④：生产包一致性对账（Gerber / BOM / 坐标文件）。

对一份生产包目录（Gerber zip + BOM csv + Pick-and-Place csv + 可选钻孔文件）与源
工程 ``.epcb2`` 做一致性对账，并分开报告覆盖项与未覆盖项。v1 的口径是“声明的制造
输入是否与源工程一致”；不声称逐面等价，也不把生产包当成 DRC。

## 格式盘点（2026-12-11 实测）

- Gerber：RS-274X 文本。顶层铜皮头为 ``%FSLAX45Y45*%``、``%MOMM*%``，即绝对
  坐标、4 位整数 + 5 位小数、毫米、省略前导零。``X449956Y-582807`` 从右数 5 位
  还原为 ``4.49956, -5.82807 mm``。顶层铜皮带有 ``Pad Start`` / ``Via Start`` /
  ``Track Start`` 注释分区；同一个 zip 还包含丝印、钢网、Paste、板框等层。
- Gerber 图元形态（当前语料）：SMD 在 ``Pad Start`` 区块是一条开放线段，两端
  分别落在该器件两个焊盘中心；过孔在 ``Via Start`` 区块是一条单点；走线在
  ``Track Start`` 区块是多段折线。因此可以做“焊盘中心点”级对账，不能可靠
  比较焊盘外形、面积或 pad outline 的闭合方式。
- 钻孔：``Drill_PTH_Through.DRL`` 等为 Excellon 变体，头为
  ``METRIC,LZ,0000.00000``，工具行 ``T01C0.50800``，坐标为
  ``X5.08Y-4.699``。同一工程的 ``Drill_PTH_Through_Via.DRL`` 内容重复，按
  同一坐标+直径去重。
- BOM：``BOM_cli-demo.csv`` 为 UTF-16LE + TAB；表头含 ``No.``、``Quantity``、
  ``Comment``、``Designator``、``Footprint``、``Value``。位号对应键取
  ``Designator``，不是「No.」或 ``Manufacturer Part``。
- 坐标文件：``PickAndPlace_cli-demo.csv`` 为 UTF-16LE + TAB、CRLF；表头含
  ``Designator``、``Device``、``Footprint``、``Mid X``、``Mid Y``、
  ``Ref X``、``Ref Y``、``Pad X`` …。本实现用 ``Mid X/Mid Y`` 作为元件中心；
  数值带 "mm" 后缀，例如 ``5.25mm``。

## 坐标标定（实测锚点，不猜）

源 ``.epcb2`` 的 COMPONENT/PAD 为 mil（1 mil = 0.0254 mm），PnP/Gerber 为 mm，
转换固定为 ``mm = mil * 0.0254``。实测锚点：

| 锚点 | 源工程（mil） | 换算（mm） | 生产包（mm） |
|---|---|---|---|
| D1 pad 1 中心 | ``177.148, -229.4514`` | ``4.4995592, -5.82806556`` | Gerber pad 线端点 ``4.49956, -5.82807`` |
| R1 pad 1 | ``27.871, -229.4494`` | ``0.7079234, -5.82801476`` | Gerber pad 线端点 ``0.70792, -5.82801`` |
| D1 元件中心 | ``206.676, -229.4494`` | ``5.2496244, -5.82805496`` | PnP Mid X/Y ``5.25, -5.828`` |
| R1 元件中心 | ``57.531, -229.4494`` | ``1.4612874, -5.82805496`` | PnP Mid X/Y ``1.461, -5.828`` |
| 通孔中心 | ``200, -185`` | ``5.08, -4.699`` | 钻孔文件 ``X5.08Y-4.699`` |

这些差异都在导出精度（PnP 打印到 0.001 mm，钻孔到 5 位小数）内。

## 容差

``DEFAULT_TOLERANCE_MM = 0.01``（= 0.3937 mil）。依据是 PnP 只打印到 0.001 mm、
钻孔文件按 mm 取整；取 0.01 mm，而不是逐案调到 0。``--tolerance`` 单位为 mm，
覆盖所有线性尺寸；位置判定使用 ``deviation <= tolerance``，detail 里同时给出实际
偏差值，不把零误差当成“已验证”。

## 覆盖边界

- Gerber 侧解析包内**全部铜皮层**的 Pad/Via/Track 区块。当前真实语料含顶层
  ``Gerber_TopLayer.GTL`` 与底层 ``Gerber_BottomLayer.GBL``：两者的 ``G04 Layer:``
  头分别是 ``TopLayer`` / ``BottomLayer``，与源工程 ``LAYER`` 记录 1（layerType
  TOP, layerName Top Layer）和 2（layerType BOTTOM, layerName Bottom Layer）按
  去空格/大小写归一化逐字匹配，映射有据不猜。底层 Gerber 实际只有 Via 区块
  （1 点），无 Pad/Track；源工程 4 个 PAD 的 ``layerId`` 均为 1（顶层），底层源
  焊盘为 0，因此底层 pad 对账如实报 ``no-source-pads``。若某铜皮层无法由 Layer
  头匹配源 LAYER 记录，则标为 ``unmapped`` 并列入未覆盖，不做几何猜测。
- Pad 区块的端点用于焊盘中心对账。没有把任意闭合路径硬当焊盘外形，也没有用
  圆/矩形遮罩反算面积。
- 光圈尺寸对账（Round NF）：pad stroke/flash 的光圈为标准 R（宽 X 高）或
  C（直径）且端点在容差内唯一匹配到源焊盘时，按排序后的 (宽, 高) 对与源
  ``PadSource.width_mm/height_mm`` 逐维比较（旋转/镜像造成的轴向互换不算
  超差，C 直径按 (直径, 直径) 与方焊盘比较），任一维超差报
  ``GERBER_PAD_SIZE_MISMATCH``。宏光圈（``%AM%``，Round TN 起展开
  图元 1/2/4/20/21/22 的包围盒尺寸，含变量代入/赋值/四则表达式与
  90 度倍数旋转；曝光关闭图元、正多边形/莫尔/热焊盘图元、非 90 度
  倍数旋转、未定义宏仍降级）、O/P 等其他形状、光圈
  未定义/参数不可解析、端点匹配歧义（容差内多个源焊盘）、源焊盘宽高未知
  （<=0，异形焊盘无可靠宽高）一律降级为 ``pad_size_uncovered_count``
  计数披露，不猜测、不报 finding；无匹配端点已由 ``GERBER_PAD_EXTRA``
  披露，不重复计数。outline stroke 不参与尺寸比较（已计入
  ``outline_strokes_uncovered``）。零超差且零未覆盖时报告 schema 与
  引入本检查前逐字一致（summary/pad_comparison/coverage/not_covered
  均不加键）。
- 过孔中心对账（Round NG）：源 ``VIA`` 记录无 layerId（通孔，
  ``viaType=NORMAL``），同一过孔在顶/底层 Gerber 的 Via 区块各 flash
  一次，故不按层归属猜测，而是把全部已映射铜皮层的 ``via_points``
  层内去重后取并集，与源 VIA 中心在容差内双向最近匹配（与 pad/钻孔
  同口径）：源过孔无对应点报 ``GERBER_VIA_MISSING``，Gerber 点无
  对应源过孔报 ``GERBER_VIA_EXTRA``。单层删点而另一层仍在时并集
  仍命中、不报（层归属不可判定，如实保留此盲区）。层内重复点、
  容差内多对一/一对多歧义、未映射铜皮层的 via 点一律计数动态
  披露、不猜测；未映射层有点时抑制 MISSING（缺失不可证明）。
  无 Via 区块时不对账并动态披露。零差且零披露时报告 schema 与
  引入本检查前逐字一致（summary/via_comparison/coverage/
  not_covered 均不加键）。带孔焊盘中心不在此列（仍走钻孔对账）。
- 走线段对账（Round NH）：源 ``LINE`` 记录带 layerId/net/起终点/width
  （mil），按已映射铜皮层逐层与 Gerber Track 区块的**绘制段**对账。
  fixture 实测钉住映射：顶层 7 条源 LINE 与 7 条 D01 绘制段逐条端点
  精确对应（共线相邻 LINE 不合并、过孔/拐点处不拆分、一条折线
  stroke 含多条 LINE 逐 D01 对应），线宽 10 mil = 0.254 mm 与绘制
  光圈 D13（C 0.254）逐字一致。legacy ``track_segments`` 计数另含
  D02 跳转幻影段（坐标粘连的 ``D02`` 未被 ``\\bD02\\b`` 识别，fixture
  9 = 7 绘制 + 2 幻影），counts/bbox 口径不变、不参与对账；对账只用
  新增 ``drawn_track_segments``（D01/modal 操作才成段，带光圈与
  弧/region 标记）。段集双向匹配（端点容差内、方向无关）：源段无
  对应报 ``GERBER_TRACK_MISSING``，绘制段无对应报
  ``GERBER_TRACK_EXTRA``。残余段若被对方共线段并集覆盖（导出器
  拆分/合并形态）降级为 split/merge 覆盖计数披露、不报 finding；
  弧段、region 内段、线宽不可判（非 C 光圈/未知光圈/源宽未知）或
  线宽超差、容差内多对一歧义、退化段一律计数动态披露。未映射铜皮
  层有绘制段、该层有弧段、或 step-repeat 块未展开（畸形/嵌套/
  未闭合/超上限降级/跨 SR 边界续画）时 MISSING 不可证明、抑制
  并计数（Round NQ 收窄：格式良好块内绘制段已展开实例段，
  不再抑制；孤立 ``%SR*%`` 从不抑制，口径不变）；无 Track
  区块或源 LINE 所在层无已映射 Gerber 时只披露
  不报。零差且零披露时报告 schema 与引入本检查前逐字一致
  （summary/track_comparison/coverage/not_covered 均不加键）。
  源弧形态（Round NJ 钉住）：仓库 fixture/corpus 无独立 ``ARC``
  记录、也无含 POUR 的 epcb2 与其 Gerber 的配对语料；已钉的只有
  check3 语料的 path 内 ``ARC``/``CARC`` 段——前一点为起点、
  ``ARC 有符号扫掠角(度, 逆时针为正) endX endY``，坐标随宿主
  path 为 mil，无圆心/半径字段（可由弦+扫掠角导出），层/网络/
  线宽随宿主 POUR/FILL/POLY 记录。独立 ``ARC``/``CARC`` 记录
  若出现在 PCB 文档，形态未钉、不解析几何，只计数披露；path
  内弧段使宿主浇铜 path 不可判，弧段数另行动态披露。Gerber
  弧段钉住方向（G02 顺/G03 逆）与 I/J 圆心偏移（缺一即未知、
  不按 0 猜），但源弧走线形态未钉，弧段仍不参与段匹配、只
  计数披露并抑制 MISSING，不猜对应关系。
- 浇铜 region 面积对账（Round NI）：源 ``POUR`` 是铺铜**意图**外框
  （check3 语料钉住：body 含 netName/layerId/path，path 为多边形列表
  嵌套格式、单环闭合 ``L`` 多边形，单位 mil；无 POURED 结果层），
  Gerber G36/G37 region 是导出后的**最终**铜皮（避让挖空、热焊盘、
  孤岛删除都会 legitimately 改变面积/环数）。因此面积/周长差
  **不报 finding**，只做同层单环精确匹配（质心容差 + 面积/周长
  边界带容差）与动态披露：面积/周长超差、单侧未匹配、多环
  （挖空/孤岛不可判）、弧边 region、clear 极性 region（挖空，
  不算浇铜）、未映射层 region、源浇铜所在层无已映射 Gerber、
  源 path 多环/曲线/未闭合不可解析，一律计数披露并给 reason。
  基线 fixture 的 PCB 文档无 POUR（FILL/POLY 只在 FOOTPRINT/
  SYMBOL 文档）、Gerber 无 region；源 ``FILL``/``POLY`` 仅在 PCB
  文档且落在已知铜层（或层未知）时作浇铜候选。零差且零披露时
  报告 schema 与引入本检查前逐字一致（不加 ``pour_comparison``）。
- 弧边浇铜精确面积/周长/质心（Round NK/NL，只披露）：单环源
  浇铜轮廓含 ``ARC``/``CARC`` 段（弦+有符号扫掠角导出半径与
  圆心）或单环 Gerber region 含 G02/G03 弧边（I/J 圆心）时，
  弦多边形 shoelace/一阶矩加圆弧段修正（面积
  ``(r²/2)(θ−sinθ)``，一阶矩扇形减圆心三角形）得精确面积/
  周长/质心，动态披露进 ``pour_comparison``，并在层已映射时
  同口径参与逐层披露匹配（弧参与的 matched/unmatched 与
  mismatch 差值另记 ``arc_pour_matching``），不产生 finding。
  零弦、``|扫掠|>=360°``、缺 I/J、端点不在圆上、未闭合、
  未映射层一律降级为既有计数，不猜。象限模式（Round NM）：
  G74/G75 modal 解析并逐弧边钉住；G75（及未声明时保留的
  既有口径）弧边起点=终点按整圆计，G74 单象限弧起点=终点
  不按整圆、扫掠超 90° 亦不可判，一律降级（region 不判、
  bbox 不采样），不猜零扫掠几何。多环弧边 Gerber region
  （Round NM，只披露不进浇铜匹配）：各环均可判、环界互不
  接触/相交、嵌套深度可判且环向与深度奇偶一致（外环同向、
  挖空反向、孤岛同外环向）时，按外减挖空的带符号合成披露
  精确净面积/周长（各环周长和）/质心；环向与嵌套不一致、
  相交/相切、缺 I/J、端点不在圆上、未闭合、未映射层一律
  保留降级计数。零弧边时不加键，零差 schema 逐字一致。
- 弧线（G02/G03）、多环铜渗、异形焊盘、丝印/钢网/过孔 mask 不进入
  v1 的 pad-level 几何比对。Gerber 不含网络名，因此不做同网/异网判定。
  Region（G36/G37）、clear 极性图元（``%LPC%``）与 step-repeat 块（``%SR%``）
  解析时显式计数并在报告中动态披露，不静默丢弃；clear
  图元不进入 pad 端点候选集。step-repeat 仅闭合、格式良好、
  非嵌套块把块内 pad 端点（Round NP）、via 点与 track 绘制段
  （Round NQ，弧/region 段复制后仍按弧/region 降级口径）及
  dark region 环集（Round NR，环点平移、弧边 I/J 相对圆心
  不变，面积/周长不变、质心精确平移，含弧边/多环环集复制
  后仍按既有降级口径）按 X/Y/I/J 网格展开进各自对账
  （单块实例数 >256、或块内基础图元总数（pad 端点+via 点+
  绘制段+region 环集）x 实例数 >8192 时整块降级只披露）；
  畸形/嵌套/未闭合块不展开、只计数，块内图元保持基础集。
  跨 SR 边界的 region（G36/G37 分居块内外）环集含块外点或
  未收尾，不展开、动态计数披露。``GERBER_PAD_MISSING``/
  ``GERBER_VIA_MISSING`` 从不因 SR 抑制（展开只让真实例
  命中，网格外源照常报）；走线 ``suppress_missing`` 收窄为
  仅未展开块（畸形/嵌套/未闭合/降级/跨边界续画）抑制，
  格式良好已展开块不再抑制。clear 极性图元仍不展开：非
  region clear 图元几何未保留、无对账目标，只计基础数，
  块内未展开数动态披露。
- 钻孔只与源工程实际存在的孔（通孔 + 带孔焊盘）比较；不把无钻孔文件误报成
  ``DRILL_HOLE_MISSING``。
- BOM 的库存、价格、供应商、LCSC 编号等不参与一致性判定，只取位号集合/数量。
"""

from __future__ import annotations

import codecs
import csv
import io
import json
import math
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from .check1 import Finding
from .parse import iter_records


Point = tuple[float, float]
DEFAULT_TOLERANCE_MM = 0.01
# 弧线 bbox 采样固定角步长（Round NE）：只为 bbox 补隆起极值，
# 不重建弧几何、不参与对账；另补扫掠范围内的基数方向点，
# 使 bbox 极值不依赖步长对齐。
_ARC_BBOX_STEP_RAD = math.radians(5.0)
# step-repeat 展开上限（Round NP/NQ/NR）：单块实例数或展开后
# 图元总数（块内基础 pad 端点+via 点+track 绘制段+dark
# region 环集之和 x 实例数）超限时整块降级为只披露、不展开，
# 计 step_repeat_expansion_downgraded_blocks。clear 图元不复制、
# 不计入上限（Round NR，只披露未展开数）。region 按环点数
# 计（Round UO）：此前整 region 只计 1 个对象，2 万点环 x
# 256 实例展开 512 万环点绕过 8192 上限。前向宏待回填
# flash 按回填角点数计（Round UP）：此前每 flash 只计 1，
# 16 flash x 256 实例回填 16384 角点绕过上限，与已定义
# 宏 flash 的 4 角点计数分裂。
_STEP_REPEAT_EXPANSION_MAX_INSTANCES = 256
_STEP_REPEAT_EXPANSION_MAX_ENDPOINTS = 8192


@dataclass
class _Stroke:
    points: tuple[float, ...]  # flattened x/y pairs
    aperture: int | None
    # 本 stroke 点所属 dark region 语句 id 集（Round
    # TV）：跨 SR 边界 region 的环点 stroke 不得随
    # SR 展开复制端点（region 本身未展开，端点副本
    # 是幻影焊盘候选）。
    region_ids: tuple[int, ...] = ()

    @property
    def n(self) -> int:
        return len(self.points) // 2

    def point(self, i: int) -> Point:
        return (self.points[2 * i], self.points[2 * i + 1])


@dataclass(frozen=True)
class DrawnTrackSegment:
    """Track 区块一条实际绘制段（Round NH）：D01/modal 操作成段。

    与 legacy ``track_segments`` 的区别：D02 跳转/D03 flash 不成段
    （legacy 计数含坐标粘连 D02 的幻影段，口径保留不变）；另带绘制
    光圈与弧/region 标记，供走线对账降级披露。clear 极性段不入列。
    """

    start: Point
    end: Point
    aperture: int | None = None
    arc: bool = False
    region: bool = False
    # 弧段几何钉住（Round NJ）：clockwise 为 G02 顺/G03 逆，
    # center_offset 为 I/J 圆心偏移（相对起点，mm）；非弧段均为
    # None，弧行缺 I/J 任一时 center_offset 为 None（不按 0 猜）。
    # 只钉住形态供后续对账，本轮不参与匹配判定。
    center_offset: Point | None = None
    clockwise: bool | None = None
    # 象限模式钉住（Round NM）：True 为 G74 单象限、False 为
    # G75 多象限（未声明时按既有 G75 口径）；非弧段为 None。
    # 只钉住形态，弧段仍不参与段匹配。
    single_quadrant: bool | None = None
    # 所属 dark region 语句 id（Round TV）：跨 SR
    # 边界 region 的绘制段不随 SR 展开复制，与
    # region 环集未展开口径一致；非 region 段 None。
    region_id: int | None = None


@dataclass(frozen=True)
class GerberRegion:
    """一条 dark 极性 G36/G37 region（Round NI）：环集原样保留。

    单环（含可判单环弧边，Round NL）才参与面积/周长对账；多环
    弧边在嵌套/环向可判时只披露净面积/质心、不进匹配
    （Round NM），其余多环与不可判弧边只计数披露。clear 极性
    region 不入列（挖空非浇铜，
    另计 ``clear_region_count``）。
    """

    rings: tuple[tuple[Point, ...], ...]
    section: str | None = None
    arc: bool = False
    # 弧边钉住（Round NK/NM）：(环序号, 边序号, I/J 圆心偏移或
    # None, 是否顺时针, 是否 G74 单象限)；边序号为环内相邻点
    # 对序号。供精确面积/周长/质心披露匹配（Round NL/NM）。
    # unclosed 为 G36 无 G37 收尾标记（此前借 arc=True 降级，
    # 口径保留、另加显式标记区分真弧边）。
    arc_edges: tuple[tuple[int, int, Point | None, bool, bool], ...] = ()
    unclosed: bool = False


@dataclass
class GerberLayer:
    path: str
    display_name: str
    units: str
    # decimal_places 仅 X 轴小数位（Round UI，
    # UH 交叉残留注明）：X/Y 小数位不同时 Y 位
    # 只在解析期格式状态内生效，summary 字段不
    # 承载 Y 位，读方不得按此字段解码 Y 坐标。
    decimal_places: int
    apertures: dict[int, dict[str, object]]
    pad_strokes: tuple[_Stroke, ...]
    pad_section_present: bool
    via_points: tuple[Point, ...] = ()
    via_section_present: bool = False
    track_segments: tuple[tuple[Point, Point], ...] = ()
    track_section_present: bool = False
    drawn_track_segments: tuple[DrawnTrackSegment, ...] = ()
    layer_name: str = ""
    # 未做几何对账、但显式计数的图元（Round NC）：region 数、clear 极性
    # 图元数（按 D01/D03 操作计，clear region 按 1 个计）、step-repeat 块数。
    region_count: int = 0
    # dark region 环集（Round NI）与 clear region 数；region_count
    # 仍是全部 G36 计数（含 clear），口径不变。
    regions: tuple[GerberRegion, ...] = ()
    # clear 极性（%LPC%）region 环集（Round NN）：与 dark regions
    # 分开保留，只用于精确面积/质心披露，不进浇铜匹配/计数。
    clear_regions: tuple[GerberRegion, ...] = ()
    clear_region_count: int = 0
    clear_primitive_count: int = 0
    step_repeat_block_count: int = 0
    # step-repeat 参数披露（Round NO）：仅闭合且格式良好的块计入
    # 实例总数 sum(X*Y) 与 pitch (I, J) mm 列表；畸形/嵌套/未闭合
    # 块只计 malformed。
    step_repeat_instance_count: int = 0
    step_repeat_malformed_block_count: int = 0
    step_repeat_pitches_mm: tuple[tuple[float, float], ...] = ()
    # step-repeat pad 端点展开（Round NP）：仅闭合、格式良好、
    # 非嵌套且未超展开上限的块，把块内 pad flash/stroke 端点按
    # X/Y/I/J 网格展开；此处只存非原点实例端点（原点实例即基础
    # 端点本身），并入 pad_endpoints 参与 pad 对账。超限块计
    # downgraded、只披露不展开；畸形块内 flash 保持基础端点。
    step_repeat_expanded_endpoints: tuple[Point, ...] = ()
    step_repeat_expansion_downgraded_block_count: int = 0
    # step-repeat via/track 展开（Round NQ）：非原点实例 via 点
    # 与 track 绘制段直接并入 via_points / drawn_track_segments
    # （与 pad 端点同口径参与对账、计数与 bbox），此处只存展开
    # 数供动态披露。step_repeat_track_suppression_required 为
    # 走线 MISSING 抑制的收窄判据：存在未展开的已开启块
    # （畸形/嵌套/未闭合/超上限降级）或跨 SR 边界续画时为
    # True；格式良好已展开块与孤立 %SR*% 不置位。
    step_repeat_expanded_via_point_count: int = 0
    step_repeat_expanded_track_segment_count: int = 0
    step_repeat_track_suppression_required: bool = False
    # step-repeat region 展开（Round NR）：完全位于格式良好已
    # 展开块内的 dark region 环集按网格平移复制并入 regions
    # 参与 pour 对账（region_count 同步含实例数），此处只存
    # 展开数供动态披露。跨 SR 边界 region 与 clear 极性图元
    # 不展开：前者环集含块外点/未收尾，后者非 region 几何未
    # 保留且无对账目标；两者在已展开块（实例数 >1）内的
    # 未展开数动态披露，畸形/降级块由块级计数披露、不重复计。
    step_repeat_expanded_region_count: int = 0
    step_repeat_unexpanded_region_count: int = 0
    step_repeat_unexpanded_clear_primitive_count: int = 0
    # 跨 SR 边界 draw 段未展开数（Round TX）：D02 在
    # 块外、D01 在块内（或反之）的 draw 段此前随边
    # 界重置 modal 点整段静默消失——主层走线对账无
    # 段无披露，%AB 模板 bounds 无几何整块降级
    # unknown。现与跨界 region 同口径：基础段照常记
    # 录、实例不展开，已展开块（实例 >1）内逐段计
    # 此动态键；模板 bounds 见未展开即降级不猜实例
    # 几何。单实例块基础段即全集、不计。
    # 命名表述统一（YK，YJ 交叉残留）：内部
    # 字段 step_repeat_unexpanded_draw_count
    # （单数 draw + _count，同 region/clear
    # 两字段口径），对外 coverage 动态键
    # step_repeat_unexpanded_draws（复数，
    # 同 regions/clear_primitives 键口径），
    # 两名为同一计数、注释引用须按所在层
    # 区分，不得混写为第三种形态。
    step_repeat_unexpanded_draw_count: int = 0
    # G02/G03 弧线中间采样点（Round NE）：只并入 bbox 计算，
    # 不进 pad 端点候选、counts 或 findings。
    arc_bbox_points: tuple[Point, ...] = ()
    # 光圈定义时单位（Round RW）：%ADD 时当前 %MO 单位随编号
    # 入平行表，_aperture_size_mm 按定义时单位缩放，不按 layer
    # 最终 units（中途 %MO 切换会把先定义光圈误缩放 25.4 倍）。
    # 不并入 apertures 字典：该字典直出 summary，加键动全量
    # schema；平行表只供内部判界/缩放。手工构造未填时回退
    # layer.units（既有口径）。
    aperture_units: dict[int, str] = field(default_factory=dict)
    # 宏光圈定义体快照（Round TN）：%ADD 引用已定义 %AM 宏时
    # 把宏体按编号存入平行表，_aperture_size_mm 展开图元
    # 包围盒判尺寸；宏后定义/未定义不回溯（规范要求先定义
    # 后引用），同号重定义同步覆盖/清除。不并入 apertures
    # 字典（直出 summary，加键动 schema）。
    aperture_macro_bodies: dict[int, str] = field(default_factory=dict)
    # %AB 块光圈模板快照（Round TO）：闭合块体、定义时
    # 单位/小数位与定义时宏注册表按编号存平行表，供块几何
    # 展开判尺寸与 flash bbox；未闭合块不注册，flash 维持
    # unknown_aperture_shape。同号 %ADD 重定义同步清除。
    # 不并入 apertures 字典（直出 summary，加键动 schema）。
    aperture_block_bodies: dict[int, str] = field(default_factory=dict)
    aperture_block_contexts: dict[int, tuple[str, int]] = field(
        default_factory=dict)
    aperture_block_macro_definitions: dict[
        int, dict[str, str]] = field(default_factory=dict)
    # 宏注册表终表（Round UL）：%ADD 前向引用未定义
    # 宏、其后 %AM 定义时，flash 时展开回退宏表
    # （Round UA），但 _aperture_size_mm 此前传空表
    # ——无 flash 先行填充 bounds 缓存时同光圈判
    # unknown，尺寸判定依赖 flash 先后。现终表随
    # layer 保存，尺寸判定同回退。内部字段不进
    # summary schema。
    macro_definitions: dict[str, str] = field(
        default_factory=dict)
    # 光圈定义时序（Round UL）：%AB 模板体子解析的
    # flash/draw 操作只记编号，展开时按终表解析
    # ——模板内（含 %SR 内）同号重定义后，先行
    # flash 按新尺寸判 bounds 偏小假绿；引用父层
    # 光圈后模板内同号定义遮蔽，先行 flash 同被
    # 改判。现逐编号记重定义与定义前使用，展开
    # 见被引用编号时序歧义整块降级不猜几何。
    # 内部字段不进 summary schema。
    aperture_redefined_codes: frozenset[int] = frozenset()
    aperture_used_before_definition_codes: frozenset[
        int] = frozenset()
    # flash/draw 操作钉住（Round TO）：%AB 模板内几何不按
    # Pad/Via/Track 区段归类，展开时须逐操作取光圈 bounds；
    # 主层宏/%AB flash 的展开铜皮角点进 bbox（此前只进
    # flash 中心，偏移图元铜皮在 bbox 外）。内部字段不进
    # summary schema；展开 flash 数非零才进 counts 动态键。
    flash_operations: tuple[tuple[Point, int | None, bool], ...] = ()
    draw_operations: tuple[
        tuple[Point, Point, int | None, bool, bool,
              Point | None, bool | None, bool | None], ...] = ()
    aperture_geometry_bbox_points: tuple[Point, ...] = ()
    expanded_aperture_flash_count: int = 0
    # 多余 %ADD 参数计数（Round TO，TN 交叉残留）：宏
    # 参数超出宏体最大引用 $n、R/C 参数超出孔径位者
    # 此前静默忽略；逐个计数进 unreconciled 动态键。
    extra_aperture_parameter_count: int = 0
    _aperture_bounds_cache: dict[
        int, tuple[float, float, float, float] | None] = field(
            default_factory=dict, repr=False, compare=False)
    # 弃用扩展命令未应用语义计数（Round SB）：%IR 旋转/
    # %IP 极性/%MI 镜像/%OF/%IO 偏移的非恒等（或不可判
    # 恒等）形态语义不应用——应用须变换全部几何/极性，
    # 与 SR/region/modal 状态交互面大，猜测变换比披露更
    # 危险；此前静默不应用且无任何披露，对账偏差无从
    # 归因。现逐条计数进 unreconciled_counts 动态披露；
    # 恒等形态（IR0/IPPOS/MIA0B0/OF A0B0）与纯命名
    # %IN/%LN 无几何影响，不计数。零计数 schema 不变。
    unapplied_deprecated_command_count: int = 0
    # 未闭合 %AB 光圈块计数（Round SD）：开块光圈已入表
    # （定义本身成立，flash 判 unknown_aperture_shape），
    # 但块未闭合时不进吞噬、块内几何按旧口径进板上
    # 几何——此前无任何披露，幻影图元无从归因。现逐块
    # 计数进 unreconciled_counts 动态披露；闭合块不计。
    # 零计数 schema 不变。
    unclosed_aperture_block_count: int = 0
    # 未闭合 %AM 宏块计数（Round SE）：开行前瞻判无闭合
    # 时不进吞噬、其后行按旧逐行口径解析（真命令救援
    # 口径不变），但此前零披露——真未闭合与次行起真
    # 命令形态宏体行误判（SD 量化边界，注释几何泄漏
    # 幻影图元）皆无从归因。现与 %AB 同口径逐块计数
    # 进 unreconciled_counts 动态披露；闭合宏不计。计数
    # 为「判无闭合」口径：两类不可区分，一并披露不猜。
    # 零计数 schema 不变。
    unclosed_macro_block_count: int = 0
    # 畸形 %LP 极性命令计数（Round TR）：%LP C*%/%lpc*%
    # 等非规范形态此前静默忽略，clear 图元按 dark 入
    # pad 候选且零披露；现逐条计数进 unreconciled
    # 动态键、不应用极性（不猜 C/D）。零计数 schema
    # 不变。
    malformed_polarity_command_count: int = 0
    # 畸形 region 内/边界命令计数（Round TU）：region
    # 语句（G36..G37）内只许 D01/D02 与插补/象限
    # modal，%LP 极性与 Dnn 光圈选择此前照常生效
    # ——dark region 内 %LPC 使其后环点整段丢弃、
    # 环集截断仍按 dark 判面积，极性还泄漏 region
    # 后 flash；Dnn 选择同样泄漏。嵌套 G36 此前静默
    # 放弃未收尾环集、孤立 G37 静默无披露。现逐条
    # 计数进 unreconciled 动态键：region 内 LP/Dnn
    # 不应用（region 极性以 G36 时为准），嵌套 G36
    # 先把旧环集按 unclosed 入列再开新 region。
    # 零计数 schema 不变。
    malformed_region_command_count: int = 0
    # 畸形 %MO 单位命令计数（Round UG）：%MOINX*%/
    # %MO IN*%/%moin*% 等非规范形态此前静默忽略，
    # 其后光圈孔径与坐标按旧单位判（英制光圈误判
    # 小 25.4 倍）且零披露；现逐条计数进
    # unreconciled 动态键、不应用（不猜 MM/IN），
    # %AB 模板内畸形 %MO 同整块降级 bounds。
    # region 语句内 %MO（规范形态亦然）按畸形
    # region 命令计数不应用：region 是单一图元，
    # 中途切换单位使环点混缩放。零计数 schema 不变。
    malformed_unit_command_count: int = 0
    # 畸形/未应用 %FS 格式命令计数（Round UH）：
    # 此前任意两大写字母模式（%FSZZ/%FSLI 增量
    # 记法）照常生效只取 X 小数位，尾零省略
    # %FSTA 按首零省略解码（1.0 误判 1e-6），
    # 畸形形态（小写/空格/缺字段）静默忽略坐标
    # 按默认 5 位错位十倍，region 内 %FS 照常
    # 生效使环点混缩放且泄漏。现规范 %FSLA/
    # %FSTA 按 X/Y 各自整数/小数位与零省略模式
    # 解码，其余形态逐条计数不应用（不猜模式），
    # region 内 %FS 按畸形 region 命令计数不应用。
    # 零计数 schema 不变。
    malformed_format_command_count: int = 0

    @staticmethod
    def _is_outline_stroke(stroke: _Stroke) -> bool:
        """闭合/多点 pad stroke 是 outline 形态，不是两焊脚开放连线。

        点数 >2（多点/轮廓），或 2 点首尾重合（闭合/退化轮廓）时，
        端点是轮廓角点而非焊盘中心（Round ND，NA S1-1/S2-10）。
        单点 flash 与两点开放 stroke 是当前语料的正常形态，不在此列。
        """
        return stroke.n > 2 or (
            stroke.n == 2 and stroke.point(0) == stroke.point(1)
        )

    @property
    def outline_stroke_count(self) -> int:
        """降级为未覆盖计数的闭合/多点 pad stroke 数。"""
        return sum(
            1 for stroke in self.pad_strokes if self._is_outline_stroke(stroke)
        )

    @property
    def unreconciled_counts(self) -> dict[str, int]:
        """非零的未对账图元计数；全零时为空 dict（报告不加动态文案）。"""
        counts = {
            "regions": self.region_count,
            "clear_primitives": self.clear_primitive_count,
            "step_repeat_blocks": self.step_repeat_block_count,
            "step_repeat_instances": self.step_repeat_instance_count,
            "step_repeat_malformed_blocks": (
                self.step_repeat_malformed_block_count
            ),
            "step_repeat_expanded_endpoints": len(
                self.step_repeat_expanded_endpoints
            ),
            "step_repeat_expansion_downgraded_blocks": (
                self.step_repeat_expansion_downgraded_block_count
            ),
            "step_repeat_expanded_via_points": (
                self.step_repeat_expanded_via_point_count
            ),
            "step_repeat_expanded_track_segments": (
                self.step_repeat_expanded_track_segment_count
            ),
            "step_repeat_expanded_regions": (
                self.step_repeat_expanded_region_count
            ),
            "step_repeat_unexpanded_regions": (
                self.step_repeat_unexpanded_region_count
            ),
            "step_repeat_unexpanded_clear_primitives": (
                self.step_repeat_unexpanded_clear_primitive_count
            ),
            "step_repeat_unexpanded_draws": (
                self.step_repeat_unexpanded_draw_count
            ),
            "outline_strokes": self.outline_stroke_count,
            "unapplied_deprecated_commands": (
                self.unapplied_deprecated_command_count
            ),
            "unclosed_aperture_blocks": (
                self.unclosed_aperture_block_count
            ),
            "unclosed_macro_blocks": (
                self.unclosed_macro_block_count
            ),
            "extra_aperture_parameters": (
                self.extra_aperture_parameter_count
            ),
            "malformed_polarity_commands": (
                self.malformed_polarity_command_count
            ),
            "malformed_region_commands": (
                self.malformed_region_command_count
            ),
            "malformed_unit_commands": (
                self.malformed_unit_command_count
            ),
            "malformed_format_commands": (
                self.malformed_format_command_count
            ),
        }
        return {key: value for key, value in counts.items() if value}

    @property
    def step_repeat_pitch_summary_mm(self) -> dict[str, float] | None:
        """格式良好 step-repeat 块的 pitch 范围；无此类块时 None。"""
        if not self.step_repeat_pitches_mm:
            return None
        return {
            "min_i": round(
                min(pitch[0] for pitch in self.step_repeat_pitches_mm), 6
            ),
            "max_i": round(
                max(pitch[0] for pitch in self.step_repeat_pitches_mm), 6
            ),
            "min_j": round(
                min(pitch[1] for pitch in self.step_repeat_pitches_mm), 6
            ),
            "max_j": round(
                max(pitch[1] for pitch in self.step_repeat_pitches_mm), 6
            ),
        }

    @staticmethod
    def _stroke_endpoints(strokes: Sequence[_Stroke]) -> list[Point]:
        out: list[Point] = []
        for stroke in strokes:
            if stroke.n == 0 or GerberLayer._is_outline_stroke(stroke):
                # outline stroke 端点不作焊盘中心候选，改计入
                # outline_strokes_uncovered 并在报告动态披露。
                continue
            out.append(stroke.point(0))
            if stroke.n > 1:
                out.append(stroke.point(stroke.n - 1))
        return out

    @property
    def pad_endpoints(self) -> list[Point]:
        # 基础端点 + step-repeat 非原点实例展开端点（Round NP）；
        # 无展开时与引入展开前逐字一致。
        return self._stroke_endpoints(self.pad_strokes) + list(
            self.step_repeat_expanded_endpoints
        )


@dataclass
class PadSource:
    designator: str
    number: str
    net: str
    center_mil: Point
    center_mm: Point
    width_mm: float
    height_mm: float
    hole_diameter_mm: float | None = None
    pad_id: str = ""
    layer_id: str = ""


@dataclass
class ComponentSource:
    designator: str
    center_mil: Point
    center_mm: Point
    rotation: float
    mirror: bool
    # 装配排除标志（Round VQ）：KiCad footprint
    # (attr dnp exclude_from_bom
    # exclude_from_pos_files) 此前不入模，BOM/PnP
    # 对账对合法排除器件照报 MISSING。EDA 源无
    # 此形态恒 False，口径不变。
    dnp: bool = False
    exclude_from_bom: bool = False
    exclude_from_pos_files: bool = False


@dataclass
class TrackSource:
    """源 LINE 记录（Round NH）：层归属明确，可逐层对账。"""

    layer_id: str
    net: str
    start_mm: Point
    end_mm: Point
    width_mm: float


@dataclass(frozen=True)
class PourSource:
    """源浇铜候选（Round NI）：POUR 意图外框或铜层 FILL/POLY。

    只收单环闭合 ``L`` 多边形（mm）；多环/曲线/未闭合 path 不猜、
    计入 ``PcbModel.pour_uncovered_count``。ring 不含重复闭合点。
    """

    layer_id: str
    net: str
    kind: str
    ring_mm: tuple[Point, ...]


@dataclass(frozen=True)
class ArcPourProbe:
    """单环弧边源浇铜的精确面积/周长/质心（Round NK/NL）。

    宿主记录仍计入 ``source_arc_segment_count``；可精确计算者
    不再计入 ``pour_uncovered_count``，在层已映射时进逐层浇铜
    披露匹配（只披露、不报 finding），层未映射时计入
    ``source_pours_without_mapped_layer_count`` 降级披露。
    """

    layer_id: str
    kind: str
    area_mm2: float
    perimeter_mm: float
    arc_segment_count: int
    centroid_mm: Point = (0.0, 0.0)
    edge_count: int = 0


@dataclass
class PcbModel:
    path: str
    components: dict[str, ComponentSource]
    pads: list[PadSource]
    holes: list[tuple[str, str, Point, float | None]]
    layers: dict[str, dict[str, str]] = field(default_factory=dict)
    # 源 VIA 中心（mm）与孔径（mm），Round NG 过孔对账用；
    # holes 仍含过孔+带孔焊盘，口径不变。
    vias: list[tuple[Point, float]] = field(default_factory=list)
    # 源 LINE 走线段（mm），Round NH 走线对账用。
    lines: list[TrackSource] = field(default_factory=list)
    # 源浇铜候选与不可解析浇铜记录数，Round NI region 对账用。
    pours: list[PourSource] = field(default_factory=list)
    pour_uncovered_count: int = 0
    # 源弧披露（Round NJ）：浇铜候选 path 内 ARC/CARC 段数（宿主
    # 记录已计入 pour_uncovered_count，此为弧段级显式计数）与
    # PCB 文档独立 ARC/CARC 记录数（形态未钉、不解析几何）。
    source_arc_segment_count: int = 0
    arc_record_uncovered_count: int = 0
    # 畸形变换输入计数（Round NV，与 check1/check2/extract 同
    # 口径）：PCB COMPONENT 实际取用的 angle/rotation 与
    # isMirror/mirror 值畸形时计数披露、回退既有默认。
    malformed_rotation_inputs: int = 0
    malformed_mirror_inputs: int = 0
    # 畸形 PAD 字段计数（Round OM，queue H seed step 6）：PAD
    # centerX/centerY、defaultPad width/height、hole width/height
    # 畸形时计数披露、回退既有默认 0.0。键名带 check4 前缀，
    # 与 check3 的 malformed_pad_* 分开，避免混口径。
    malformed_check4_pad_center_inputs: int = 0
    malformed_check4_pad_size_inputs: int = 0
    malformed_check4_pad_hole_inputs: int = 0
    # 畸形 COMPONENT 位置计数（Round ON，queue H seed step 7）：
    # PCB COMPONENT x/y 畸形时计数披露、回退既有默认 0.0。
    malformed_check4_position_inputs: int = 0
    # 畸形 VIA 字段计数（Round OO，queue H seed step 8）：PCB VIA
    # centerX/centerY 与 holeDiameter 畸形时计数披露、回退既有
    # 默认 0.0。holeDiameter 是入模门控字段：畸形回退 0.0 后按
    # 既有 <=0 过滤整条丢弃，但畸形本身计数（否则该键恒为 0）；
    # center 仅在记录实际入模（holeDiameter 合法 >0）时计数。
    malformed_check4_via_center_inputs: int = 0
    malformed_record_lines: int = 0
    malformed_record_duplicate_keys: int = 0
    malformed_record_nonfinite_constants: int = 0
    malformed_check4_via_hole_inputs: int = 0
    # 畸形 LINE 字段计数（Round OP，queue H seed step 9）：PCB
    # LINE startX/startY/endX/endY 与 width 畸形时计数披露、
    # 回退既有默认 0.0。入模门控是键齐全（layerId+四端点），
    # 不是字段值：畸形值回退后记录仍入模，故只计实际入模
    # 记录（缺键墓碑不计），无 VIA holeDiameter 式丢弃例外。
    malformed_check4_line_endpoint_inputs: int = 0
    malformed_check4_line_width_inputs: int = 0
    # 畸形 layerId 计数（Round OR，queue H seed step 11）：LAYER 定义、
    # PAD 定义、入模 LINE 与 PCB POUR/FILL/POLY 候选的 layerId 此前
    # 被 str() 静默接受为互异层标签，畸形时计数披露、回退各点既有
    # 默认/回退链；None/缺失视为未设不计数，缺键/非 PCB 墓碑不计。
    malformed_check4_layer_id_inputs: int = 0
    # 畸形 netName 计数（Round OS，queue H seed step 12）：入模
    # LINE 与 PCB POUR/FILL/POLY 候选的 netName 此前被
    # str(... or "") 静默接受为互异网络标签（或 falsy 值静默变
    # 空），畸形时计数披露、回退既有默认 ""；None/缺失视为
    # 未设不计数，非 PCB/缺键墓碑/未取用候选不计。netName 在
    # 两处都只是标签（LINE 发现文案、PourSource 存储），不是
    # 入模门控，故只计实际取用记录。
    malformed_check4_net_name_inputs: int = 0
    # 畸形 DOCHEAD docType 计数（Round OT，queue H seed step 13）：
    # docType 是整文档值门控（=="PCB" 才准入 COMPONENT/PAD_NET/
    # VIA/LINE/ARC/CARC/POUR/FILL/POLY），此前 str() 静默强制后
    # 非字符串值使该文档全部 PCB 记录无披露地失效。畸形时计数
    # 披露、回退 ""（门控结果不变：无非字符串 JSON 值 str()
    # 强制为 "PCB"）；None/缺失视为未设不计数。逐 DOCHEAD
    # 记录计数，多文档文件各自判定。
    malformed_check4_doc_type_inputs: int = 0
    # 畸形 LAYER layerType 计数（Round OU，queue H seed step 14）：
    # layerType 是分类门控而非标签（top/bottom/signal/inner*
    # 决定 FILL/POLY 浇铜候选与 _is_copper_source_layer 铜层
    # 判定），此前 str() 静默强制后非字符串值把铜层重分类为
    # 非铜层无披露。畸形时计数披露、回退 ""（分类结果不变：
    # 无非字符串 JSON 值 str() 强制为铜层类型）；None/缺失
    # 视为未设不计数。只计实际取用记录（resolved layer_id
    # 非空才存储），逐记录计数、后写覆盖不免计。
    malformed_check4_layer_type_inputs: int = 0
    # 畸形 LAYER layerName 计数（Round OV，queue H seed step 15）：
    # layerName 不是纯标签：SIGNAL 层须 layerName 归一化后
    # inner* 才判铜层（_is_copper_source_layer），且
    # _map_copper_layer 以其归一化值匹配 Gerber G04 Layer 头。
    # 此前 str() 静默强制后非字符串值使铜层分类/映射无披露
    # 失效（个别 list/dict 包裹值还经归一化去标点偶然判铜/
    # 映射成功）。畸形时计数披露、回退 ""（不猜回铜层）；
    # None/缺失视为未设不计数。只计实际取用记录（resolved
    # layer_id 非空才存储），逐记录计数、后写覆盖不免计。
    malformed_check4_layer_name_inputs: int = 0
    # 畸形 PAD_NET padNet 计数（Round OW，queue H seed step 16）：
    # padNet 是焊盘的网络标签，决定焊盘发现（缺失/尺寸）的
    # 网络归因。此前 str(... or "") 静默强制后非字符串值变成
    # 互异网络标签（falsy 值静默变空），无披露。畸形时计数
    # 披露、回退 ""；None/缺失视为未设不计数（此前两者同为
    # ""）。只计实际取用记录（PCB 文档且 head id >= 4 段），
    # 逐记录计数、后写覆盖不免计。
    malformed_check4_pad_net_inputs: int = 0
    # 畸形 ATTR Designator value 计数（Round OX，queue H seed
    # step 17）：Designator value 是器件位号，决定 BOM/PnP
    # 对账连接与焊盘归因。此前 str(... or "") 静默强制后
    # 非字符串值变成互异位号（falsy 值静默变空、器件随
    # if not designator 门整条丢弃），无披露。畸形时计数
    # 披露、回退 ""（真值畸形由此也丢器件，行为变化明示）；
    # None/缺失视为未设不计数（此前两者同为 ""）。只计实际
    # 取用记录（parentId 非空且 key == "Designator"，ATTR
    # 无 doc 门控），逐记录计数、setdefault 丢弃的重复记录
    # 已取用仍计数。
    malformed_check4_designator_value_inputs: int = 0
    # 畸形 PAD num 计数（Round OY，queue H seed step 18）：
    # PAD num 是回退焊盘号（PAD_NET 链接号为空时才取用），
    # 决定焊盘发现归因。此前 str(body.get("num", "")) 静默
    # 强制后非字符串值变成互异焊盘号（含 0 -> "0"、None
    # -> "None"），无披露。畸形时计数披露、回退 ""；
    # None/缺失视为未设不计数（None 的 "None" 只是 str()
    # 伪影、非真实焊盘号，与缺失/"" 同为未设）。只计实际
    # 取用记录（pad id 非空，PAD 无 doc 门控），逐记录
    # 计数、后写覆盖的先写记录已取用仍计数；链接号非空
    # 时回退不生效，但 num 已取用仍计数。
    malformed_check4_pad_num_inputs: int = 0
    # 畸形 ATTR key 计数（Round QQ，queue H seed step 62）：
    # key 是 ATTR 记录的门控键（只认精确 "Designator"
    # 才读 parentId/value 挂位号）。此前
    # str(body.get("key", "")) 静默强制后非字符串值变成
    # 互异字符串（123 -> "123"、None -> "None"），无披露。
    # 畸形时计数披露、回退 ""（记录不作 Designator，与
    # 此前非 "Designator" 同态；无 JSON 非字符串能强制成
    # "Designator"，行为不变）。None/缺失视为未设不计数；
    # 在场非字符串（含 0/False/[]）逐 ATTR 记录计数（本
    # 站点每条 ATTR 均读 key，无 doc 门控、无前置门）。
    malformed_check4_attr_key_inputs: int = 0
    # 畸形 ATTR parentId 计数（Round OZ，queue H seed
    # step 19）：parentId 是 Designator 的连接键，决定
    # 位号挂到哪个器件。此前 str(... or "") 静默强制后
    # 非字符串值变成互异 parent（123 -> "123" 可误连
    # 同名器件，falsy 值静默丢记录），无披露。畸形时
    # 计数披露、回退 ""（记录不取用，与 falsy 此前
    # 同态；真值畸形由此不再误连，行为变化明示）；
    # None/缺失视为未设不计数（此前两者同为 ""）。
    # 只计实际取用记录（key == "Designator" 才读
    # parentId 作连接键，ATTR 无 doc 门控）；非
    # Designator 记录的 parentId 从不作连接键，不计。
    malformed_check4_attr_parent_id_inputs: int = 0
    # 畸形 PAD_NET head-id 器件段计数（Round PA，queue H
    # seed step 20）：parts[1] 是焊盘链接的器件连接键，
    # 决定焊盘挂到哪个器件。此前 str(parts[1]) 静默
    # 强制后非字符串段变成互异器件（123 -> "123" 可
    # 误连同名器件；此处无 or ""，0/False/None 亦成
    # "0"/"False"/"None"），无披露。畸形时计数披露、
    # 回退 ""（链接挂不到任何器件、焊盘丢弃，行为
    # 变化明示）；None 段视为未设不计数（"None" 只是
    # str() 伪影，与空段同为未设）。只计实际取用记录
    # （PCB 文档且 head id >= 4 段）；短 id/非 PCB
    # 记录未取用，不计。后写覆盖先写时先写已取用
    # 仍计数；畸形记录仍存储（器件段 ""），可覆盖
    # 先写合法链接。
    malformed_check4_pad_net_component_id_inputs: int = 0
    # 畸形 PAD_NET head-id 焊盘段计数（Round PB，queue H
    # seed step 21）：parts[3] 是焊盘链接的字典连接键，
    # 决定链接挂到哪个 PAD 几何（pad_nets[pad_id] 后查
    # pads_raw.get(pad_id)）。此前 str(parts[3]) 静默强制
    # 后非字符串段变成互异焊盘键（123 -> "123" 可误连
    # id 恰为 "123" 的 PAD；此处无 or ""，0/False/None
    # 亦成 "0"/"False"/"None"），无披露。畸形时计数披露、
    # 回退 ""（存于空键，PAD 分支跳过空 pad id 故挂不到
    # 任何 PAD，链接丢弃，行为变化明示）；None 段视为
    # 未设不计数（"None" 只是 str() 伪影，与空段同为
    # 未设）。只计实际取用记录（PCB 文档且 head id >= 4
    # 段）；短 id/非 PCB 记录未取用，不计。畸形记录仍
    # 存储于 ""，不会覆盖真实 PAD 的合法链接；同 "" 键
    # 后写覆盖时先写已取用仍计数；padNet 与本段同记录
    # 独立判定，双畸形时各计一次。
    malformed_check4_pad_net_pad_id_inputs: int = 0
    # 畸形 PAD_NET head-id 焊盘号段计数（Round PC，queue H
    # seed step 22）：parts[2] 是焊盘链接号，成为
    # PadSource.number（number or PAD num 回退），决定
    # 焊盘发现/标签归因。此前 str(parts[2]) 静默强制后
    # 非字符串段变成互异焊盘号（123 -> "123"；此处无
    # or ""，0/False/None 亦成 "0"/"False"/"None"，且
    # 真值强制结果阻断 PAD num 回退），无披露。畸形时
    # 计数披露、回退 ""（空链接号经 number or ... 回退
    # PAD num，行为变化明示）；None 段视为未设不计数
    # （"None" 只是 str() 伪影，与空段同为未设，此前
    # 却阻断回退）。只计实际取用记录（PCB 文档且 head
    # id >= 4 段）；短 id/非 PCB 记录未取用，不计。
    # 同焊盘后写覆盖先写时先写已取用仍计数，后写者胜；
    # parts[1]/parts[3]/padNet 与本段同记录独立判定，
    # 双畸形时各计一次。
    malformed_check4_pad_net_number_inputs: int = 0
    # 畸形 LAYER head-id 层号段计数（Round PD，queue H
    # seed step 23）：parts[1] 是层定义字典键的回退来源
    # （body layerId 未设/畸形时作 unset/fallback 传入
    # _layer_id），决定 layers 键，进而铜层分类与
    # Gerber 层映射。此前 str(parts[1]) 静默强制后
    # 非整数段变成互异层键（"1" -> "1" 可误连真实层
    # 1 并覆盖其定义；True/1.5/["1"]/None 亦成
    # "True"/"1.5"/"['1']"/"None"；合法整数值 float
    # 1.0 成互异键 "1.0"），无披露。合法口径随
    # _layer_id（非 bool 整数或整数值有限 float，
    # 规范化 str(int(...))，1.0 -> "1"）；畸形时计数
    # 披露、回退 ""（层不存储，不覆盖真实层定义，
    # 行为变化明示）；None 段/缺段视为未设不计数
    # （"None" 只是 str() 伪影）。只计实际取用记录：
    # body layerId 合法时 head 段未取用，畸形亦不计；
    # body 未设/畸形时 head 段被取用才判定（body
    # 畸形另计 malformed_check4_layer_id_inputs，
    # 双畸形各计一次且层不存储，layerType/layerName
    # 因层未存储未取用不计）。LAYER 分支无 doc_type
    # 门（既有语义不变），非 PCB 文档/DOCHEAD 前的
    # 记录同样取用计数。
    malformed_check4_layer_head_id_inputs: int = 0
    # 畸形 PAD head/body id 计数（Round PE，queue H seed
    # step 24）：PAD 记录 id 是 pads_raw 的字典键，
    # 随后与 PAD_NET 焊盘段（Round PB 起只认字符串）
    # 连接键 pad_nets[pad_id] 对表决定焊盘几何挂接。
    # 此前 str(rec.head.get("id", body.get("id", "")))
    # 静默强制：int 123 -> "123" 可误连 PAD_NET 对
    # "123" 的链接；None head id -> "None" 阻断 body
    # 回退（.get 只在键缺失时才落 body）。现合法 =
    # 字符串原样；head id 缺失/None 视为未设、落
    # body id（body id 自身按同规则判定：缺失/None
    # 未设不计数，在场畸形计数）；在场但畸形的 head
    # id 逐取用 PAD 记录计一次
    # （malformed_check4_pad_id_inputs）并回退 ""
    # （记录跳过，如空 id 既有行为），不从不同命名
    # 空间的 body id 猜身份。PAD 分支无 doc_type 门
    # （既有语义不变），非 PCB 文档/DOCHEAD 前的
    # 记录同样取用计数；畸形跳过时 num/layerId 等
    # 字段未取用不计。
    malformed_check4_pad_id_inputs: int = 0
    # 畸形 COMPONENT head/body id 计数（Round PF，queue H
    # seed step 25）：COMPONENT 记录 id 是 components_raw
    # 的字典键，随后与 ATTR parentId（Designator 归属，
    # Round OZ 起只认字符串）及 PAD_NET 器件段 parts[1]
    # （Round PA 起只认字符串）连接键对表。此前
    # str(rec.head.get("id", body.get("id", "")))
    # 静默强制：int 123 -> "123" 可误连 ATTR/PAD_NET
    # 对 "123" 的连接；None head id -> "None" 阻断 body
    # 回退（.get 只在键缺失时才落 body）。现合法 =
    # 字符串原样；head id 缺失/None 视为未设、落
    # body id（body id 自身按同规则判定：缺失/None
    # 未设不计数，在场畸形计数）；在场但畸形的 head
    # id 逐取用 PCB COMPONENT 记录计一次
    # （malformed_check4_component_id_inputs）并回退 ""
    # （记录跳过，如空 id 既有行为），不从不同命名
    # 空间的 body id 猜身份。COMPONENT 分支有
    # doc_type == "PCB" 门（既有语义不变），非 PCB
    # 文档/DOCHEAD 前的记录未取用不计数；畸形跳过时
    # x/y/angle/mirror 等字段未取用不计。
    malformed_check4_component_id_inputs: int = 0
    # 单环弧边源浇铜精确面积/周长/质心（Round NK/NL，只披露）。
    arc_pour_probes: list[ArcPourProbe] = field(default_factory=list)


@dataclass
class DrillPoint:
    x: float
    y: float
    diameter: float | None
    source: str
    # 槽/铣段另一端点（Round TQ）：G85 槽两端与 route
    # 进给段两端互记伙伴坐标，孔对账按段几何匹配
    # （源槽孔中心落在段上即匹配），不再只认端点。
    segment_to: tuple[float, float] | None = None
    # route 弧段采样中间点（Round TR，TQ 交叉残留）：
    # G02/G03 弧此前按弦对账，源孔落弧上误报
    # MISSING+EXTRA、落弦上假匹配。现按 I/J 圆心
    # 采样折线，两端互记反序中间点，对账按折线段。
    segment_via: tuple[tuple[float, float], ...] = ()


# ---------------------------------------------------------------------------
# 文本 / CSV helpers
# ---------------------------------------------------------------------------


def _read_csv_text(path: str | Path) -> tuple[str, str]:
    raw = Path(path).read_bytes()
    if raw.startswith(codecs.BOM_UTF32_LE) or raw.startswith(codecs.BOM_UTF32_BE):
        return raw.decode("utf-32"), "utf-32"
    if raw.startswith(codecs.BOM_UTF16_LE):
        return raw.decode("utf-16"), "utf-16"
    if raw.startswith(codecs.BOM_UTF16_BE):
        return raw.decode("utf-16"), "utf-16"
    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig"), "utf-8"
    # UTF-16 无 BOM（Round TG）：此前 NUL 字节按 utf-8 解出带
    # NUL 的表头，Designator 永不命中、BOM 静默当不存在。
    # 按 NUL 落点奇偶判 LE/BE（ASCII 表头足够判别）。
    sample = raw[:512]
    if len(sample) >= 4 and b"\x00" in sample:
        even_nul = sample[0::2].count(0)
        odd_nul = sample[1::2].count(0)
        pairs = max(1, len(sample) // 2)
        if odd_nul > pairs * 0.3 and even_nul == 0:
            return raw.decode("utf-16-le", errors="replace"), "utf-16-le"
        if even_nul > pairs * 0.3 and odd_nul == 0:
            return raw.decode("utf-16-be", errors="replace"), "utf-16-be"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252"), "cp1252"


def _header_key(value: object) -> str:
    return re.sub(r"\s+", "", str(value)).casefold()


def _split_designators(value: object) -> list[str]:
    if value is None:
        return []
    text = str(value).strip().strip('"')
    if not text:
        return []
    # 空格分隔列表（Round TL）："R1 R2" 是常见 BOM 位号列表
    # 形态，此前整段当一个位号，R1 报 MISSING、"R1 R2" 报
    # EXTRA 双假。位号本身不含空白，按 [,;\s] 切分。
    return [part for part in re.split(r"[,;\s]+", text) if part]


def _parse_length_mm(value: object) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    # 只剥成对包裹引号（Round TH，TG 交叉残留）：此前 strip('"')
    # 把英寸记号 1" 的尾引号剥掉，1 英寸静默变 1.0mm（错 25.4 倍）。
    if len(text) >= 2 and text.startswith('"') and text.endswith('"'):
        text = text[1:-1].strip()
    if not text:
        return None
    # 指数段须整段捕获（Round RO）：此前 "1e999" 只匹配尾数
    # "1"、静默变 1.0mm 进 PnP 几何；现 float 得 inf 由下方
    # 有限守卫降级 None，有限指数（"1e5"）按真值解析。
    # 不完整指数（"1e"/"1e+"，Round RQ）同整段捕获，float
    # 抛 ValueError 降级 None，不截断尾数。
    # 整段锚定（Round TG）：此前 re.search 任意位置取数，
    # "abc5"→5、"- 5"→+5、"1.2.3"→1.2、"1,000.5"→1.0
    # 均静默错值进 PnP 几何。现只认整段数字+可选单位；
    # 逗号小数（"1,5"）保留，千分位形态拒绝降级 None。
    match = re.fullmatch(
        r"([-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d*)?)"
        r"\s*(mm|mil|inch|in|\"|″)?",
        text, re.IGNORECASE)
    if not match:
        return None
    if re.fullmatch(r"[-+]?\d+(,\d{3})+", match.group(1)):
        # 千分位/逗号小数二义形态（"1,000"、"12,345"，Round TH）：
        # 此前按逗号小数读成 1.0，与 TG 报告"千分位拒绝"表述矛盾。
        # 口径定为拒绝降级 None（上游计 malformed 披露），不猜；
        # "1,5"/"1000,5" 等无二义逗号小数保留。首段位数不限
        # （Round TI，TH 交叉残留）："1000,000" 此前漏网读成
        # 1000.0，与 "1,000" 拒绝口径不一致。
        return None
    try:
        number = float(match.group(1).replace(",", "."))
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    unit = (match.group(2) or "").lower()
    factor = 0.0254 if unit == "mil" else 25.4 if unit in (
        "inch", "in", '"', "″") else 1.0
    result = number * factor
    if abs(result) > _COORDINATE_BOUND:
        # 超大有限长度（1e308mm，Round RR）同阈值钳制降级。
        return None
    return result


def _delimited_table(path: str | Path) -> dict[str, object]:
    text, encoding = _read_csv_text(path)
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError(f"空表格：{path}")
    # 分隔符按表头行出现次数选（Round TG）：分号分隔（欧式
    # CSV）此前整行成单列、Designator 不命中静默当无 BOM。
    # 引号感知+表头校验回退（Round TH，TG 交叉残留）：引号内
    # 分隔符不计数；候选按计数降序逐个试解析，首个表头含
    # Designator 规范键者胜（Comment 列名含分号此前劫持分隔符，
    # Designator 整列丢失）；无一命中时回退计数最高者旧口径。
    def _outside_quotes(line: str, delim: str) -> int:
        count = 0
        in_quotes = False
        index = 0
        while index < len(line):
            char = line[index]
            if char == '"':
                if in_quotes and index + 1 < len(line) and line[index + 1] == '"':
                    index += 1
                else:
                    in_quotes = not in_quotes
            elif char == delim and not in_quotes:
                count += 1
            index += 1
        return count

    ranked = sorted(
        ("\t", ",", ";"),
        key=lambda d: -_outside_quotes(lines[0], d))
    if _outside_quotes(lines[0], ranked[0]) == 0:
        ranked = [","]
    parsed: list[list[str]] | None = None
    delimiter = ranked[0]
    first_error: csv.Error | None = None
    for candidate in ranked:
        try:
            rows = list(csv.reader(io.StringIO(text), delimiter=candidate))
        except csv.Error as exc:
            if first_error is None:
                first_error = exc
            continue
        if parsed is None:
            parsed = rows
            delimiter = candidate
        header_keys = {
            _header_key(cell) for cell in (rows[0] if rows else [])}
        if "designator" in header_keys:
            parsed = rows
            delimiter = candidate
            break
    if parsed is None:
        # 超大字段等 csv.Error 转 ValueError（Round TG）：
        # _find_csv 已跳过此类文件，parse_* 直调不再裸崩。
        raise ValueError(f"表格解析失败：{path}: {first_error}")
    if not parsed:
        raise ValueError(f"空表格：{path}")
    header = [str(cell).strip() for cell in parsed[0]]
    body: list[dict[str, str]] = []
    for row in parsed[1:]:
        if not any(str(cell).strip() for cell in row):
            continue
        cells = list(row)
        if len(cells) < len(header):
            cells.extend([""] * (len(header) - len(cells)))
        # 重复表头首列为准（Round TG）：dict(zip) 后列覆盖
        # 首列，首个 Designator 列位号静默丢失。
        row_dict: dict[str, str] = {}
        for key, cell in zip(header, cells):
            row_dict.setdefault(key, str(cell))
        body.append(row_dict)
    return {
        "text": text,
        "encoding": encoding,
        "delimiter": delimiter,
        "header": header,
        "rows": body,
    }
# ---------------------------------------------------------------------------
# BOM / Pick-and-Place
# ---------------------------------------------------------------------------

_PICKPLACE_KEYS = ("pick", "place", "coordinate", "pnp")


def _row_get(row: dict, canonical: str) -> str:
    """按表头规范键取值（Round TG）：大小写/空白变体
    （designator / MidX）此前不命中，整表静默当不存在。"""
    if canonical in row:
        return row[canonical]
    want = _header_key(canonical)
    for key, value in row.items():
        if _header_key(key) == want:
            return value
    return ""


def _find_csv(production_dir: Path, *, bom: bool) -> Path | None:
    files = sorted(p for p in production_dir.rglob("*") if p.is_file())
    candidates: list[Path] = []
    for path in files:
        if path.suffix.lower() not in {".csv", ".tsv", ".txt"}:
            continue
        try:
            table = _delimited_table(path)
        except (ValueError, csv.Error, UnicodeError):
            continue
        rows = table["rows"]  # type: ignore[assignment]
        header = table["header"]  # type: ignore[assignment]
        if not rows or "designator" not in {
                _header_key(cell) for cell in header}:
            continue
        lower = path.name.lower()
        keys = {_header_key(cell) for cell in header}
        if bom:
            if "bom" in lower or "bill" in lower:
                candidates.append(path)
            elif "quantity" in keys or "comment" in keys:
                candidates.append(path)
        else:
            if any(tag in lower for tag in _PICKPLACE_KEYS) or "midx" in keys:
                candidates.append(path)
    return candidates[0] if candidates else None


def parse_bom(path: str | Path) -> dict[str, object]:
    table = _delimited_table(path)
    designators: list[str] = []
    malformed_quantity = 0
    quantity_mismatch = 0
    has_quantity = "quantity" in {
        _header_key(cell) for cell in table["header"]}  # type: ignore[union-attr]
    for row in table["rows"]:  # type: ignore[union-attr]
        row_designators = _split_designators(_row_get(row, "Designator"))
        designators.extend(row_designators)
        if has_quantity:
            # Quantity 此前完全不读（Round TG）：垃圾值/与位号
            # 数不一致均静默。只计数披露，不改位号集合口径。
            raw_qty = _row_get(row, "Quantity").strip()
            try:
                qty = int(raw_qty)
            except ValueError:
                malformed_quantity += 1
            else:
                if qty != len(row_designators):
                    quantity_mismatch += 1
    info: dict[str, object] = {
        "path": str(path),
        "encoding": table["encoding"],  # type: ignore[union-attr]
        "delimiter": table["delimiter"],  # type: ignore[union-attr]
        "columns": table["header"],  # type: ignore[union-attr]
        "row_count": len(table["rows"]),  # type: ignore[union-attr]
        "designators": designators,
    }
    # 重复判定 casefold（Round TL）：R1 与 r1 是同一位号的
    # 大小写变体，此前不计重复、匹配时双双 EXTRA/MISSING。
    duplicates = len(designators) - len(
        {name.casefold() for name in designators})
    if duplicates:
        info["duplicate_designator_count"] = duplicates
    if malformed_quantity:
        info["malformed_quantity_rows"] = malformed_quantity
    if quantity_mismatch:
        info["quantity_mismatch_rows"] = quantity_mismatch
    return info


def parse_pick_and_place(path: str | Path) -> dict[str, object]:
    table = _delimited_table(path)
    positions: dict[str, Point] = {}
    duplicate_rows = 0
    malformed_position_rows = 0
    seen_designators: set[str] = set()
    for row in table["rows"]:  # type: ignore[union-attr]
        designators = _split_designators(_row_get(row, "Designator"))
        if not designators:
            continue
        # 重复计数与 BOM 同口径（Round TH，TG 交叉残留）：全部行
        # 位号出现次数减去重数，坐标畸形行也计；此前只计坐标
        # 合法行内的重复，畸形行首现的位号重复被低估。
        for name in designators:
            if name.casefold() in seen_designators:
                duplicate_rows += 1
            seen_designators.add(name.casefold())
        x = _parse_length_mm(_row_get(row, "Mid X"))
        y = _parse_length_mm(_row_get(row, "Mid Y"))
        if x is None or y is None:
            # 有位号无坐标此前静默跳过（Round TG），计数披露；
            # 下游仍按 PICKPLACE_DEVICE_MISSING 降级。
            malformed_position_rows += 1
            continue
        for name in designators:
            # 重复位号首个合法坐标为准，此前静默（Round TG）。
            positions.setdefault(name, (x, y))
    info: dict[str, object] = {
        "path": str(path),
        "encoding": table["encoding"],  # type: ignore[union-attr]
        "delimiter": table["delimiter"],  # type: ignore[union-attr]
        "columns": table["header"],  # type: ignore[union-attr]
        "row_count": len(table["rows"]),  # type: ignore[union-attr]
        "designators": list(positions),
        "positions_mm": {name: [round(pos[0], 6), round(pos[1], 6)]
                         for name, pos in positions.items()},
    }
    if duplicate_rows:
        info["duplicate_designator_count"] = duplicate_rows
    if malformed_position_rows:
        info["malformed_position_rows"] = malformed_position_rows
    return info
# ---------------------------------------------------------------------------
# 源 PCB
# ---------------------------------------------------------------------------


def _json_id(value: object) -> list:
    if not isinstance(value, str) or not value.startswith("["):
        return []
    try:
        out = json.loads(value)
    except (TypeError, ValueError):
        return []
    return out if isinstance(out, list) else []


def _float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return default
    if not math.isfinite(result):
        return default
    return result


_COORDINATE_BOUND = 1e9


def _transform_angle(value: object,
                     stats: dict[str, int] | None = None,
                     key: str = "malformed_rotation_inputs",
                     bound: float | None = None) -> float:
    """变换角只认有限 JSON 数字（int/float，非 bool）。

    ``None`` 视为未设（语料 ATTR rotation 有 null 形态），不计数；
    字符串数字、bool、NaN/inf 等畸形值不猜角度：计数披露并回退
    既有默认 0.0。此前 ``_float()`` 会静默接受 ``"90"`` 与
    ``True``（当 1°）。
    """
    if value is None:
        return 0.0
    result: float | None = None
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            # 超大 int（10**400）：math.isfinite/float 均溢出，
            # 按畸形计数回退，不让未捕获溢出中断解析（Round RF）。
            result = None
    if result is None or not math.isfinite(result) \
            or (bound is not None and abs(result) > bound):
        # bound（Round RR）：源坐标/几何量与 check1/2/3 入口
        # 同阈值 1e9 钳制，超大有限值（1e308）进几何乘法/
        # 平方溢出 inf；超界与畸形同口径计数回退 0.0。
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1
        return 0.0
    return result


def _strict_coordinate(value: object,
                       stats: dict[str, int] | None,
                       key: str) -> float | None:
    """源坐标严格判定共用核（Round RU，与 check3 同口径）：``None``
    未设回退 0.0 不计数；已计数畸形/超界（字符串、bool、NaN/inf、
    超大 int、|值|>1e9）逐坐标计数并返回 ``None``，由 loader 整条
    跳过，不回退 0.0 搬原点造假几何。含界 1e9 合法。"""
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


def _pad_center(value: object,
                stats: dict[str, int] | None = None) -> float | None:
    """PAD 中心 centerX/centerY 严格判定（Round OM，RU 整 pad 跳过）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_check4_pad_center_inputs``，按坐标逐个计）；
    ``None`` 视为未设回退 0.0 不计数。已计数畸形/超界返回
    ``None``，由 loader 整 pad 定义跳过（Round RU，与 check3 RT
    同口径）：此前回退 0.0 把焊盘搬到器件原点，fixture 全 pad
    中心畸形时四焊盘两两重合于器件原点 x。计数口径不变。
    """
    return _strict_coordinate(
        value, stats, "malformed_check4_pad_center_inputs")


def _pad_size(value: object,
              stats: dict[str, int] | None = None) -> float:
    """PAD 外形 ``defaultPad`` width/height 严格判定（Round OM）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_check4_pad_size_inputs``，按字段逐个计）；
    回退值仍为既有默认 0.0，``None`` 视为未设不计数。
    """
    return _transform_angle(
        value, stats, "malformed_check4_pad_size_inputs", _COORDINATE_BOUND)


def _pad_hole_size(value: object,
                   stats: dict[str, int] | None = None) -> float:
    """PAD 钻孔 ``hole`` width/height 严格判定（Round OM）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0（孔随之消失），均无披露。计数键独立
    （``malformed_check4_pad_hole_inputs``，按字段逐个计）；
    回退值仍为既有默认 0.0，``None`` 视为未设不计数。仅在
    ``hole`` 为 dict 时调用（既有分支语义不变）。
    """
    return _transform_angle(
        value, stats, "malformed_check4_pad_hole_inputs", _COORDINATE_BOUND)


def _component_position(value: object,
                        stats: dict[str, int] | None = None) -> float:
    """COMPONENT 位置 x/y 严格判定（Round ON）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_check4_position_inputs``，按坐标逐个计）；
    回退值仍为既有默认 0.0，``None`` 视为未设不计数。
    """
    return _transform_angle(
        value, stats, "malformed_check4_position_inputs", _COORDINATE_BOUND)


def _via_center(value: object,
                stats: dict[str, int] | None = None) -> float | None:
    """VIA 中心 centerX/centerY 严格判定（Round OO，RU 整 via 跳过）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_check4_via_center_inputs``，按坐标逐个计）；
    ``None`` 视为未设回退 0.0 不计数。已计数畸形/超界返回
    ``None``，由 loader 整 via 跳过（Round RU，与 check3 同
    口径）：此前回退 0.0 把源过孔搬到 (0,0)mm 参与对账。仅在
    holeDiameter 合法 >0、记录实际入模时调用。
    """
    return _strict_coordinate(
        value, stats, "malformed_check4_via_center_inputs")


def _via_hole(value: object,
              stats: dict[str, int] | None = None) -> float:
    """VIA 孔径 holeDiameter 严格判定（Round OO）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0 后整条 VIA 被 <=0 过滤丢弃，均无披露。
    计数键独立（``malformed_check4_via_hole_inputs``，按字段计）；
    回退值仍为既有默认 0.0，``None`` 视为未设不计数。畸形回退
    0.0 后仍按既有过滤丢弃记录，但计数保留——该字段是入模
    门控，不计数则畸形丢弃永远不可见。
    """
    return _transform_angle(
        value, stats, "malformed_check4_via_hole_inputs", _COORDINATE_BOUND)


def _line_endpoint(value: object,
                   stats: dict[str, int] | None = None) -> float:
    """LINE 端点 startX/startY/endX/endY 严格判定（Round OP）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_check4_line_endpoint_inputs``，按坐标逐个计）；
    回退值仍为既有默认 0.0，``None`` 视为未设不计数。仅在
    layerId+四端点键齐全、记录实际入模时调用。
    """
    return _transform_angle(
        value, stats, "malformed_check4_line_endpoint_inputs", _COORDINATE_BOUND)


def _line_width(value: object,
                stats: dict[str, int] | None = None) -> float:
    """LINE 线宽 width 严格判定（Round OP）。

    此前走 ``_float`` 静默回退：``"1000"`` 被当 1000、``True`` 被当
    1、垃圾值静默变 0，均无披露。计数键独立
    （``malformed_check4_line_width_inputs``，按字段计）；回退值
    仍为既有默认 0.0，``None``（含键缺失）视为未设不计数。
    width 不是入模门控：畸形回退 0.0 后记录仍入模，只计实际
    入模记录。
    """
    return _transform_angle(
        value, stats, "malformed_check4_line_width_inputs", _COORDINATE_BOUND)


def _is_legal_layer_id(value: object) -> bool:
    """层号合法口径（Round OR/PD 共用）：非 bool 整数，
    或整数值有限 float。整数先行判定，任意大整数合法
    （``math.isfinite`` 对超大 int 会溢出，不走 float
    路径）；``None`` 不是合法层号（未设由调用方处理）。
    """
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value) \
        and int(value) == value


def _layer_id(value: object,
              stats: dict[str, int] | None = None,
              unset: str = "",
              fallback: str = "") -> str:
    """``layerId`` 严格判定（Round OR）。

    层号在语料/层表中恒为整数（LAYER/PAD/LINE/POLY/FILL 均为 int），
    故只认非 bool 整数或整数值有限 float（与 check3 Round OQ
    ``_layer_id`` 同口径）；``"1000"``/``True``/``"junk"``/NaN/
    小数此前被 ``str()`` 静默变成互异层标签，无披露。现畸形值
    逐个计数（``malformed_check4_layer_id_inputs``）并回退调用方
    既有默认/回退链；``None``/缺失视为未设，返回 ``unset`` 不计数。
    合法值规范化为整数字符串（``1.0`` -> ``"1"``），与此前 int
    语料的 ``str(int)`` 结果一致。只对实际取用的记录判定。
    """
    if value is None:
        return unset
    if not _is_legal_layer_id(value):
        if stats is not None:
            stats["malformed_check4_layer_id_inputs"] = \
                stats.get("malformed_check4_layer_id_inputs", 0) + 1
        return fallback
    return str(int(value))


def _layer_head_id(value: object,
                   stats: dict[str, int] | None = None) -> str:
    """``LAYER`` head-id 层号段 ``parts[1]`` 严格判定
    （Round PD）。

    层号段在语料中恒为整数（``["LAYER", 1]``），是
    body ``layerId`` 未设/畸形时层定义字典键的回退
    来源（作 ``unset``/``fallback`` 传入 ``_layer_id``），
    键决定铜层分类与 Gerber 层映射。此前
    ``str(parts[1])`` 把 ``"1"`` 静默强制为 ``"1"``，
    可误连真实层 1 并覆盖其定义；``True``/``1.5``/
    ``["1"]``/``None`` 亦成互异层键 ``"True"``/
    ``"1.5"``/``"['1']"``/``"None"``，合法整数值
    float ``1.0`` 成互异键 ``"1.0"``，均无披露。现
    合法口径随 ``_layer_id``（``_is_legal_layer_id``：
    非 bool 整数或整数值有限 float，规范化
    ``str(int(...))``，``1.0`` -> ``"1"``）；畸形段
    逐取用记录计数
    （``malformed_check4_layer_head_id_inputs``）并
    回退 ``""``——分支跳过空层号，层不存储、不覆盖
    真实层定义，是明示的行为变化，不猜回层号。
    ``None`` 段/缺段（调用方传 ``None``）视为未设，
    返回 ``""`` 不计数：与既有 ``malformed_*_inputs``
    统一口径一致，且 ``"None"`` 只是 ``str()`` 伪影。
    只对实际取用的记录调用：body ``layerId`` 合法时
    head 段未取用，调用方不判定、不计数；body 未设/
    畸形时才判定（body 畸形另计
    ``malformed_check4_layer_id_inputs``，双畸形各
    计一次）。LAYER 分支无 doc_type 门（既有语义），
    非 PCB 文档/DOCHEAD 前记录同样取用计数。
    """
    if value is None:
        return ""
    if not _is_legal_layer_id(value):
        if stats is not None:
            stats["malformed_check4_layer_head_id_inputs"] = \
                stats.get(
                    "malformed_check4_layer_head_id_inputs", 0) + 1
        return ""
    return str(int(value))


def _pad_id(value: object,
            stats: dict[str, int] | None = None) -> str:
    """``PAD`` head/body id 严格判定（Round PE）。

    PAD 记录 id 是 ``pads_raw`` 的字典键，随后与
    ``PAD_NET`` 焊盘段（Round PB 起只认字符串）的
    连接键对表决定焊盘几何挂接。此前
    ``str(rec.head.get("id", body.get("id", "")))``
    静默强制：``123`` -> ``"123"`` 可误连 PAD_NET
    对 ``"123"`` 的链接，``True``/``["p1"]`` 等亦
    成互异键；``None`` head id -> ``"None"`` 阻断
    body 回退（``.get`` 只在 head 键缺失时落 body）。
    现只认字符串原样返回；``None``/缺失视为未设，
    返回 ``""`` 不计数（与既有 ``malformed_*_inputs``
    统一口径一致，且 ``"None"`` 只是 ``str()`` 伪影）。
    在场但非字符串的畸形值逐取用 PAD 记录计数
    （``malformed_check4_pad_id_inputs``）并回退
    ``""``——记录跳过（如空 id 既有行为），不猜回
    身份；head 畸形时不读 body id（不同命名空间，
    不猜）。调用方决定 fallback 链：head id 在场且
    非 ``None`` 时只判 head（畸形计 head 一次，
    body 不读不计）；head 缺失/``None`` 时才判
    body id（畸形计 body 一次，双异常不双计）。
    PAD 分支无 doc_type 门（既有语义不变），非 PCB
    文档/DOCHEAD 前的记录同样取用计数；同 pad id
    后写覆盖时先写记录已取用仍计数，后写者胜。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check4_pad_id_inputs"] = \
            stats.get("malformed_check4_pad_id_inputs", 0) + 1
    return ""


def _component_id(value: object,
                  stats: dict[str, int] | None = None) -> str:
    """``COMPONENT`` head/body id 严格判定（Round PF）。

    COMPONENT 记录 id 是 ``components_raw`` 的字典键，
    随后与 ``ATTR`` parentId（Designator 归属，Round OZ
    起只认字符串）及 ``PAD_NET`` 器件段 ``parts[1]``
    （Round PA 起只认字符串）连接键对表。此前
    ``str(rec.head.get("id", body.get("id", "")))``
    静默强制：``123`` -> ``"123"`` 可误连 ATTR/PAD_NET
    对 ``"123"`` 的连接，``True``/``["c1"]`` 等亦成
    互异键；``None`` head id -> ``"None"`` 阻断 body
    回退（``.get`` 只在 head 键缺失时落 body）。
    现只认字符串原样返回；``None``/缺失视为未设，
    返回 ``""`` 不计数（与既有 ``malformed_*_inputs``
    统一口径一致，且 ``"None"`` 只是 ``str()`` 伪影）。
    在场但非字符串的畸形值逐取用 PCB COMPONENT 记录
    计数（``malformed_check4_component_id_inputs``）并
    回退 ``""``——记录跳过（如空 id 既有行为），不猜
    回身份；head 畸形时不读 body id（不同命名空间，
    不猜）。调用方决定 fallback 链：head id 在场且
    非 ``None`` 时只判 head（畸形计 head 一次，
    body 不读不计）；head 缺失/``None`` 时才判
    body id（畸形计 body 一次，双异常不双计）。
    COMPONENT 分支有 ``doc_type == "PCB"`` 门（既有
    语义不变），非 PCB 文档/DOCHEAD 前的记录未取用
    不计数；同 component id 后写覆盖时先写记录已取用
    仍计数，后写者胜。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check4_component_id_inputs"] = \
            stats.get("malformed_check4_component_id_inputs", 0) + 1
    return ""


def _net_name(value: object,
              stats: dict[str, int] | None = None) -> str:
    """``netName`` 严格判定（Round OS）。

    网络名在语料中恒为字符串（LINE/POUR/FILL/POLY 均为 str，
    含空串未命名网），故只认字符串原样返回；``123``/``True``/
    ``["GND"]``/NaN 此前被 ``str(... or "")`` 静默变成互异网络
    标签，``0``/``False``/``[]`` 静默变空，均无披露。现非字符串
    畸形值逐个计数（``malformed_check4_net_name_inputs``）并回退
    既有默认 ``""``（与合法未设同值）；``None``/缺失视为未设，
    返回 ``""`` 不计数。只对实际取用的记录判定：LINE 须先过
    键齐全入模门，POUR/FILL/POLY 须 layerId 非 None 且 path
    在场（否则 netName 未取用）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_net_name_inputs"] = \
            stats.get("malformed_check4_net_name_inputs", 0) + 1
    return ""


def _doc_type(value: object,
              stats: dict[str, int] | None = None) -> str:
    """``DOCHEAD docType`` 严格判定（Round OT）。

    文档类型在语料中恒为字符串（PCB/FOOTPRINT/SYMBOL/DEVICE），
    且是整文档值门控：``doc_type == "PCB"`` 才准入 COMPONENT/
    PAD_NET/VIA/LINE/ARC/CARC/POUR/FILL/POLY 记录（LAYER/ATTR/
    PAD 不受门控）。此前 ``str(body.get("docType", ""))`` 把
    ``123``/``True``/``["PCB"]`` 静默强制为互异非 PCB 标签，
    该文档全部 PCB 记录无披露地失效。现只认字符串原样返回；
    非字符串畸形值逐 DOCHEAD 记录计数
    （``malformed_check4_doc_type_inputs``）并回退 ``""``——
    无非字符串 JSON 值 ``str()`` 强制为 ``"PCB"``，故门控
    结果与此前逐字一致，只加披露。``None``/缺失视为未设，
    返回 ``""`` 不计数（与既有 ``malformed_*_inputs`` 口径
    一致：缺失此前默认 ``""``，``None`` 此前强制为 ``"None"``，
    两者同为非 PCB 未设，无语义可区分）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_doc_type_inputs"] = \
            stats.get("malformed_check4_doc_type_inputs", 0) + 1
    return ""


def _layer_type(value: object,
                stats: dict[str, int] | None = None) -> str:
    """``LAYER layerType`` 严格判定（Round OU）。

    层类型在语料中恒为字符串（TOP/BOTTOM/SIGNAL/CUSTOM 等），
    且是分类门控而非标签：``casefold()`` 后 top/bottom/signal
    或 inner* 决定 FILL/POLY 浇铜候选与 ``_is_copper_source_layer``
    铜层判定。此前 ``str(body.get("layerType", ""))`` 把 ``123``/
    ``True``/``["TOP"]`` 静默强制为互异非铜标签，铜层被重分类
    为非铜层无披露。现只认字符串原样返回；非字符串畸形值逐
    取用记录计数（``malformed_check4_layer_type_inputs``）并
    回退 ``""``——无非字符串 JSON 值 ``str()`` 强制为铜层类型，
    故分类结果与此前逐字一致，只加披露。``None``/缺失视为
    未设，返回 ``""`` 不计数（与既有 ``malformed_*_inputs``
    口径一致：缺失此前默认 ``""``，``None`` 此前强制为
    ``"None"``，两者同为非铜未设，无语义可区分）。只对实际
    取用的 LAYER 记录判定（resolved ``layer_id`` 非空才调用，
    未存储记录不计；同层后写覆盖时先写记录已取用，仍计数）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_layer_type_inputs"] = \
            stats.get("malformed_check4_layer_type_inputs", 0) + 1
    return ""


def _layer_name(value: object,
                stats: dict[str, int] | None = None) -> str:
    """``LAYER layerName`` 严格判定（Round OV）。

    层名在语料中恒为字符串（Top Layer/Inner1 等），且不是
    纯标签：``SIGNAL`` 层须 ``layerName`` 归一化后 ``inner*``
    才判铜层（``_is_copper_source_layer``），
    ``_map_copper_layer`` 以其归一化值匹配 Gerber 头。此前
    ``str(body.get("layerName", ""))`` 把 ``123``/``True`` 静默
    强制为互异非铜/不匹配标签，分类与映射无披露失效；个别
    list/dict 包裹值（如 ``["Inner1"]``/``["Top Layer"]``）还
    经归一化去标点偶然判铜/映射成功。现只认字符串原样返回；
    非字符串畸形值逐取用记录计数
    （``malformed_check4_layer_name_inputs``）并回退 ``""``，
    不猜回铜层——除上述偶然命中外，分类/映射结果与此前
    一致（无标量非字符串值归一化为 inner* 或头名），只加
    披露。``None``/缺失视为未设，返回 ``""`` 不计数（与既有
    ``malformed_*_inputs`` 口径一致：缺失此前默认 ``""``，
    ``None`` 此前强制为 ``"None"``，两者同为非铜/不匹配
    未设，无语义可区分）。只对实际取用的 LAYER 记录判定
    （resolved ``layer_id`` 非空才调用，未存储记录不计；
    同层后写覆盖时先写记录已取用，仍计数）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_layer_name_inputs"] = \
            stats.get("malformed_check4_layer_name_inputs", 0) + 1
    return ""


def _pad_net(value: object,
             stats: dict[str, int] | None = None) -> str:
    """``PAD_NET padNet`` 严格判定（Round OW）。

    焊盘网络名在语料中恒为字符串（GND/VCC/$1N1 等），是
    焊盘的网络标签，决定焊盘发现（缺失/尺寸）的网络归因。
    此前 ``str(body.get("padNet") or "")`` 把 ``123``/``True``/
    ``["GND"]`` 静默强制为互异网络标签，``0``/``False``/``[]``
    静默变空，均无披露。现只认字符串原样返回；非字符串
    畸形值逐取用记录计数
    （``malformed_check4_pad_net_inputs``）并回退 ``""``。
    ``None``/缺失视为未设，返回 ``""`` 不计数（与既有
    ``malformed_*_inputs`` 口径一致，且此处更强：``or ""``
    使两者此前同为 ``""``，无语义可区分）。只对实际取用
    的 PAD_NET 记录判定（PCB 文档且 head id >= 4 段才调用，
    非 PCB/短 id 记录不计；同焊盘后写覆盖时先写记录已
    取用，仍计数）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_pad_net_inputs"] = \
            stats.get("malformed_check4_pad_net_inputs", 0) + 1
    return ""


def _designator_value(value: object,
                      stats: dict[str, int] | None = None) -> str:
    """``ATTR Designator value`` 严格判定（Round OX）。

    位号在语料中恒为字符串（R1/D1/R?/LED? 等），是器件
    身份：决定 BOM/PnP 对账连接与焊盘归因，且空位号使
    器件被 ``if not designator`` 门整条丢弃。此前
    ``str(body.get("value") or "")`` 把 ``123``/``True``/
    ``["R1"]`` 静默强制为互异位号，``0``/``False``/``[]``
    静默变空并丢器件，均无披露。现只认字符串原样返回；
    非字符串畸形值逐取用记录计数
    （``malformed_check4_designator_value_inputs``）并回退
    ``""``——真值畸形由此从互异位号变为丢器件，是明示
    的行为变化，不猜回位号。``None``/缺失视为未设，返回
    ``""`` 不计数（与既有 ``malformed_*_inputs`` 口径一致，
    且此处更强：``or ""`` 使两者此前同为 ``""`` 并同样
    丢器件，无语义可区分）。只对实际取用的 ATTR 记录判定
    （``parentId`` 非空且 ``key == "Designator"`` 才调用；
    ATTR 无 doc 门控，非 PCB 文档/DOCHEAD 前的记录同样
    取用；``setdefault`` 丢弃的同 parent 重复记录已取用，
    仍计数，先写者胜）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_designator_value_inputs"] = \
            stats.get("malformed_check4_designator_value_inputs", 0) + 1
    return ""


def _pad_num(value: object,
             stats: dict[str, int] | None = None) -> str:
    """``PAD num`` 严格判定（Round OY）。

    焊盘号在语料中恒为字符串（"1"/"2" 等），是回退焊盘
    号：``PadSource.number = link_number or raw["number"]``，
    PAD_NET 链接号为空时才决定焊盘归因。此前
    ``str(body.get("num", ""))`` 把 ``123``/``True``/``["1"]``
    静默强制为互异焊盘号，``0``/``False``/``[]`` 亦成
    ``"0"``/``"False"``/``"[]"``（此处无 ``or ""`` 擦除，
    falsy 不变空），均无披露。现只认字符串原样返回；
    非字符串畸形值逐取用记录计数
    （``malformed_check4_pad_num_inputs``）并回退 ``""``
    （链接号非空时回退不生效，归因不变，只加披露）。
    ``None``/缺失视为未设，返回 ``""`` 不计数：与既有
    ``malformed_*_inputs`` 统一口径一致，且本格式以
    ``null`` 为未设标记（PAD ``hole``/``connectMode``
    等恒为 null）；此前 ``None`` 强制成的 ``"None"`` 是
    ``str()`` 伪影、不是真实焊盘号，与缺失/``""`` 同为
    未设，回退后三者同态（行为变化仅此伪影消失）。
    只对实际取用的 PAD 记录判定（pad id 非空才调用；
    PAD 无 doc 门控，非 PCB 文档/DOCHEAD 前的记录同样
    取用；同 pad id 后写覆盖时先写记录已取用，仍计数，
    后写者胜；未链接/器件未加入的焊盘 num 已取用仍
    计数）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_pad_num_inputs"] = \
            stats.get("malformed_check4_pad_num_inputs", 0) + 1
    return ""


def _attr_key(value: object,
              stats: dict[str, int] | None = None) -> str:
    """``ATTR key`` 严格判定（Round QQ）。

    key 是 ATTR 记录的门控键：只有精确等于
    ``"Designator"`` 的记录才读 parentId/value 挂位号。
    此前 ``str(body.get("key", ""))`` 把 ``123``/
    ``True``/``["Designator"]`` 静默强制成互异字符串，
    ``None`` 强制成 ``"None"``，均无披露。现只认字符串
    原样返回（既有精确比较不变）；``None``/缺失视为
    未设，返回 ``""`` 不计数；在场但非字符串的畸形值
    （含 ``0``/``False``/``[]``/``{}``）逐 ATTR 记录
    计数（``malformed_check4_attr_key_inputs``）并回退
    ``""``，不猜键名。无 JSON 非字符串能强制成
    ``"Designator"``，故畸形只能漏挂位号、不能造位号，
    本修复纯披露、输出不变。本站点每条 ATTR 都先读
    key（无 doc 门控、无前置门），故每条 ATTR 畸形
    key 计一次；重复记录逐条计数。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check4_attr_key_inputs"] = \
            stats.get("malformed_check4_attr_key_inputs", 0) + 1
    return ""


def _attr_parent_id(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """``ATTR parentId`` 严格判定（Round OZ）。

    parentId 在语料中恒为字符串（器件 id 或空串），是
    Designator 的连接键：``designator_attrs[parent]``
    决定位号挂到哪个器件，空 parent 使记录不取用。
    此前 ``str(body.get("parentId") or "")`` 把 ``123``/
    ``True``/``["comp1"]`` 静默强制为互异 parent
    （``123`` -> ``"123"`` 可误连 id 恰为 ``"123"`` 的
    器件），``0``/``False``/``[]`` 静默变空丢记录，
    均无披露。现只认字符串原样返回；非字符串畸形值
    逐取用记录计数
    （``malformed_check4_attr_parent_id_inputs``）并
    回退 ``""``——真值畸形由此从互异/误连 parent
    变为记录不取用，是明示的行为变化，不猜回器件。
    ``None``/缺失视为未设，返回 ``""`` 不计数（与
    既有 ``malformed_*_inputs`` 口径一致，且此处更
    强：``or ""`` 使两者此前同为 ``""`` 并同样不
    取用，无语义可区分）。只对实际取用的 ATTR 记录
    判定（``key == "Designator"`` 才调用：非
    Designator 记录的 parentId 从不作连接键，不计；
    ATTR 无 doc 门控，非 PCB 文档/DOCHEAD 前的记录
    同样取用；``setdefault`` 丢弃的同 parent 重复
    记录已取用，仍计数，先写者胜；畸形回退 ``""``
    的记录未存储，后续合法记录仍可挂上）。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_attr_parent_id_inputs"] = \
            stats.get("malformed_check4_attr_parent_id_inputs", 0) + 1
    return ""


def _pad_net_component_id(value: object,
                          stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` head-id 器件段 ``parts[1]`` 严格判定（Round PA）。

    器件段在语料中恒为字符串（器件 id），是焊盘链接的
    连接键：``pad_nets[pad_id]`` 的首元决定焊盘挂到
    哪个器件。此前 ``str(parts[1])`` 把 ``123``/``True``/
    ``["comp1"]`` 静默强制为互异器件（``123`` -> ``"123"``
    可误连 id 恰为 ``"123"`` 的器件），且此处无 ``or ""``
    擦除，``0``/``False``/``[]`` 亦成 ``"0"``/``"False"``/
    ``"[]"``，均无披露。现只认字符串原样返回；非字符串
    畸形段逐取用记录计数
    （``malformed_check4_pad_net_component_id_inputs``）
    并回退 ``""``——链接由此挂不到任何器件、焊盘丢弃，
    是明示的行为变化，不猜回器件。``None`` 段视为未设，
    返回 ``""`` 不计数：与既有 ``malformed_*_inputs``
    统一口径一致，且 ``"None"`` 只是 ``str()`` 伪影、
    不是真实器件 id，与空段同为未设（行为变化仅此
    伪影消失）。只对实际取用的 PAD_NET 记录判定
    （PCB 文档且 head id >= 4 段才调用；非 PCB/短 id/
    head id 缺失或不可解析的记录不计）；同焊盘后写
    覆盖时先写记录已取用仍计数，后写者胜——畸形记录
    仍存储（器件段 ``""``），可覆盖先写合法链接，
    后写合法记录亦可救回。``padNet`` 与本段同记录
    独立判定，双畸形时两计数各计一次。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_pad_net_component_id_inputs"] = \
            stats.get(
                "malformed_check4_pad_net_component_id_inputs", 0) + 1
    return ""


def _pad_net_pad_id(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` head-id 焊盘段 ``parts[3]`` 严格判定（Round PB）。

    焊盘段在语料中恒为字符串（PAD 记录 id），是焊盘链接的
    字典连接键：``pad_nets[pad_id]`` 的键决定链接挂到哪个
    PAD 几何（随后 ``pad_nets.get(pad_id)`` 对
    ``pads_raw`` 的 pad id 查表）。此前 ``str(parts[3])`` 把
    ``123``/``True``/``["pad1"]`` 静默强制为互异焊盘键
    （``123`` -> ``"123"`` 可误连 id 恰为 ``"123"`` 的 PAD
    几何），且此处无 ``or ""`` 擦除，``0``/``False``/``[]``
    亦成 ``"0"``/``"False"``/``"[]"``，均无披露。现只认
    字符串原样返回；非字符串畸形段逐取用记录计数
    （``malformed_check4_pad_net_pad_id_inputs``）并回退
    ``""``——键存于空串，但 PAD 分支跳过空 pad id（不进
    ``pads_raw``），故挂不到任何 PAD、链接丢弃，是明示
    的行为变化，不猜回焊盘。``None`` 段视为未设，返回
    ``""`` 不计数：与既有 ``malformed_*_inputs`` 统一口径
    一致，且 ``"None"`` 只是 ``str()`` 伪影、不是真实焊盘
    id，与空段同为未设（行为变化仅此伪影消失）。只对
    实际取用的 PAD_NET 记录判定（PCB 文档且 head id >= 4
    段才调用；非 PCB/短 id/head id 缺失或不可解析的记录
    不计）；畸形段存于 ``""`` 键，不会覆盖真实 pad id 的
    合法链接；后写覆盖同一 ``""`` 键时先写记录已取用仍
    计数。``padNet`` 与本段同记录独立判定，双畸形时两
    计数各计一次。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_pad_net_pad_id_inputs"] = \
            stats.get(
                "malformed_check4_pad_net_pad_id_inputs", 0) + 1
    return ""


def _pad_net_number(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """``PAD_NET`` head-id 焊盘号段 ``parts[2]`` 严格判定（Round PC）。

    焊盘号段在语料中恒为字符串（"1"/"2" 等），是焊盘
    链接号：``PadSource.number = number or raw["number"]``，
    非空时决定焊盘发现/标签归因，空时才回退 PAD ``num``。
    此前 ``str(parts[2])`` 把 ``123``/``True``/``["1"]`` 静默
    强制为互异焊盘号，且此处无 ``or ""`` 擦除，``0``/
    ``False``/``[]`` 亦成 ``"0"``/``"False"``/``"[]"``——
    强制结果恒真值，故畸形段一律阻断 PAD ``num`` 回退，
    均无披露。现只认字符串原样返回；非字符串畸形段逐
    取用记录计数
    （``malformed_check4_pad_net_number_inputs``）并回退
    ``""``——空链接号经 ``number or ...`` 回退 PAD
    ``num``，是明示的行为变化，不猜回焊盘号。``None``
    段视为未设，返回 ``""`` 不计数：与既有
    ``malformed_*_inputs`` 统一口径一致，且 ``"None"``
    只是 ``str()`` 伪影、不是真实焊盘号，与空段同为
    未设（此前伪影真值阻断回退，行为变化仅此伪影
    消失）。只对实际取用的 PAD_NET 记录判定（PCB 文档
    且 head id >= 4 段才调用；非 PCB/短 id/head id 缺失
    或不可解析的记录不计）；同焊盘后写覆盖时先写记录
    已取用仍计数，后写者胜。``parts[1]``/``parts[3]``/
    ``padNet`` 与本段同记录独立判定，双畸形时各计一次。
    """
    if value is None or isinstance(value, str):
        return value or ""
    if stats is not None:
        stats["malformed_check4_pad_net_number_inputs"] = \
            stats.get(
                "malformed_check4_pad_net_number_inputs", 0) + 1
    return ""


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


def _absolute_for_pad(
    component_x: float,
    component_y: float,
    rotation_deg: float,
    mirror: bool,
    local_x: float,
    local_y: float,
) -> Point:
    """把 PAD 的相对坐标换算为画布绝对坐标（先沿 Y 轴镜像，即只翻转 x；再旋转、平移）。"""
    if mirror:
        local_x = -local_x
    rad = math.radians(rotation_deg)
    cosr = math.cos(rad)
    sinr = math.sin(rad)
    return (
        component_x + local_x * cosr - local_y * sinr,
        component_y + local_x * sinr + local_y * cosr,
    )


def _parse_source_pour_ring(raw: object) -> tuple[Point, ...] | None:
    """源 POUR/FILL/POLY path → 单环闭合多边形（mm），不可判返回 None。

    钉住形态（check3 语料 + 本 fixture FOOTPRINT FILL）：path 为
    多边形列表嵌套格式 ``[[x, y, "L", x, y, ..., x, y]]``（POLY
    为扁平同构），单位 mil，首尾闭合。只认恰好一环、仅 ``L``
    指令、数值坐标、显式闭合；多环、``CIRCLE``/``ARC``/``C`` 等
    曲线、未闭合一律 None（调用方计数披露，不猜测）。
    """
    if not isinstance(raw, list) or not raw:
        return None
    rings = raw if isinstance(raw[0], list) else [raw]
    if len(rings) != 1 or not isinstance(rings[0], list):
        return None
    tokens = rings[0]
    points: list[Point] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if isinstance(token, str):
            if token != "L" or not points:
                return None
            index += 1
            continue
        if (
            not _is_number(token)
            or index + 1 >= len(tokens)
            or not _is_number(tokens[index + 1])
        ):
            return None
        points.append(
            (float(token) * 0.0254, float(tokens[index + 1]) * 0.0254)
        )
        index += 2
    if len(points) < 4 or points[0] != points[-1]:
        return None
    ring = tuple(points[:-1])
    return ring if len(set(ring)) >= 3 else None


def _count_source_arc_segments(raw: object) -> int:
    """源 path（可嵌套多边形列表）内 ARC/CARC 段 token 数。

    形态钉住（check3 语料）：``x y ARC angle endX endY``，角度为
    有符号扫掠角（度、逆时针为正），坐标随宿主 path 为 mil。
    这里只计数披露，不采样、不导出圆心——弧边浇铜的面积口径
    未与 Gerber 弧边 region 配对实测，不猜。
    """
    count = 0
    stack = [raw]
    while stack:
        item = stack.pop()
        if isinstance(item, list):
            stack.extend(item)
        elif item in ("ARC", "CARC"):
            count += 1
    return count


def _is_number(token: object) -> bool:
    if not isinstance(token, (int, float)) or isinstance(token, bool):
        return False
    try:
        value = float(token)
    except OverflowError:
        return False
    # 超大有限源坐标 token（1e308mil，Round RR）同阈值钳制，
    # 整环/整段沿用既有 None 降级计数披露。
    return math.isfinite(value) and abs(value) <= _COORDINATE_BOUND


def _arc_segment_correction(
    start: Point,
    end: Point,
    center: Point,
    radius: float,
    sweep: float,
) -> tuple[float, float, float]:
    """弧边相对弦边的 (2×有符号面积修正, 一阶矩修正 Mx, My)。

    圆弧段（弧 + 弦回边围成）有符号面积 ``(r²/2)(θ−sinθ)``，
    θ 为有符号扫掠（逆时针为正）。一阶矩 = 扇形矩减圆心三角
    形矩：扇形相对圆心矩 ``(r²/3)(dy, −dx)``（dx/dy 为弦向
    量），三角形有符号面积 ``(r²/2)sinθ``、相对圆心质心
    ``(u0+u1)/3``（u 为端点相对圆心向量），再加圆弧段面积乘
    圆心平移项。符号随 θ 与环向一致：CW 环面积/矩同翻号，
    质心不变。整圆（弦为零、θ=±2π）矩修正退化为面积乘圆心。
    """
    segment_area = radius * radius / 2.0 * (sweep - math.sin(sweep))
    moment_x = radius * radius * (
        (end[1] - start[1]) / 3.0
        - math.sin(sweep)
        * ((start[0] - center[0]) + (end[0] - center[0]))
        / 6.0
    ) + segment_area * center[0]
    moment_y = radius * radius * (
        -(end[0] - start[0]) / 3.0
        - math.sin(sweep)
        * ((start[1] - center[1]) + (end[1] - center[1]))
        / 6.0
    ) + segment_area * center[1]
    return 2.0 * segment_area, moment_x, moment_y


def _parse_source_arc_pour_probe(
    raw: object,
) -> tuple[float, float, int, Point, int] | None:
    """单环弧边源浇铜轮廓 → (面积 mm², 周长 mm, 弧段数, 质心, 边数)。

    只认恰好一环、显式闭合、边仅为直线点对/``L`` 点对与
    ``ARC``/``CARC 有符号扫掠角(度, 逆时针为正) endX endY``
    （前一点为起点，mil）。面积/质心 = 弦多边形 shoelace/一阶
    矩加每弧段圆弧段修正（见 ``_arc_segment_correction``；r 由
    弦长与扫掠角导出 ``chord/(2 sin(|θ|/2))``，圆心在弦中垂线
    上、距弦中点 ``(chord/2)cot(θ/2)`` 沿弦左法向）；周长弧边
    取 ``r|θ|`` 而非弦长。零弦、扫掠为 0 或 ``|扫掠|>=360°``、
    多环、其他曲线、未闭合、退化面积一律 None（调用方保留既
    有计数披露，不猜）。整圆须以两段半圆等形式给出，单段
    360° 不判。
    """
    if not isinstance(raw, list) or not raw:
        return None
    rings = raw if isinstance(raw[0], list) else [raw]
    if len(rings) != 1 or not isinstance(rings[0], list):
        return None
    tokens = rings[0]
    points: list[Point] = []
    # 边表：(起点, 终点, 有符号扫掠弧度或 None=直线)
    edges: list[tuple[Point, Point, float | None]] = []
    index = 0
    expect_point = False
    while index < len(tokens):
        token = tokens[index]
        if isinstance(token, str):
            if token == "L" and points and not expect_point:
                expect_point = True
                index += 1
                continue
            if token in ("ARC", "CARC") and points and not expect_point:
                if index + 3 >= len(tokens) or not all(
                    _is_number(tokens[index + offset])
                    for offset in (1, 2, 3)
                ):
                    return None
                sweep_deg = float(tokens[index + 1])  # type: ignore[arg-type]
                end = (
                    float(tokens[index + 2]) * 0.0254,  # type: ignore[arg-type]
                    float(tokens[index + 3]) * 0.0254,  # type: ignore[arg-type]
                )
                if sweep_deg == 0 or abs(sweep_deg) >= 360.0:
                    return None
                edges.append(
                    (points[-1], end, math.radians(sweep_deg))
                )
                points.append(end)
                index += 4
                continue
            return None
        if (
            not _is_number(token)
            or index + 1 >= len(tokens)
            or not _is_number(tokens[index + 1])
        ):
            return None
        point = (
            float(token) * 0.0254,  # type: ignore[arg-type]
            float(tokens[index + 1]) * 0.0254,  # type: ignore[arg-type]
        )
        if points:
            edges.append((points[-1], point, None))
        points.append(point)
        expect_point = False
        index += 2
    if expect_point or len(points) < 3 or points[0] != points[-1]:
        return None
    arc_count = sum(1 for _s, _e, sweep in edges if sweep is not None)
    if not arc_count or len(set(points)) < 2:
        return None
    twice_area = 0.0
    perimeter = 0.0
    moment_x = 0.0
    moment_y = 0.0
    for start, end, sweep in edges:
        cross = start[0] * end[1] - end[0] * start[1]
        twice_area += cross
        moment_x += (start[0] + end[0]) * cross / 6.0
        moment_y += (start[1] + end[1]) * cross / 6.0
        chord = math.hypot(end[0] - start[0], end[1] - start[1])
        if sweep is None:
            perimeter += chord
            continue
        if chord == 0:
            return None
        radius = chord / (2.0 * math.sin(abs(sweep) / 2.0))
        # 圆心：弦中点沿弦左法向偏移 (chord/2)cot(θ/2)，θ 有
        # 符号时 CW/优弧自动落到正确一侧（见 docstring）。
        offset = 0.5 / math.tan(sweep / 2.0)
        center = (
            (start[0] + end[0]) / 2.0 - offset * (end[1] - start[1]),
            (start[1] + end[1]) / 2.0 + offset * (end[0] - start[0]),
        )
        twice_corr, corr_x, corr_y = _arc_segment_correction(
            start, end, center, radius, sweep
        )
        twice_area += twice_corr
        moment_x += corr_x
        moment_y += corr_y
        perimeter += radius * abs(sweep)
    area = abs(twice_area) / 2.0
    if area == 0 or perimeter == 0:
        return None
    signed_area = twice_area / 2.0
    centroid = (moment_x / signed_area, moment_y / signed_area)
    return area, perimeter, arc_count, centroid, len(edges)


def _load_kicad_pcb(path: str | Path) -> PcbModel:
    """KiCad 源板建模（Round UT）。

    check4 此前对 .kicad_pcb 落入 .epcb2 记录解析，
    源器件/焊盘/孔静默为零，BOM/PnP/钻孔全报
    EXTRA（与 cli check3 US 前同类）。现走 kicad
    直解建同一 PcbModel：位号取 footprint
    reference（缺失器件不入 components、焊盘
    designator 空串不猜），坐标 mm 且 y 取负
    （KiCad y 向下、Gerber/EDA y 向上），层
    F.Cu/B.Cu/In*.Cu 映射 top/bottom/inner。
    """
    from .kicad import MIL_PER_MM, parse_kicad_pcb

    board = parse_kicad_pcb(path)
    layers: dict[str, dict[str, str]] = {}
    for layer in board.layers:
        if not layer.is_copper:
            continue
        if layer.name == "F.Cu":
            layer_type = "top"
        elif layer.name == "B.Cu":
            layer_type = "bottom"
        else:
            layer_type = "inner"
        layers[str(layer.id)] = {
            "layerType": layer_type,
            "layerName": layer.name,
        }
    components: dict[str, ComponentSource] = {}
    for index, fp in enumerate(board.footprints):
        if not fp.reference:
            continue
        components[f"kicad:{index}"] = ComponentSource(
            designator=fp.reference,
            center_mil=(fp.at.x * MIL_PER_MM,
                        -fp.at.y * MIL_PER_MM),
            center_mm=(fp.at.x, -fp.at.y),
            rotation=fp.angle,
            mirror=fp.mirrored,
            dnp=fp.dnp,
            exclude_from_bom=fp.exclude_from_bom,
            exclude_from_pos_files=(
                fp.exclude_from_pos_files),
        )
    pads: list[PadSource] = []
    holes: list[tuple[str, str, Point, float | None]] = []
    for pad in board.pads:
        for layer_id in pad.copper_layer_ids:
            pads.append(PadSource(
                designator=pad.reference or "",
                number=pad.id,
                net=pad.net or "",
                center_mil=(pad.at.x * MIL_PER_MM,
                            -pad.at.y * MIL_PER_MM),
                center_mm=(pad.at.x, -pad.at.y),
                width_mm=pad.size[0],
                height_mm=pad.size[1],
                hole_diameter_mm=pad.drill,
                # pad_id 唯一化（Round UU，UT 交叉残
                # 留）：此前 pad:<封装名>:<焊盘号>，
                # 同封装多实例同号焊盘尺寸核查去重
                # 键碰撞、后实例漏检。现纳入位号/
                # 实例序号/层，逐焊盘逐层唯一。
                pad_id=(
                    f"pad:{pad.reference or ''}:"
                    f"{pad.footprint_index}:"
                    f"{pad.footprint or ''}:{pad.id}:"
                    f"{layer_id}"),
                layer_id=str(layer_id),
            ))
        if pad.drill is not None and pad.drill > 0:
            holes.append((pad.reference or "", pad.id,
                          (pad.at.x, -pad.at.y), pad.drill))
    # drill=0 与缺失区分（Round UU，UT 交叉残
    # 留）：显式 (drill 0) 此前 `or` 回退外径，
    # 孔径按外径对账；现 0 原样入账，缺失
    # （None）才回退外径口径不变。
    vias = [((via.center.x, -via.center.y),
             via.drill_mm if via.drill_mm is not None
             else via.diameter_mm)
            for via in board.vias]
    for center, diameter in vias:
        holes.append(("", "", center, diameter))
    lines = [
        TrackSource(
            layer_id=str(trace.layer_id),
            net=trace.net,
            start_mm=(trace.start.x, -trace.start.y),
            end_mm=(trace.end.x, -trace.end.y),
            width_mm=trace.width_mm,
        )
        for trace in board.traces
        if trace.layer_id is not None
    ]
    pours: list[PourSource] = []
    layer_id_by_name = {
        layer.name: str(layer.id) for layer in board.layers}
    for zone in board.zones:
        if zone.keepout or not zone.fill:
            continue
        rings = zone.filled or tuple(
            (name, zone.outline)
            for name in zone.layer_names
            if name != "*.Cu")
        for name, ring in rings:
            layer_id = layer_id_by_name.get(name)
            if layer_id is None or len(ring) < 3:
                continue
            pours.append(PourSource(
                layer_id=layer_id,
                net=zone.net or "",
                kind="POUR",
                ring_mm=tuple(
                    (point.x, -point.y) for point in ring),
            ))
    return PcbModel(
        path=str(path),
        components=components,
        pads=pads,
        holes=holes,
        layers=layers,
        vias=vias,
        lines=lines,
        pours=pours,
    )


def load_pcb(path: str | Path) -> PcbModel:
    """读取 ``.epcb2`` 的元件绝对位置、焊盘中心和孔。"""
    if Path(path).suffix.lower() == ".kicad_pcb":
        return _load_kicad_pcb(path)
    components_raw: dict[str, tuple[float, float, float, bool]] = {}
    pads_raw: dict[str, dict[str, object]] = {}
    pad_nets: dict[str, tuple[str, str, str]] = {}
    vias: list[tuple[Point, float]] = []
    lines: list[TrackSource] = []
    pour_candidates: list[tuple[str, str, str, object]] = []
    arc_record_uncovered_count = 0
    transform_stats = {
        "malformed_rotation_inputs": 0,
        "malformed_mirror_inputs": 0,
        "malformed_check4_pad_center_inputs": 0,
        "malformed_check4_pad_size_inputs": 0,
        "malformed_check4_pad_hole_inputs": 0,
        "malformed_check4_position_inputs": 0,
        "malformed_check4_via_center_inputs": 0,
        "malformed_check4_via_hole_inputs": 0,
        "malformed_check4_line_endpoint_inputs": 0,
        "malformed_check4_line_width_inputs": 0,
        "malformed_check4_layer_id_inputs": 0,
        "malformed_check4_net_name_inputs": 0,
        "malformed_check4_doc_type_inputs": 0,
        "malformed_check4_layer_type_inputs": 0,
        "malformed_check4_layer_name_inputs": 0,
        "malformed_check4_pad_net_inputs": 0,
        "malformed_check4_designator_value_inputs": 0,
        "malformed_check4_pad_num_inputs": 0,
        "malformed_check4_attr_key_inputs": 0,
        "malformed_check4_attr_parent_id_inputs": 0,
        "malformed_check4_pad_net_component_id_inputs": 0,
        "malformed_check4_pad_net_pad_id_inputs": 0,
        "malformed_check4_pad_net_number_inputs": 0,
        "malformed_check4_layer_head_id_inputs": 0,
        "malformed_check4_pad_id_inputs": 0,
        "malformed_check4_component_id_inputs": 0,
        "malformed_record_lines": 0,
        "malformed_record_duplicate_keys": 0,
        "malformed_record_nonfinite_constants": 0,
    }
    designator_attrs: dict[str, str] = {}
    layers: dict[str, dict[str, str]] = {}
    doc_type = ""

    for rec in iter_records(path, transform_stats):
        kind = rec.type
        body = rec.body
        if kind == "DOCHEAD":
            doc_type = _doc_type(body.get("docType"), transform_stats)
            continue
        if kind == "LAYER":
            parts = _json_id(rec.head.get("id"))
            # head 层号段只在 body layerId 未设/畸形时
            # 实际取用（作 unset/fallback）；body 合法时
            # 未取用，畸形亦不判定不计数（Round PD）。
            if _is_legal_layer_id(body.get("layerId")):
                head_layer = ""
            else:
                head_layer = _layer_head_id(
                    parts[1] if len(parts) >= 2 else None,
                    transform_stats)
            layer_id = _layer_id(
                body.get("layerId"), transform_stats,
                unset=head_layer, fallback=head_layer)
            if layer_id:
                layers[layer_id] = {
                    "layerType": _layer_type(
                        body.get("layerType"), transform_stats),
                    "layerName": _layer_name(
                        body.get("layerName"), transform_stats),
                }
            continue
        if kind == "ATTR":
            key = _attr_key(body.get("key"), transform_stats)
            if key == "Designator":
                parent = _attr_parent_id(
                    body.get("parentId"), transform_stats)
                if parent:
                    designator_attrs.setdefault(
                        parent,
                        _designator_value(
                            body.get("value"), transform_stats))
            continue
        if kind == "COMPONENT" and doc_type == "PCB":
            # head id 在场且非 None 时只判 head（畸形
            # 计 head 一次、不读 body id，Round PF）；
            # head 缺失/None 视为未设，落 body id（自
            # 身按同规则判定）。
            if "id" in rec.head and rec.head.get("id") is not None:
                component_id = _component_id(rec.head.get("id"),
                                             transform_stats)
            else:
                component_id = _component_id(body.get("id"),
                                             transform_stats)
            if not component_id:
                continue
            x = _component_position(body.get("x"), transform_stats)
            y = _component_position(body.get("y"), transform_stats)
            # 只对回退链实际取用的值严格判定并计数，不双计：
            # angle 在场时 rotation 不读，isMirror 在场时
            # mirror 不读（既有链语义不变）。
            angle = _transform_angle(
                body.get("angle", body.get("rotation", 0)),
                transform_stats, bound=_COORDINATE_BOUND)
            mirror = _transform_mirror(
                body.get("isMirror", body.get("mirror", False)),
                transform_stats)
            components_raw[component_id] = (x, y, angle, mirror)
            continue
        if kind == "PAD":
            # head id 在场且非 None 时只判 head（畸形
            # 计 head 一次、不读 body id，Round PE）；
            # head 缺失/None 视为未设，落 body id（自
            # 身按同规则判定）。
            if "id" in rec.head and rec.head.get("id") is not None:
                pad_id = _pad_id(rec.head.get("id"),
                                 transform_stats)
            else:
                pad_id = _pad_id(body.get("id"),
                                 transform_stats)
            if not pad_id:
                continue
            default_pad = body.get("defaultPad")
            if not isinstance(default_pad, dict):
                default_pad = {}
            width_mil = _pad_size(default_pad.get("width"),
                                  transform_stats)
            height_mil = _pad_size(default_pad.get("height"),
                                   transform_stats)
            hole = body.get("hole")
            hole_mm: float | None = None
            if isinstance(hole, dict):
                hole_w = _pad_hole_size(hole.get("width"),
                                        transform_stats)
                hole_h = _pad_hole_size(hole.get("height"),
                                        transform_stats)
                hole_mm = max(hole_w, hole_h) * 0.0254
                if hole_mm <= 0:
                    hole_mm = None
            # 先全部求值再决定入表（Round RU）：各字段计数口径与
            # 改前逐字不变；任一中心已计数畸形/超界（None）整 pad
            # 定义不入表，链接不可解析、不进对账几何；同 id 既有
            # 合法定义不被畸形行覆盖（此前以器件原点中心覆盖）。
            pad_number = _pad_num(body.get("num"), transform_stats)
            center_x = _pad_center(body.get("centerX"), transform_stats)
            center_y = _pad_center(body.get("centerY"), transform_stats)
            pad_layer_id = _layer_id(
                body.get("layerId"), transform_stats)
            if center_x is None or center_y is None:
                continue
            pads_raw[pad_id] = {
                "number": pad_number,
                "local": (center_x, center_y),
                "width": width_mil * 0.0254,
                "height": height_mil * 0.0254,
                "hole": hole_mm,
                "layer_id": pad_layer_id,
            }
            continue
        if kind == "PAD_NET" and doc_type == "PCB":
            parts = _json_id(rec.head.get("id"))
            if len(parts) >= 4:
                pad_id = _pad_net_pad_id(parts[3], transform_stats)
                pad_nets[pad_id] = (
                    _pad_net_component_id(parts[1], transform_stats),
                    _pad_net_number(parts[2], transform_stats),
                    _pad_net(body.get("padNet"), transform_stats),
                )
            continue
        if kind == "VIA" and doc_type == "PCB":
            diameter = _via_hole(
                body.get("holeDiameter"), transform_stats)
            if diameter <= 0:
                continue
            # 先全部求值再决定入模（Round RU）：计数逐坐标不变；
            # 任一中心已计数畸形/超界（None）整 via 跳过。
            center_x = _via_center(body.get("centerX"), transform_stats)
            center_y = _via_center(body.get("centerY"), transform_stats)
            if center_x is None or center_y is None:
                continue
            vias.append(((center_x, center_y), diameter * 0.0254))
            continue
        if kind == "LINE" and doc_type == "PCB":
            # 空 body 是删除墓碑记录（fixture 实测），无几何不入列；
            # 层归属/起终点缺失同样不猜、不入列。
            if not all(
                key in body
                for key in ("layerId", "startX", "startY", "endX", "endY")
            ):
                continue
            lines.append(
                TrackSource(
                    layer_id=_layer_id(
                        body.get("layerId"), transform_stats),
                    net=_net_name(body.get("netName"), transform_stats),
                    start_mm=(
                        _line_endpoint(body.get("startX"),
                                       transform_stats) * 0.0254,
                        _line_endpoint(body.get("startY"),
                                       transform_stats) * 0.0254,
                    ),
                    end_mm=(
                        _line_endpoint(body.get("endX"),
                                       transform_stats) * 0.0254,
                        _line_endpoint(body.get("endY"),
                                       transform_stats) * 0.0254,
                    ),
                    width_mm=_line_width(body.get("width"),
                                         transform_stats) * 0.0254,
                )
            )
            continue
        if kind in ("ARC", "CARC") and doc_type == "PCB":
            # 独立 ARC 记录形态未钉（fixture/corpus 均无，Round
            # NJ 有界检索实测）：不解析几何、不猜字段，只计数
            # 披露，避免静默丢弃源弧走线。
            arc_record_uncovered_count += 1
            continue
        if kind in ("POUR", "FILL", "POLY") and doc_type == "PCB":
            # 浇铜候选（Round NI）：只收 PCB 文档（FOOTPRINT/SYMBOL
            # 文档的 FILL/POLY 是封装/符号描画，不是板级浇铜）。
            # 铜层归属在全部 LAYER 记录读完后判定，见下方解析。
            if body.get("layerId") is None or "path" not in body:
                pour_candidates.append((kind, "", "", None))
            else:
                pour_candidates.append(
                    (
                        kind,
                        _layer_id(
                            body.get("layerId"), transform_stats),
                        _net_name(body.get("netName"), transform_stats),
                        body.get("path"),
                    )
                )
            continue

    pours: list[PourSource] = []
    pour_uncovered_count = 0
    source_arc_segment_count = 0
    arc_pour_probes: list[ArcPourProbe] = []
    for kind, layer_id, net, raw_path in pour_candidates:
        info = layers.get(layer_id)
        if kind in ("FILL", "POLY") and info is not None and not (
            info.get("layerType", "").casefold() in ("top", "bottom", "signal")
            or info.get("layerType", "").casefold().startswith("inner")
        ):
            # 已知非铜层的 FILL/POLY 导出到丝印等层，不是浇铜候选。
            continue
        source_arc_segment_count += _count_source_arc_segments(raw_path)
        ring = _parse_source_pour_ring(raw_path)
        if not layer_id or ring is None:
            # 单环弧边轮廓（Round NK/NL）：精确面积/周长/质心
            # 可算者不再计 uncovered，层已映射时进披露匹配；
            # 不可算（多环/退化/其他曲线/无层）保留计数降级。
            probe = (
                _parse_source_arc_pour_probe(raw_path)
                if layer_id
                else None
            )
            if probe is None:
                pour_uncovered_count += 1
            else:
                arc_pour_probes.append(
                    ArcPourProbe(
                        layer_id=layer_id,
                        kind=kind,
                        area_mm2=probe[0],
                        perimeter_mm=probe[1],
                        arc_segment_count=probe[2],
                        centroid_mm=probe[3],
                        edge_count=probe[4],
                    )
                )
            continue
        pours.append(
            PourSource(layer_id=layer_id, net=net, kind=kind, ring_mm=ring)
        )

    components: dict[str, ComponentSource] = {}
    for component_id, (x, y, angle, mirror) in components_raw.items():
        designator = designator_attrs.get(component_id, "")
        if not designator:
            continue
        components[component_id] = ComponentSource(
            designator=designator,
            center_mil=(x, y),
            center_mm=(x * 0.0254, y * 0.0254),
            rotation=angle,
            mirror=mirror,
        )

    pads: list[PadSource] = []
    for pad_id, raw in pads_raw.items():
        link = pad_nets.get(pad_id)
        if not link:
            continue
        component_id, number, net = link
        component = components.get(component_id)
        if component is None:
            continue
        local_x, local_y = raw["local"]  # type: ignore[misc]
        absolute = _absolute_for_pad(
            component.center_mil[0],
            component.center_mil[1],
            component.rotation,
            component.mirror,
            float(local_x),
            float(local_y),
        )
        pads.append(
            PadSource(
                designator=component.designator,
                number=number or str(raw["number"]),
                net=net,
                center_mil=absolute,
                center_mm=(absolute[0] * 0.0254, absolute[1] * 0.0254),
                width_mm=float(raw["width"]),   # type: ignore[arg-type]
                height_mm=float(raw["height"]),  # type: ignore[arg-type]
                hole_diameter_mm=(
                    float(raw["hole"]) if raw["hole"] is not None else None  # type: ignore[arg-type]
                ),
                pad_id=pad_id,
                layer_id=str(raw["layer_id"]),  # type: ignore[arg-type]
            )
        )
    holes: list[tuple[str, str, Point, float | None]] = []
    for center, diameter in vias:
        holes.append(("", "", (center[0] * 0.0254, center[1] * 0.0254), diameter))
    for pad in pads:
        if pad.hole_diameter_mm is not None and pad.hole_diameter_mm > 0:
            holes.append((pad.designator, pad.number, pad.center_mm, pad.hole_diameter_mm))
    return PcbModel(
        path=str(path),
        components=components,
        pads=pads,
        holes=holes,
        layers=layers,
        vias=[
            ((center[0] * 0.0254, center[1] * 0.0254), diameter)
            for center, diameter in vias
        ],
        lines=lines,
        pours=pours,
        pour_uncovered_count=pour_uncovered_count,
        source_arc_segment_count=source_arc_segment_count,
        arc_record_uncovered_count=arc_record_uncovered_count,
        malformed_rotation_inputs=(
            transform_stats["malformed_rotation_inputs"]),
        malformed_mirror_inputs=(
            transform_stats["malformed_mirror_inputs"]),
        malformed_check4_pad_center_inputs=(
            transform_stats["malformed_check4_pad_center_inputs"]),
        malformed_check4_pad_size_inputs=(
            transform_stats["malformed_check4_pad_size_inputs"]),
        malformed_check4_pad_hole_inputs=(
            transform_stats["malformed_check4_pad_hole_inputs"]),
        malformed_check4_position_inputs=(
            transform_stats["malformed_check4_position_inputs"]),
        malformed_check4_via_center_inputs=(
            transform_stats["malformed_check4_via_center_inputs"]),
        malformed_check4_via_hole_inputs=(
            transform_stats["malformed_check4_via_hole_inputs"]),
        malformed_check4_line_endpoint_inputs=(
            transform_stats["malformed_check4_line_endpoint_inputs"]),
        malformed_check4_line_width_inputs=(
            transform_stats["malformed_check4_line_width_inputs"]),
        malformed_check4_layer_id_inputs=(
            transform_stats["malformed_check4_layer_id_inputs"]),
        malformed_check4_net_name_inputs=(
            transform_stats["malformed_check4_net_name_inputs"]),
        malformed_check4_doc_type_inputs=(
            transform_stats["malformed_check4_doc_type_inputs"]),
        malformed_check4_layer_type_inputs=(
            transform_stats["malformed_check4_layer_type_inputs"]),
        malformed_check4_layer_name_inputs=(
            transform_stats["malformed_check4_layer_name_inputs"]),
        malformed_check4_pad_net_inputs=(
            transform_stats["malformed_check4_pad_net_inputs"]),
        malformed_check4_designator_value_inputs=(
            transform_stats["malformed_check4_designator_value_inputs"]),
        malformed_check4_pad_num_inputs=(
            transform_stats["malformed_check4_pad_num_inputs"]),
        malformed_check4_attr_key_inputs=(
            transform_stats["malformed_check4_attr_key_inputs"]),
        malformed_check4_attr_parent_id_inputs=(
            transform_stats["malformed_check4_attr_parent_id_inputs"]),
        malformed_check4_pad_net_component_id_inputs=(
            transform_stats[
                "malformed_check4_pad_net_component_id_inputs"]),
        malformed_check4_pad_net_pad_id_inputs=(
            transform_stats[
                "malformed_check4_pad_net_pad_id_inputs"]),
        malformed_check4_pad_net_number_inputs=(
            transform_stats[
                "malformed_check4_pad_net_number_inputs"]),
        malformed_check4_layer_head_id_inputs=(
            transform_stats[
                "malformed_check4_layer_head_id_inputs"]),
        malformed_check4_pad_id_inputs=(
            transform_stats[
                "malformed_check4_pad_id_inputs"]),
        malformed_check4_component_id_inputs=(
            transform_stats[
                "malformed_check4_component_id_inputs"]),
        malformed_record_lines=transform_stats["malformed_record_lines"],
        malformed_record_duplicate_keys=(
            transform_stats["malformed_record_duplicate_keys"]),
        malformed_record_nonfinite_constants=(
            transform_stats["malformed_record_nonfinite_constants"]),
        arc_pour_probes=arc_pour_probes,
    )
# ---------------------------------------------------------------------------
# Gerber
# ---------------------------------------------------------------------------


def _section_after_comment(comment: str, current: str | None) -> str | None:
    """更新 G-code 区段；无关 G04 注释（如 Layer/Layer Config）不改变区段。"""
    text = comment.casefold()
    if "pad end" in text or "via end" in text or "track end" in text:
        return None
    if "pad start" in text:
        return "pad"
    if "via start" in text:
        return "via"
    if "track start" in text:
        return "track"
    if "polygon model start" in text:
        return "polygon"
    if "text start" in text:
        return "text"
    return current


def _decode_axis(
    raw: str, decimals: int, scale: float = 1.0,
    total_digits: int = 0, trailing: bool = False,
) -> float | None:
    """解码 Gerber 轴值并按 scale 换算 mm；溢出 inf 时返回 None。

    scale 为单位换算（inch 25.4 / mm 1.0，Round RV）：坐标、
    弧 I/J、SR 步距统一在此缩放进 mm 几何，判界随之在换算后
    mm 口径（含界 1e9mm 合法），与钻孔/aperture 口径统一。

    调用方正则只放行数字/小数点/指数段，inf/nan/bool 字面量
    进不来，但 ``float("9"*400 + ".0")`` 静默得 inf（Round RF
    实测曾进 pad_strokes 几何）；指数段此前被正则截断，
    ``X1e999`` 只剩尾数 "1" 按 FS 小数位解成微小坐标进几何
    （Round RO）。现指数同小数点记法整段 float 解析，溢出
    inf 非有限一律 None，由调用方沿用既有降级（step-repeat
    畸形、I/J 缺失退弦、坐标行不记录），不猜 0 坐标。
    正常值不变。
    """
    text = raw.strip()
    negative = text.startswith("-")
    if text[:1] in ("+", "-"):
        text = text[1:]
    if trailing and text.isdigit() \
            and 0 < len(text) < total_digits:
        # 尾零省略（%FSTA，Round UH）：省略的是
        # 末尾零，右补零至整数+小数总位数再按
        # 小数位解码；此前按首零省略解，坐标
        # 系统性缩小至多 10^小数位 倍零披露。
        text = text.ljust(total_digits, "0")
    try:
        if "." in text or "e" in text or "E" in text or decimals == 0:
            # decimals==0（%FSLAX40Y40*%）时 text[:-0] 为空串，
            # float("") 裸抛 ValueError（Round RJ 实测）：零小数
            # 位即整数单位，直接 float(text)，超长串溢出 inf
            # 由下方有限守卫降级 None。
            value = float(text)
        elif len(text) <= decimals:
            value = int(text) / (10 ** decimals)
        else:
            value = (
                float(text[:-decimals])
                + int(text[-decimals:] or "0") / (10 ** decimals)
            )
    except (OverflowError, ValueError):
        return None
    value *= scale
    if not math.isfinite(value) or abs(value) > _COORDINATE_BOUND:
        # 超大有限轴值（X1e308，Round RR）同阈值钳制，沿用
        # 既有降级（坐标行不记录/IJ 缺失退弦/SR 畸形）；英制
        # 缩放后溢出 inf（1e308 inch）或超 1e9mm 同降级，
        # 不再按原始单位放行误缩放几何（Round RV）。
        return None
    return -value if negative else value


# %FS 格式状态（Round UH）：(X 小数位, Y 小数位,
# X 整数位, Y 整数位, 尾零省略)。此前只存 X 小数
# 位单值，Y 小数位不同时 Y 坐标按 X 位解码错位，
# 尾零省略与整数位整段丢失。
_FormatState = tuple[int, int, int, int, bool]
_DEFAULT_FORMAT: _FormatState = (5, 5, 4, 4, False)


def _decode_formatted(
        raw: str, state: _FormatState, axis: str,
        scale: float = 1.0) -> float | None:
    """按 %FS 状态解码轴值：X/I 用 X 格式、Y/J 用
    Y 格式（Round UH）。"""
    dec_x, dec_y, int_x, int_y, trailing = state
    if axis in ("X", "I"):
        return _decode_axis(
            raw, dec_x, scale, int_x + dec_x, trailing)
    return _decode_axis(
        raw, dec_y, scale, int_y + dec_y, trailing)


_STEP_REPEAT_RE = re.compile(
    r"%SRX(\d+)Y(\d+)"
    r"I([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d*)?)"
    r"J([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d*)?)\*%$"
)


def _parse_step_repeat_params(
    line: str, decimals: _FormatState | int, units: str
) -> tuple[int, int, float, float] | None:
    """解析 %SRX..Y..I..J..*% 参数；格式良好时返回 (X, Y, I_mm, J_mm)。

    I/J 编码与坐标同口径（Round NO 钉住）：无小数点时按当前 FS
    小数位解码（语料 %SRX2Y2I100000J100000*% 在 5 位小数下为
    1.0mm），带小数点时按当前单位的十进制数读；inch 换算 mm。
    缺字段、X/Y<1、重复数>1 的轴步距非正、非有限值一律返回
    None（畸形降级、只计数不猜）。单重复轴的步距不校验正负。
    """
    if isinstance(decimals, int):
        decimals = (decimals, decimals, 4, 4, False)
    match = _STEP_REPEAT_RE.match(line)
    if match is None:
        return None
    try:
        repeats_x = int(match.group(1))
        repeats_y = int(match.group(2))
    except ValueError:
        # 超长重复数 int() 抛 ValueError（int 字符串转换上限，
        # Round RH）：畸形降级 None，不中断整批解析。
        return None
    if repeats_x < 1 or repeats_y < 1:
        return None
    scale = 25.4 if units == "inch" else 1.0
    # 步距经 _decode_axis 缩放后 mm 判界（Round RU/RV，与钻孔/
    # aperture RT 口径统一）：英制 I=1e9 原始界内、缩放后
    # 2.54e10mm 超界畸形降级 None（只计数不猜）；含界 1e9mm
    # 合法。
    step_i = _decode_formatted(
        match.group(3), decimals, "I", scale)
    step_j = _decode_formatted(
        match.group(4), decimals, "J", scale)
    if step_i is None or step_j is None:
        return None
    if repeats_x > 1 and step_i <= 0:
        return None
    if repeats_y > 1 and step_j <= 0:
        return None
    return repeats_x, repeats_y, step_i, step_j


def _arc_bbox_sample_points(
    start: Point,
    end: Point,
    offset: Point,
    clockwise: bool,
    single_quadrant: bool = False,
) -> list[Point]:
    """G02/G03 弧线中间采样点，仅供 bbox 使用。

    圆心 = 起点 + (I, J)，半径取圆心到起点的距离（终点不在同一
    圆上时仍按起点半径采样，终点本身照常进 bbox）；G02 顺时针、
    G03 逆时针定扫掠方向。G75 多象限（及未声明的既有口径）
    起点=终点为整圆；G74 单象限（Round NM）起点=终点不按整
    圆、扫掠超 90° 与单象限语义矛盾，均返回空退回弦近似，
    不猜零扫掠几何。半径为零或扫掠角为零（终点与起点同方向）
    时同样返回空。
    """
    center = (start[0] + offset[0], start[1] + offset[1])
    radius = math.hypot(offset[0], offset[1])
    if radius == 0:
        return []
    angle0 = math.atan2(start[1] - center[1], start[0] - center[0])
    if start == end:
        if single_quadrant:
            return []
        sweep = -2.0 * math.pi if clockwise else 2.0 * math.pi
    else:
        angle1 = math.atan2(end[1] - center[1], end[0] - center[0])
        if clockwise:
            sweep = -((angle0 - angle1) % (2.0 * math.pi))
        else:
            sweep = (angle1 - angle0) % (2.0 * math.pi)
        if sweep == 0:
            return []
        if single_quadrant and abs(sweep) > math.pi / 2.0 + 1e-9:
            return []
    points: list[Point] = []
    steps = max(1, math.ceil(abs(sweep) / _ARC_BBOX_STEP_RAD))
    for index in range(1, steps):
        angle = angle0 + sweep * index / steps
        points.append(
            (center[0] + radius * math.cos(angle),
             center[1] + radius * math.sin(angle))
        )
    # 基数方向（0/90/180/270 度）落在扫掠内时补入，保证 bbox
    # 极值精确，不依赖 5 度步长是否恰好踩中弧顶。
    for quarter in range(4):
        angle = quarter * math.pi / 2.0
        travelled = (
            (angle0 - angle) % (2.0 * math.pi)
            if clockwise
            else (angle - angle0) % (2.0 * math.pi)
        )
        if 0 < travelled < abs(sweep):
            points.append(
                (center[0] + radius * math.cos(angle),
                 center[1] + radius * math.sin(angle))
            )
    return points


def _deprecated_command_unapplied(line: str) -> bool:
    """弃用扩展命令是否带未应用的非恒等语义（Round SB）。

    %IR 旋转角非 360 倍数、%IPNEG 极性反转、%MI 任一轴
    镜像、%OF/%IO 任一轴偏移非零，皆改变图元落点/极性；
    语义不应用（理由见 GerberLayer 字段注释），逐条计数
    披露。恒等形态返回 False；形态不可判（参数畸形/缺失）
    无法证明恒等，同样计数，不猜。%IN/%LN 纯命名无几何
    影响，不在此列。
    """
    match = re.fullmatch(r"%IR([+-]?\d+(?:\.\d*)?)\*%", line)
    if match:
        return float(match.group(1)) % 360.0 != 0.0
    match = re.fullmatch(r"%IP(POS|NEG)\*%", line)
    if match:
        return match.group(1) == "NEG"
    match = re.fullmatch(r"%MIA([01])B([01])\*%", line)
    if match:
        return match.group(1) == "1" or match.group(2) == "1"
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    match = re.fullmatch(
        rf"%(?:OF|IO)(?:A({number})B({number})"
        rf"|X({number})Y({number}))\*%",
        line,
    )
    if match:
        values = [group for group in match.groups() if group]
        return any(float(value) != 0.0 for value in values)
    return bool(re.match(r"%(?:IR|IP|MI|OF|IO)", line))


def parse_gerber(text: str, path: str,
                 _macro_definitions: dict[str, str] | None = None,
                 _expand_step_repeat_operations: bool = False
                 ) -> GerberLayer:
    # _expand_step_repeat_operations（Round TW）：%AB
    # 模板体解析专用——SR 闭块时除端点/几何点/region
    # 外，flash/draw 操作亦按实例平移复制，供模板
    # bounds 展开多实例几何；主层解析不复制操作，
    # 对账口径不变。
    units = "mm"
    decimals = _DEFAULT_FORMAT
    apertures: dict[int, dict[str, object]] = {}
    aperture_units: dict[int, str] = {}
    current_section: str | None = None
    pad_strokes: list[_Stroke] = []
    via_points: list[Point] = []
    track_segments: list[tuple[Point, Point]] = []
    drawn_track_segments: list[DrawnTrackSegment] = []
    drawn_previous: Point | None = None
    has_track_section = False
    current_points: list[Point] = []
    current_aperture: int | None = None
    previous: Point | None = None
    last_x: float | None = None
    last_y: float | None = None
    has_pad_section = False
    has_via_section = False
    layer_name = ""
    region_count = 0
    regions: list[GerberRegion] = []
    clear_region_count = 0
    # 当前 dark region 的环集（Round NI）：D02 起新环，D01/modal 续点。
    region_rings: list[list[Point]] | None = None
    region_section: str | None = None
    region_arc = False
    region_arc_edges: list[tuple[int, int, Point | None, bool, bool]] = []
    # 当前 clear region 的环集（Round NN）：与 dark 分开保留。
    clear_regions: list[GerberRegion] = []
    clear_region_rings: list[list[Point]] | None = None
    clear_region_section: str | None = None
    clear_region_arc = False
    clear_region_arc_edges: list[
        tuple[int, int, Point | None, bool, bool]
    ] = []
    clear_primitive_count = 0
    step_repeat_block_count = 0
    step_repeat_instance_count = 0
    step_repeat_malformed_block_count = 0
    step_repeat_pitches_mm: list[tuple[float, float]] = []
    step_repeat_expanded_endpoints: list[Point] = []
    step_repeat_expansion_downgraded_block_count = 0
    step_repeat_expanded_via_point_count = 0
    step_repeat_expanded_track_segment_count = 0
    step_repeat_track_suppression_required = False
    step_repeat_expanded_region_count = 0
    step_repeat_unexpanded_region_count = 0
    step_repeat_unexpanded_clear_primitive_count = 0
    step_repeat_unexpanded_draw_count = 0
    # 跨 SR 边界 draw（Round TX）：边界 flush 前的
    # modal 点与闭块实例数；边界后首个操作若是
    # D01/modal draw 且无块内起点，段起点在边界
    # 另一侧，基础段记录但不展开（下标入集合供
    # 闭块过滤/计数）。D02/D03/region/clear 首操
    # 作即清除，不跨多操作猜连段。
    boundary_point: Point | None = None
    boundary_close_instances = 0
    crossing_draw_operation_indices: set[int] = set()
    crossing_drawn_segment_indices: set[int] = set()
    # 跨 SR 边界 pad/via stroke（Round TY）：跨界
    # draw 段 TX 已不展开，但 stroke 被边界 flush
    # 切分后块内部分端点/via 点此前仍展开成幻影
    # 实例（可假绿匹配源焊盘/过孔）。跨入 stroke
    # 标记其 pad_strokes/via_points 下标闭块过滤；
    # 块内 stroke 跨出（闭块后 D01 续画）时撤回
    # 其已展开端点/via 点。基础点照常入账，未展
    # 开缺口由 step_repeat_unexpanded_draws 披露。
    crossing_stroke_pending = False
    crossing_pad_stroke_indices: set[int] = set()
    crossing_via_point_indices: set[int] = set()
    pending_stroke_retraction: dict | None = None
    # D02 子段（Round TY）：current_points 批次内以
    # D02 分隔子 stroke；跨界只牵连所在子段，完整
    # 子段 via 点照常展开、闭块候选只取末子段。
    substroke_start = 0
    crossing_substroke_ranges: list[tuple[int, int]] = []
    # 跨 SR 边界 dark region 标记（Round NR）：SR 开块时已有
    # 未收尾 region（G36 在块外）置 pending，该 region 收尾
    # 入列时记其下标为跨边界、不得展开（环集含块外点）；
    # 块内新 G36 放弃旧环集时 pending 清除。
    dark_region_crossing_pending = False
    dark_region_crossing_indices: set[int] = set()
    # dark region 语句 id（Round TV）：G36 逐个编号，
    # 派生对象（pad stroke/via 点/drawn 段）带归属，
    # SR 闭块时跨边界 region（开块时已开/闭块时未
    # 收尾）的派生对象不展开复制。此前 region 环集
    # 计未展开，环点却经 via/drawn/pad 端点三通道
    # 复制成幻影实例（可假绿匹配源 via/焊盘）。
    region_seq = 0
    current_region_id: int | None = None
    # 被嵌套 G36 放弃的 region id 集合（Round TW，
    # TV 交叉残留）：SR 块内 G36#1 被嵌套 G36#2
    # 放弃、闭块时 #2 仍跨界时，跨界集合只含
    # 开块/闭块两端 id，#1 的派生段/环点仍幻影
    # 展开。SR 开块快照本集合，闭块时块内新增
    # 放弃 id 一并入跨界过滤集。
    abandoned_region_ids: set[int] = set()
    current_point_region_ids: list[int | None] = []
    via_point_region_ids: list[int | None] = []
    # SR 边界后首个 track 操作的续画监视（Round NQ）：边界重置
    # drawn_previous，若紧接着的 track 操作是 D01/modal 续画
    # （无 D02/D03 起点），该腿起点在块外、未被记录，实例腿
    # 不可证明，走线 MISSING 抑制保留。
    step_repeat_track_continuation_watch = False
    # 已开启未闭合的 step-repeat 块栈（Round NO/NP/NQ/NR）：
    # 条目为 (参数解析结果或 None, 是否被嵌套污染, 开块时
    # pad_strokes / via_points / drawn_track_segments / regions
    # 起始下标, 开块时 clear_primitive_count, 开块时 clear
    # region 是否未收尾)。实例/pitch/展开只在 %SR*% 正常闭合
    # 时入账；嵌套使内外层一并降级，EOF 未闭合与孤立 %SR*%
    # 计 malformed。
    step_repeat_open: list[
        tuple[
            tuple[int, int, float, float] | None,
            bool, int, int, int, int, int, bool, int, bool,
            int | None, int, bool, int | None,
        ]
    ] = []
    polarity_clear = False
    malformed_polarity_command_count = 0
    malformed_region_command_count = 0
    malformed_unit_command_count = 0
    malformed_format_command_count = 0
    unapplied_deprecated_command_count = 0
    unclosed_aperture_block_count = 0
    unclosed_macro_block_count = 0
    # 宏定义注册表与多行捕获（Round TN）：仅真终结 "*%"
    # 闭合的 %AM 注册（未闭合救援/注释链计未闭合者不注册，
    # 与未闭合计数口径一致）；同名重定义后写覆盖，%ADD
    # 时快照进 aperture_macro_bodies。
    macro_definitions: dict[str, str] = dict(
        _macro_definitions or {})
    aperture_macro_bodies: dict[int, str] = {}
    aperture_block_bodies: dict[int, str] = {}
    aperture_block_contexts: dict[
        int, tuple[str, _FormatState]] = {}
    aperture_block_macro_definitions: dict[int, dict[str, str]] = {}
    # %AB 捕获栈（Round TO）：[编号或 None, 体段列表,
    # 定义时单位, 定义时小数位]；嵌套时外层体含内层
    # 开/闭 token 原文，内层体只含自身内容。未闭合
    # 尝试的捕获在判无闭合时丢弃，不注册模板。
    ab_capture_stack: list[list] = []
    flash_operations: list[tuple[Point, int | None, bool]] = []
    draw_operations: list[
        tuple[Point, Point, int | None, bool, bool,
              Point | None, bool | None, bool | None]] = []
    aperture_geometry_bbox_points: list[Point] = []
    expanded_aperture_flash_count = 0
    extra_aperture_parameter_count = 0
    aperture_bounds_cache: dict[
        int, tuple[float, float, float, float] | None] = {}
    # 光圈定义时序追踪（Round UL，见 GerberLayer
    # 字段注释）：注册计数与定义前 flash/draw 使用
    # 编号集合，供 %AB 模板展开降级判定。
    aperture_definition_counts: dict[int, int] = {}
    aperture_used_before_definition: set[int] = set()
    # 前向宏 flash 几何待回填（Round UN）：%ADD
    # 引用未定义宏时 flash 此前不入几何 bbox
    # 角点、%SR 实例展开亦无角点可复制，宏其
    # 后首定义尺寸判定按首定义快照（UM）而
    # bbox 系统性偏小零披露。现登记待回填
    # flash（中心/形状/参数/单位/所在 SR 块序
    # 号/实例偏移），首定义时记宏体、解析末按
    # 首定义快照回填基础与实例角点；宏始终未
    # 定义者维持 unknown 降级不猜几何。
    pending_macro_flash_geometry: list[dict] = []
    # register_macro 待补集合索引（Round UN，UM
    # 交叉残留）：此前每次 %AM 注册全表扫
    # apertures 与待回填列表补快照/宏体，宏与
    # 光圈多时平方级。现按形状索引等待者：前向
    # %ADD 登记、重定义改形状时摘除，注册只取
    # 本形状等待集合。
    macro_snapshot_waiters: dict[str, set[int]] = {}
    macro_snapshot_waiting_shape: dict[int, str] = {}
    pending_macro_flash_by_shape: dict[str, list[dict]] = {}
    step_repeat_serial_stack: list[int] = []
    step_repeat_next_serial = 0

    def register_macro(name: str, body: str) -> None:
        # 宏注册统一入口（Round UM，UL 交叉残
        # 留）：%ADD 前向引用未定义宏、其后 %AM
        # 首定义时给无快照的引用光圈补首定义快
        # 照——此前只回退宏终表，宏再重定义后先
        # 行 flash 按终表改判（模板内宽 28 对真
        # 25、缩小形态 bounds 偏小假绿）。首定义
        # 快照优先与 TN 已定义快照同口径，后续
        # 重定义不回溯；新 %ADD 仍快照当时宏体。
        macro_definitions[name] = body
        for code in macro_snapshot_waiters.pop(name, ()):
            macro_snapshot_waiting_shape.pop(code, None)
            aperture = apertures.get(code, {})
            if aperture.get("shape") == name and \
                    code not in aperture_macro_bodies:
                aperture_macro_bodies[code] = body
        # 待回填 flash 记首定义宏体（Round UN）：
        # 后续重定义不回溯，与首定义快照同口径。
        for pending in pending_macro_flash_by_shape.pop(
                name, ()):
            if pending["body"] is None:
                pending["body"] = body
        # 宏定义注册失效 bounds 缓存（Round UA）：
        # 引用未定义宏的 %ADD 先 flash 缓存降级
        # None，其后 %AM 定义再 flash 不得沿用。
        aperture_bounds_cache.clear()

    am_capture: tuple[str, list[str], bool] | None = None
    in_region = False
    arc_bbox_points: list[Point] = []
    interpolation = 1  # G01 直线 / G02 顺时针弧 / G03 逆时针弧（modal）
    # 象限模式（Round NM，modal）：G74 单象限 / G75 多象限。
    # 未声明时保留既有 G75 口径（起点=终点整圆），零差基线
    # 不变；显式 G74 后逐弧边钉住单象限语义。
    single_quadrant = False

    def flush_stroke() -> None:
        nonlocal current_points, current_aperture
        nonlocal current_point_region_ids
        nonlocal crossing_stroke_pending
        nonlocal substroke_start, crossing_substroke_ranges
        if current_points:
            if current_section == "pad":
                if crossing_stroke_pending \
                        or crossing_substroke_ranges:
                    crossing_pad_stroke_indices.add(
                        len(pad_strokes))
                pad_strokes.append(
                    _Stroke(
                        tuple(coordinate for point in current_points for coordinate in point),
                        current_aperture,
                        tuple(sorted({
                            region_id
                            for region_id
                            in current_point_region_ids
                            if region_id is not None})),
                    )
                )
            elif current_section == "via":
                ranges = list(crossing_substroke_ranges)
                if crossing_stroke_pending:
                    ranges.append(
                        (substroke_start, len(current_points)))
                for start, end in ranges:
                    crossing_via_point_indices.update(
                        range(len(via_points) + start,
                              len(via_points) + end))
                via_points.extend(current_points)
                via_point_region_ids.extend(
                    current_point_region_ids)
                # 两序列恒等长显式检查（Round UA/UB，
                # TZ/UA 交叉残留）：同步靠成对
                # extend/删除维持，失同步时后续 SR
                # 切片静默错位。显式 raise 不用 assert，
                # python -O 下检查不消失。
                if len(via_points) != len(
                        via_point_region_ids):
                    raise RuntimeError(
                        "via point/region id desync")
        crossing_stroke_pending = False
        substroke_start = 0
        crossing_substroke_ranges = []
        current_points = []
        current_point_region_ids = []
        current_aperture = None

    def flush_at_step_repeat_boundary() -> None:
        # SR 开/闭是图元边界（Round NP）：先收尾当前 stroke，使
        # 块内 pad stroke 可按下标范围干净切分；光圈是 modal 状态，
        # 跨 SR 边界保留，不因 flush 清空。
        nonlocal current_aperture, previous, drawn_previous
        nonlocal step_repeat_track_continuation_watch
        nonlocal boundary_point
        saved_aperture = current_aperture
        flush_stroke()
        current_aperture = saved_aperture
        # 连续边界（闭块紧接开块，Round TY）：previous
        # 已重置时保留上一边界点，跨两界的续画仍按
        # 跨界 draw/stroke 判，不当块内新起点展开。
        if previous is not None:
            boundary_point = previous
        previous = None
        drawn_previous = None
        step_repeat_track_continuation_watch = True

    # 同物理行扩展命令前缀+余段（Round RX/RY）：此前整行进
    # % 分支、非精确匹配一律 continue，前缀命令与同行余段
    # 全吞（%FS 小数位/%ADD 光圈/%LP 极性/%SR 开闭块皆然，
    # %SR 开块参数还因余段解析失败计 malformed、%SR*% 闭块
    # 被当新开块）。现把已知前缀（FS/MO/LP/SR/ADD）与余段
    # 拆成两条逻辑行，前缀走原 % 分支、余段紧随其后按正常
    # 逐行解析——同行口径与分行逐字等价，LP/SR 图元边界、
    # FS 小数位、ADD 定义时单位的先后语义不变；余段可再带
    # 前缀（链式逐个拆）。无余段时走原精确分支。ADD
    # 前缀泛化（Round RZ）：宏形态（无参 %ADD10MyMacro*%、
    # 宏名含数字/符号 %ADD10Rect1,2.0X3.0*%）此前正则
    # 不匹配、同行余段整吞而分行正常；现 ADD 编号后以
    # 字母起的任意非 "*%" 段皆可拆行。入表口径 Round SA
    # 泛化（见 % 分支 ADD 处）：宏形态入表判
    # unknown_aperture_shape，不再与真未定义混同；无形状
    # %ADD10*% 由 SA 未知前缀泛化拆行救回余段、仍不入表。
    # 属性/宏前缀（Round RZ）：%TF/%TA/%TD/%AM 此前同样
    # 整行吞余段。扩展命令终结符是 "*%" 对而非单个 "*"
    # ——%AM 宏体以 "*" 分隔图元、属性值可含 "*"，按首个
    # "*" 拆会截断；按首个 "*%" 拆则体内 "*" 不截断。
    # 前缀体内不许再含 "%"（[^%]*）：属性值/宏注释含 "%"
    # 时终结位置歧义，不拆、保持整行吞披露口径。余段须
    # 以可识别块首（% G X Y D M I J *）开头，数字等歧义
    # 开头（疑为值/注释续文）同样不拆。前缀本身仍走原
    # % 分支（无状态），只救回余段。
    # 未知 % 前缀泛化（Round SA）：其余扩展命令（弃用
    # %IR/%IP/%OF/%IN/%LN/%MI 等与未知代码）此前同行余段
    # 整吞、分行正常。扩展命令终结符同为 "*%" 对，现两
    # 字母代码起、体内无 "%"、余段块首门同上者一律拆行，
    # 同行与分行等价；命令语义（旋转/极性/偏移/镜像）
    # 仍不应用，与分行既有口径一致、不因拆行新增猜测。
    # %AM/%TF/%TA/%TD/%TO 排除在泛化外（Round SC），体内 "%"
    # 歧义门不被绕过。单字母/空代码不拆，维持披露。
    # 多行 %AM 宏体（Round SA）：宏定义跨物理行时此前无
    # 状态机，注释图元/变量赋值行含 X/Y/D/G 字样被当
    # 坐标/选光圈/region 行误解析（幻影 via、D 码劫持、
    # modal 轴污染、G36 计数）。现开行（%AM 名* 且本行
    # 无 "*%"）后进吞噬状态至首个 "*%"，闭合行余段过
    # 块首门后插回逻辑行链式解析；体内 "%"（注释含
    # 百分号）不影响终结判定。无闭合 "*%" 在后（文件
    # 截断/畸形）不进状态，维持旧逐行口径披露，不把
    # 其后真坐标整段吞掉。%AB 光圈块同理：块内几何是
    # 光圈模板非板上图元，此前计入 via；现 %ABDnn*%
    # 开块吞至 %AB*%（含同行开闭），块光圈入表判
    # unknown_aperture_shape，闭合余段同门插回；无闭合
    # 不进状态维持旧口径。
    # G04 注释+余段（Round RZ）：此前整行进 G04 分支
    # continue，同行坐标全吞。注释终结符是首个 "*"，按
    # 首个 "*" 拆、余段块首门同上：注释含 "*" 且其后为
    # 数字续文（"2*3 note*X.."）时不拆、整行吞披露，
    # 不猜注释意图；节名注释拆后先切区段再解析余段，
    # 与分行等价。无 "*" 的 G04 行维持整行注释口径。
    logical_lines = text.splitlines()
    # 同行多块 region 边界拆行（Round TU）：紧凑
    # Gerber 一行多块（G36*X..D02*..*G37*）此前
    # G36 分支命中后 elif G37 永不评估，环点逐块
    # 被当单点环、region 永不收尾吞其后行。含
    # G36/G37 块 token 且无 %/注释的行按 "*" 块
    # 拆成逻辑行，与分行逐字等价；单块行不变。
    _expanded_lines: list[str] = []
    for _raw_line in logical_lines:
        if (_raw_line.startswith("G04") or "%" in _raw_line
                or not re.search(r"(?:^|\*)G0?(?:36|37)\*",
                                 _raw_line)):
            _expanded_lines.append(_raw_line)
        else:
            _expanded_lines.extend(
                block + "*" for block in _raw_line.split("*")
                if block.strip())
    logical_lines = _expanded_lines
    line_index = 0
    # Round SA 吞噬状态：None / "AM"（多行宏体）/ "AB"
    # （光圈块），终结符分别为 "*%" 与 "%AB*%"。%AB 按
    # 深度计数（Round SB）：嵌套 %ABDnn 开块此前首个
    # %AB*% 即误闭外层，内层块后几何泄漏为幻影图元、
    # 内层光圈不入表；现开/闭 token 逐个计深度，内层
    # 光圈同入表判 unknown，深度归零才闭合。块内 SR/
    # region/%LP 同为模板内容一并吞噬，不进板上状态。
    swallow_until: str | None = None
    ab_depth = 0
    # 未闭合 %AB 计数防重（Round SD）：首个失败开块按
    # 后文最终深度一次计全部未闭合块，其中后文开块已
    # 计入者（extra）其后逐个失败时不再重复计。
    ab_counted_extra = 0

    def strip_g04_comment(segment: str) -> str:
        # G04 注释至首个 "*"（Round SF）：块内注释行含
        # %AB*%/%ABDnn*% 字样此前被当真闭/开 token，
        # 误闭外层泄漏模板几何、误开嵌套计未闭合。
        # 注释段不参与 token 扫描，注释后余段照常。
        # 同行多段注释逐段剥（Round SG）：此前只剥首段，
        # 开行/吞噬行第二段注释内假闭 token 误闭外层
        # 泄漏模板几何、假开 token 计未闭合且光圈入表。
        while True:
            index = segment.find("G04")
            # 块内 0 注释段同剥（Round SJ）：此前
            # 0 note %AB*% fake* 段内假闭 token 误闭
            # 外层泄漏模板几何。0 注释须段首/"*"/"%"
            # 后且后随空白（宏注释图元规范形态），
            # 剥至首个 "*"，注释后余段照常。段首标记
            # 后空白同认（Round SK）：此前开行同行
            # "%ABD10*% 0 note %AB*% fake*" 与闭合余段
            # "%AB*% 0 note*G04 note*X.." 的空格 0 注释
            # 不剥，假闭误闭泄漏模板几何、余段几何因
            # 块首门整吞；现 "*"/"%" 后空白再 0 同剥，
            # G04/0 混合注释余段照常救回。段首前导空白
            # 同认（Round SL）：%AB 开块后文深度前瞻对
            # 未 strip 的原始行扫描，前导空格 0 注释此前
            # 不剥、注释内假开 token 计深度致外层误判
            # 未闭合、模板几何泄漏；现段首空白后 0 同剥。
            # 纯 "0" 段同剥（Round SO）：此前 0 注释须
            # 后随空白，闭合余段 "%AB*%0*%LPC*%"/
            # "%AB*%G04 note*0*%MOIN*%" 的纯 "0" 段
            # 不剥，余段 "0*%LP../%MO.." 链救援不认、
            # 极性/单位静默丢失，与 0 note 链不一致。
            # 现段首/"*"/"%" 后纯 "0" 段（0 后即 "*"
            # 分隔）同剥至分隔符，余段 % 命令照常；
            # "0.5" 等数值段 0 后非空白/"*" 不误剥。
            # 纯 "0" 段无分隔直跟真命令救援（Round
            # TC）：闭合余段 "%AB*%0*0%SR..*%/%FS../
            # %LPC*%/%MOIN*%/%ABD11*%" 此前末个纯
            # "0" 后即 "%" 非空白/"*" 不剥，余段
            # "0%SR.." 链救援不认——SR 计 malformed
            # 不展开、FS 不生效坐标错位十倍、LP/MO
            # 静默丢失、嵌套 AB 模板几何泄漏，与纯
            # 链带 "*" 分隔余段（SO）及 %AM 纯链同
            # 行救援（TB）均不一致；直跟坐标
            # "0X..D03*" 同整吞。现纯 "0" 直跟 %
            # 扩展命令/真命令形态时只剥 "0" 本身、
            # 命令照常；"0 %AB*% fake" 空格形态维持
            # 注释口径不救援（假 token pin 不变）。
            rescue = re.search(
                r"(?:^[ \t]*|(?<=[*%])[ \t]*)0"
                r"(?=%(?:ADD\d|LP[CD]\*|FS|MO(?:MM|IN)|SR"
                r"|T[AFDO](?:\.|\*)|AM|AB(?:D\d|\*)"
                r"|IR|IP|OF|MI|IN|LN)"
                r"|[GDM](?!04)\d|[XYIJ][+-]?(?:\d|\.\d))",
                segment)
            if rescue and (index < 0
                           or rescue.start() < index):
                zero_at = segment.find("0", rescue.start())
                segment = (segment[:zero_at]
                           + segment[zero_at + 1:])
                continue
            zero = re.search(
                r"(?:^[ \t]*|(?<=[*%])[ \t]*)0(?:[ \t]|(?=\*))",
                segment)
            if zero and (index < 0 or zero.start() < index):
                index = zero.start()
            if index < 0:
                return segment
            star = segment.find("*", index)
            if star < 0:
                return segment[:index]
            segment = segment[:index] + segment[star + 1:]

    def find_am_terminator(segment: str, start: int = 0) -> int:
        # %AM 真终结 "*%" 定位（Round SG）：吞噬/前瞻/
        # 单行扫描此前裸 find "*%"，体内 G04 注释或
        # 0 注释图元含 "*%" 时误终结——注释后体行
        # 泄漏为板上几何、次行起 G04 更先触发门计
        # 未闭合。注释段至其首个 "*" 不参与终结判定
        # （与 %AB G04 口径一致），注释后真终结照常；
        # 无 "*" 收尾的注释段后无终结。G04 须在段首/
        # "*" 后（宏名内字样不误剥），0 注释图元须
        # 段首/"*" 后且后随空白（规范形态）。
        index = start
        while index < len(segment):
            if segment[index] == "0" and re.search(
                    r"(?:^|\*)[ \t]*$", segment[:index]):
                # 纯 "0" 段后同行 % 扩展命令救援
                # （Round TB）：%AMFOO*..*0*0%SR..*%/
                # %FS.. 此前无 "*%" 分隔，% 命令自身
                # "*%" 被当宏终结整吞——SR 不展开计
                # malformed、FS 不生效、未闭合零计数，
                # 与纯链后分行 % 命令救援+计数、注释
                # 链同行救援（SL）均不一致。现纯 "0"
                # 段后 % 扩展命令作救援点返回其 "%"
                # 位置（调用方以 segment[end]=="%"
                # 区分真终结 "*%"，计未闭合一并插回
                # 救援）；"0 note"/图元段后 % 不触发。
                rescue = re.match(
                    r"0[ \t]*(%(?:ADD\d|LP[CD]\*|FS"
                    r"|MO(?:MM|IN)|SR|T[AFDO](?:\.|\*)"
                    r"|AM|AB(?:D\d|\*)|IR|IP|OF|MI|IN|LN))",
                    segment[index:])
                if rescue:
                    return index + rescue.start(1)
            comment_end = -1
            if segment.startswith("G04", index) and (
                    index == 0 or segment[index - 1] in "*% \t"):
                comment_end = segment.find("*", index + 3)
            elif segment[index] == "0" and (
                    index == 0 or segment[index - 1] == "*") \
                    and index + 1 < len(segment) \
                    and segment[index + 1] in " \t":
                comment_end = segment.find("*", index + 1)
            if comment_end >= 0:
                # 注释段首个 "*" 即 "*%" 且余段过块首门
                # /行尾者为真终结（注释图元无独立 "*" 分
                # 隔、直接以 "*%" 收宏，如 0 note*%X..）；
                # 余段续文者为注释内 "*%"，跳过继续。
                if segment.startswith("*%", comment_end):
                    remainder = segment[comment_end + 2:].strip()
                    # 注释段尾 "*%" 后两字母为 % 扩展命令
                    # 被 "*%" 切开的余段（0 note*%ADD..，
                    # Round SL）：同作候选终结，调用方以
                    # "%"+余段救援并计未闭合，不把 %ADD
                    # 自身 "*%" 当宏终结吞命令。
                    if not remainder or re.match(
                            r"[%GXYDMIJ*]|(?:ADD\d|LP[CD]\*|FS|MO(?:MM|IN)|SR|T[AFDO](?:\.|\*)|AM|AB(?:D\d|\*)|IR|IP|OF|MI|IN|LN)", remainder):
                        return comment_end
                index = comment_end + 1
                continue
            if segment.startswith("G04", index) and (
                    index == 0 or segment[index - 1] in "*% \t"):
                return -1
            if segment[index] == "0" and (
                    index == 0 or segment[index - 1] == "*") \
                    and index + 1 < len(segment) \
                    and segment[index + 1] in " \t":
                return -1
            if segment.startswith("*%", index):
                return index
            index += 1
        return -1

    def am_comment_chain_residual(segment: str) -> str:
        # %AM 注释链余段（Round SL）：逐段消费 G04/0
        # 注释段（"*" 分隔），返回其后余段。注释链后
        # 紧跟 % 扩展命令（G04 note*0 note*%ADD..）是
        # 未闭合救援而非宏终结——此前 find_am_
        # terminator 把注释段尾 "*" 或 %ADD 自身 "*%"
        # 当终结，%ADD/%LP 被吞且未闭合零计数，与
        # 注释链后分行 % 命令救援+计数不一致。余段
        # 为 "%" 单独（0 note*% 真终结）或 % 后坐标
        # 字样（0 note*%X..）不属扩展命令救援。
        parts = segment.split("*")
        index = 0
        while index < len(parts):
            part = parts[index].strip()
            if part.startswith("G04") or re.match(
                    r"0(?:[ \t]|$)", part):
                index += 1
                continue
            break
        return "*".join(parts[index:]).strip()

    def scan_ab_tokens(segment: str, depth: int) -> tuple[int, str | None]:
        nonlocal malformed_region_command_count
        # 逐个扫描 %ABDnn*% 开块 / %AB*% 闭块 token 调整
        # 深度；深度归零返回其后余段，未归零返回 None。
        # 同步捕获模板体（Round TO）：token 前文本进全部
        # 活跃捕获，内层开/闭 token 原文只进外层捕获；
        # 闭合时注册体与定义时上下文，未闭合不注册。
        segment = strip_g04_comment(segment)
        position = 0
        for token in re.finditer(r"%AB(?:D(\d+))?\*%", segment):
            prefix = segment[position:token.start()]
            for capture in ab_capture_stack:
                capture[1].append(prefix)
            if token.group(1) is not None:
                code: int | None = None
                try:
                    code = int(token.group(1))
                    if in_region:
                        # region 内 %ABD（Round UI）：同
                        # %ADD/%AM 口径计畸形 region 命
                        # 令、不入表不注册模板，块体仍
                        # 吞噬不污染环点；嵌套开块同抑
                        # 制（捕获第五元标记）。仅跳过
                        # 注册不销毁既有同号定义（Round
                        # UJ，UI 交叉残留）：此前 pop
                        # 既有 apertures/模板体，同号
                        # 重定义尝试使 region 后 flash
                        # 变 undefined，与 region 内
                        # %ADD 只跳过不销毁口径不一致。
                        malformed_region_command_count += 1
                    elif ab_capture_stack:
                        # 模板内 %ABD（Round UK）：嵌套
                        # 定义只属外层模板体（展开子解
                        # 析注册），此前照常全局注册——
                        # 同号覆盖模板外既有定义、闭块
                        # 后 flash 按模板内几何判，与模
                        # 板内 %ADD/%AM 不泄漏口径分裂
                        # （含 %AB 模板 %SR 内定义形
                        # 态）。仅跳过注册不销毁既有，
                        # 捕获第五元标记抑制闭合注册。
                        pass
                    else:
                        apertures[code] = {"shape": "AB", "raw": ""}
                        aperture_definition_counts[code] = (
                            aperture_definition_counts.get(
                                code, 0) + 1)
                        aperture_units[code] = units
                        # 重定义先清除旧模板：未闭合时
                        # flash 不得沿用旧几何判尺寸/
                        # bbox。
                        aperture_block_bodies.pop(code, None)
                        aperture_block_contexts.pop(code, None)
                        aperture_block_macro_definitions.pop(
                            code, None)
                        aperture_macro_bodies.pop(code, None)
                        # bounds 缓存全清（Round UA）：
                        # 模板可被其它 %AB 模板引用，
                        # 引用方缓存只按自身编号失效
                        # 会沿用旧几何。
                        aperture_bounds_cache.clear()
                except ValueError:
                    # 超长编号同 ADD 口径：跳过入表，深度不变
                    # （Round TQ，TO 交叉残留：此前注释称
                    # 深度不变、代码仍 push+depth+1，后续
                    # %ADD 被整吞进畸形块）。
                    code = None
                for capture in ab_capture_stack:
                    capture[1].append(token.group(0))
                if code is not None:
                    # 第五元为注册抑制标记：region 内
                    # （Round UI）或嵌套模板内（Round
                    # UK，压栈前已有活跃捕获）闭合时
                    # 不注册模板体到全局表。
                    ab_capture_stack.append(
                        [code, [], units, decimals,
                         in_region or bool(ab_capture_stack)])
                    depth += 1
            else:
                if depth <= 0:
                    # 游离闭块（超长开块被跳过后的 %AB*%
                    # 等）：不减深度、不吞余段。
                    position = token.end()
                    continue
                if ab_capture_stack:
                    capture = ab_capture_stack.pop()
                    if capture[0] is not None and not (
                            len(capture) > 4 and capture[4]):
                        aperture_block_bodies[capture[0]] = "".join(
                            capture[1])
                        aperture_block_contexts[capture[0]] = (
                            capture[2], capture[3])
                        aperture_block_macro_definitions[
                            capture[0]] = dict(macro_definitions)
                for capture in ab_capture_stack:
                    capture[1].append(token.group(0))
                depth -= 1
                if depth == 0:
                    return depth, segment[token.end():].strip()
            position = token.end()
        tail = segment[position:]
        for capture in ab_capture_stack:
            capture[1].append(tail)
            capture[1].append("\n")
        return depth, None
    while line_index < len(logical_lines):
        raw_line = logical_lines[line_index]
        line_index += 1
        line = raw_line.strip()
        if not line:
            continue
        am_unclosed_at_line_start = unclosed_macro_block_count
        if swallow_until == "AM":
            end = find_am_terminator(line)
            if end < 0:
                if am_capture is not None:
                    am_capture[1].append(line)
                continue
            swallow_until = None
            if line[end] != "%" and am_capture is not None:
                # 真终结闭合才注册宏定义（Round TN）；纯 "0"
                # 救援点是未闭合，不注册。region 内 %AM
                # （Round UI）：region 语句只许轮廓命令，
                # 定义命令此前照常注册泄漏 region 后且
                # 零披露；现计畸形 region 命令、不注册，
                # 宏体仍吞噬不污染环点。
                am_capture[1].append(line[:end])
                if am_capture[2]:
                    malformed_region_command_count += 1
                else:
                    register_macro(
                        am_capture[0],
                        "*".join(am_capture[1]))
            am_capture = None
            if line[end] == "%":
                # 纯 "0" 段救援点（Round TB）：宏未闭合
                # 计一，% 扩展命令整段插回救援。
                unclosed_macro_block_count += 1
                remainder = line[end:].strip()
            else:
                remainder = line[end + 2:].strip()
            if re.match(r"(?:ADD\d|LP[CD]\*|FS|MO(?:MM|IN)|SR|T[AFDO](?:\.|\*)|AM|AB(?:D\d|\*)|IR|IP|OF|MI|IN|LN)", remainder):
                remainder = "%" + remainder
            if remainder and re.match(r"[%GXYDMIJ*]", remainder):
                logical_lines.insert(line_index, remainder)
            continue
        if swallow_until == "AB":
            ab_depth, remainder = scan_ab_tokens(line, ab_depth)
            if remainder is None:
                continue
            swallow_until = None
            if remainder and re.match(r"[%GXYDMIJ*]", remainder):
                logical_lines.insert(line_index, remainder)
            continue
        # %AM 开行形态变体（Round SF）：此前开行正则
        # %AM[^*\s]+\* 只认无空格非空宏名+*，空格/空名
        # （%AMFOO BAR*/%AM*）与无 * 终结（%AMFOO%/
        # %AMFOO 整行）不进前瞻，闭合宏首行坐标泄漏
        # 幻影 via、未闭合零计数。现名段放宽至任意非
        # "*%" 字符（含空格/符号/空名），无 * 整行同走
        # 前瞻+计数口径；符号名（-/./_/$）此前已认。
        # 名段含 "%"（Round SG）：%AMFOO%BAR* 此前名段
        # [^*%] 截断不进前瞻，闭合宏首行坐标泄漏幻影
        # via、未闭合零计数、单行余段整吞。现名段放宽
        # 至任意非 "*" 字符（"%" 不再截断）；无 *+同行
        # 真命令余段（%AMFOO%BAR%X..）仍走下方裸余段
        # 救援，不进前瞻防重复计数。开行无真终结以
        # find_am_terminator 判：同行 G04/0 注释内 "*%"
        # 不算终结、仍进前瞻吞噬（见 SG 注释段口径）。
        am_bare_remainder = re.match(
            r"%AM[^*]*?%((?:%[A-Za-z]{2}|[GDM]\d"
            r"|[XYIJ][+-]?(?:\d|\.\d)|\*).*)$", line)
        if (
            re.match(r"%AM[^*]*\*", line)
            or re.match(r"%AM[^*]*$", line)
        ) and find_am_terminator(line) < 0 \
                and not am_bare_remainder:
            # 前瞻限定（Round SC，SA 交叉残留）：此前 any()
            # 扫全部后续行，未闭合 %AM 后文任意无关 "*%"
            # （如 %ADD 定义行）即进吞噬、中间真命令整段
            # 误吞。现逐行前瞻：首个块首门行（% G X Y D
            # M I J 起的真命令）出现在 "*%" 之前即判无
            # 闭合不进状态；宏体行以图元码数字/$ 变量起，
            # 不触发门。终结行本身以门字起（如 %ADD..*%）
            # 同判真命令、不作宏终结。门字须成真命令形态
            # （Round SD）：此前 Xnote/Dnote/Gnote 类非规范
            # 宏体行单字母即触发门、判无闭合，后续注释内
            # 几何字样泄漏为幻影 via；现 % 两字母/G/D/M
            # 后随数字、X/Y/I/J 后随数值才触发。G04/X 数值
            # 类真命令形态宏体行与未闭合后真命令不可区分，
            # 仍触发门（量化边界，见 SD 报告）。首个体行
            # 豁免门判定（Round SD 追加，SC 交叉验证）：
            # 闭合宏首行即坐标字样（X..Y..D03）亦吞噬不
            # 入账、块后坐标正常；首行含 "*%" 判闭合（SA
            # 注释行闭合+余段口径不变），首行 % 扩展命令
            # 仍触发门（未闭合后 %ADD 救援不变），未闭合
            # 后首行真坐标、次行真命令仍判无闭合（SC pin
            # 不变）。注 line_index 读行后已自增，原切片
            # 本不含当前行，豁免对象是首个体行。豁免按
            # 首个非空体行判（Round SE，SD 交叉验证）：
            # 此前 offset==0，%AM 后空行/纯空白行消耗
            # 豁免，闭合宏首行坐标触发门判无闭合、体内
            # 坐标泄漏幻影 via；现空行不消耗豁免。开行
            # 同行体段消耗豁免（Round SG）：%AMFOO*1,..*
            # 后次行坐标字样此前仍享首行豁免整吞，与
            # 分行形态（图元行后坐标行触发门计未闭合）
            # 不一致；现开行 "*" 后有非空体段即视为首
            # 体行已现，次行同分行口径判门。开行无体段
            # （%AMFOO* 整行）豁免仍给首个非空体行。
            am_closed = False
            am_open = re.match(r"%AM[^*]*\*(.*)$", line)
            # 开行同行 G04 体段不消耗豁免（Round SH）：
            # %AMFOO*G04 note* 后次行坐标字样此前因同行
            # 体段非空消耗首行豁免、触发门计未闭合泄漏
            # 幻影 via，与分行 G04 首行豁免不一致。现同
            # 行体段全为 G04 注释段（无 "*" 尾段同）时
            # 豁免仍给首个非空体行；含图元段照常消耗
            # （SG 口径不变）。
            am_same_line_body = (
                am_open.group(1).strip() if am_open else "")
            # 同行 0 注释体段同豁免（Round SI）：此前
            # %AMFOO*0 note* 同行 0 注释段消耗首行豁免，
            # 次行坐标字样触发门计未闭合泄漏幻影 via，
            # 与同行 G04（SH）/分行 0 首行不一致。现同行
            # 体段全为 G04/0 注释段（0 后空白或段尾，
            # 无 "*" 尾段同）时豁免仍给首个非空体行；
            # 含图元段照常消耗（SG 口径不变）。
            am_first_body_line = not am_same_line_body or all(
                not segment.strip()
                or segment.strip().startswith("G04")
                or re.match(r"0(?:[ \t]|$)", segment.strip())
                for segment in am_same_line_body.split("*"))
            for later in logical_lines[line_index:]:
                stripped = later.strip()
                if not stripped:
                    continue
                # G04 注释行不触发门、不消耗豁免（Round
                # SH 无 "*" 形态，SK 泛化至带 "*"）：此前
                # 带 "*" G04 次行成首体行消耗豁免，其后
                # 坐标字样行触发门，闭合宏计未闭合泄漏
                # 幻影 via；0/G04 任意序注释链同然。G04
                # 是注释本身，与 0 注释同口径继续前瞻，
                # 段内真终结判闭合，后续图元/坐标行仍
                # 享豁免、% 扩展命令仍触发门救援（未闭
                # 合后 %ADD 救援不变）。SH「带 * G04 次
                # 行门不变」口径随豁免链定版更新。
                if stripped.startswith("G04"):
                    # 注释链同行 % 扩展命令救援（Round
                    # SL，见 am_comment_chain_residual）：
                    # 触发门判未闭合，% 命令落回逐行救援。
                    if re.match(
                            r"%[A-Za-z]{2}",
                            am_comment_chain_residual(stripped)):
                        break
                    if find_am_terminator(stripped) >= 0:
                        am_closed = True
                        break
                    continue
                # 次行 0 注释不消耗豁免（Round SJ）：此前
                # %AMFOO* 后 0 note* 首体行消耗豁免、次行
                # 坐标字样触发门计未闭合泄漏幻影 via，
                # 与同行 0 注释（SI）不一致。0 注释是宏
                # 注释图元本身，含图元字样亦然；其段内
                # 真终结判闭合，后续图元行仍享豁免、
                # 真命令仍触发门救援。
                if re.match(r"0(?:[ \t]|$)", stripped):
                    if re.match(
                            r"%[A-Za-z]{2}",
                            am_comment_chain_residual(stripped)):
                        break
                    if find_am_terminator(stripped) >= 0:
                        am_closed = True
                        break
                    continue
                is_first_body_line = am_first_body_line
                am_first_body_line = False
                if is_first_body_line and not re.match(
                        r"%[A-Za-z]{2}", stripped):
                    if find_am_terminator(stripped) >= 0:
                        am_closed = True
                        break
                    continue
                if re.match(
                    r"(?:%[A-Za-z]{2}|[GDM]\d"
                    r"|[XYIJ][+-]?(?:\d|\.\d))",
                    stripped,
                ):
                    break
                if find_am_terminator(stripped) >= 0:
                    am_closed = True
                    break
            if am_closed:
                swallow_until = "AM"
                am_open_match = re.match(r"%AM([^*]*)\*(.*)$", line)
                if am_open_match:
                    am_capture = (
                        am_open_match.group(1).strip(),
                        [am_open_match.group(2)]
                        if am_open_match.group(2) else [],
                        in_region,
                    )
                else:
                    am_capture = (line[3:].strip(), [],
                                  in_region)
                continue
            # 判无闭合计数披露（Round SE，见字段注释）：
            # 不进吞噬、落回旧逐行口径（真命令救援不变），
            # 逐开行计一。次行起真命令形态宏体行误判同计
            # ——泄漏的幻影几何由此可归因，不另设键猜测
            # 区分真未闭合与误判。
            unclosed_macro_block_count += 1
        if am_bare_remainder:
            # 无 * 开行+同行余段（Round SF）：%AMFOO%X..
            # 此前名段吞余段至其 *、判未闭合且余段真
            # 坐标整吞。现计未闭合一、余段过块首门插回
            # 救援，与未闭合后真命令救援同口径。余段须
            # 成真命令形态（Round SG）：名段含 "%" 时
            # %BAR 类名续段不误作余段救援，%X 数值/
            # %GDM 数字/% 两字母才救援（见上方定义）。
            unclosed_macro_block_count += 1
            logical_lines.insert(
                line_index, am_bare_remainder.group(1).strip())
            continue
        ab_open = re.match(r"%ABD(\d+)\*%(.*)$", line)
        if ab_open:
            try:
                int(ab_open.group(1))
            except ValueError:
                # 超长编号不开块（Round TQ）：整行跳过、
                # 同行余段过块首门救援，后续定义不被吞。
                remainder = ab_open.group(2).strip()
                if remainder and re.match(
                        r"[%GXYDMIJ*]", remainder):
                    logical_lines.insert(line_index, remainder)
                continue
            # 开行余段连同开块 token 一并深度扫描（Round
            # SB）：同行嵌套开/闭逐个计数，深度归零余段
            # 过块首门插回；未归零且后文有闭合才进吞噬，
            # 无闭合不进状态维持旧口径、已入表条目保留。
            ab_capture_start = len(ab_capture_stack)
            ab_depth, remainder = scan_ab_tokens(line, 0)
            if remainder is not None:
                ab_depth = 0
                if remainder and re.match(
                        r"[%GXYDMIJ*]", remainder):
                    logical_lines.insert(line_index, remainder)
                continue
            # 后文闭合 token 须足够深度归零才进吞噬：嵌套
            # 缺闭合时进状态会把其后真几何整段吞掉，维持
            # SA 无闭合旧口径披露。
            later_depth = ab_depth
            for later in logical_lines[line_index:]:
                for token in re.finditer(
                        r"%AB(?:D\d+)?\*%",
                        strip_g04_comment(later)):
                    if token.group(0).startswith("%ABD"):
                        try:
                            int(token.group(0)[4:-2])
                        except ValueError:
                            continue
                        later_depth += 1
                    else:
                        later_depth -= 1
                    if later_depth == 0:
                        break
                if later_depth == 0:
                    break
            if later_depth == 0:
                swallow_until = "AB"
                continue
            # 无闭合计数披露（Round SD）：光圈已入表、flash
            # 判 unknown（定义成立），块内几何按旧口径进
            # 板上几何；此前零披露。按最终深度计未闭合块
            # 数，后文开块已计入者防重（见 ab_counted_
            # extra）。同行多开后文少闭合时深度即净未闭合。
            if ab_counted_extra > 0:
                ab_counted_extra -= 1
            else:
                unclosed_aperture_block_count += later_depth
                # 本次失败事件占其一，其余已计数块对应后文
                # 失败事件（含同行多开经拆行重处理者）防重。
                ab_counted_extra = max(0, later_depth - 1)
            ab_depth = 0
            # 未闭合捕获丢弃（Round TO）：模板不注册，
            # flash 维持 unknown；同行已闭合内层模板保留。
            del ab_capture_stack[ab_capture_start:]
            # 无闭合：不进状态，落回下方前缀拆行/旧口径；
            # 已入表条目保留（定义本身成立）。
        if (
            re.match(r"%AM[^*]*\*", line)
            or re.match(r"%T[AFDO](?:\.|\*)", line)
        ) and "*%" in line:
            # 单行 %AM 体内含 "%"（Round SB）：注释图元含
            # 百分号时 RZ [^%]* 门使同行余段整吞（分行
            # 正常）。宏体终结符是 "*%" 对，逐个扫描其
            # 出现位置，首个余段过块首门（或行尾）者为
            # 终结：注释内 "*%" 后为续文（非块首）不误
            # 拆；注释内 "*%" 后恰为块首字样与真终结+
            # 余段不可区分，按终结口径（规范上即终结）。
            # %TF/%TA/%TD/%TO 属性值含 "%" 同法扫描
            # （Round SC）：此前整吞余段，属性值 "*%" 后
            # 续文非块首不误拆、后真终结救回；%TO 与
            # 其余属性同口径，不再走未知前缀泛化。
            # %AM 候选终结经 find_am_terminator 过滤
            # （Round SG）：名段含 "%" 与同行 G04/0 注释
            # 内 "*%" 不作候选，注释后真终结救回余段；
            # 属性行无注释段口径，仍逐个扫描。
            if line.startswith("%AM"):
                ends = []
                pos = find_am_terminator(line)
                while pos >= 0:
                    ends.append(pos)
                    pos = find_am_terminator(line, pos + 2)
            else:
                ends = [m.start() for m in re.finditer(
                    r"\*%", line)]
            for end in ends:
                # 纯 "0" 段救援点（Round TB）：end 指向
                # % 扩展命令 "%"，非真终结 "*%"。
                pure_zero_rescue = (
                    line.startswith("%AM") and line[end] == "%")
                if pure_zero_rescue:
                    remainder = line[end:].strip()
                else:
                    remainder = line[end + 2:].strip()
                if line.startswith("%AM") and re.match(
                        r"(?:ADD\d|LP[CD]\*|FS|MO(?:MM|IN)|SR|T[AFDO](?:\.|\*)|AM|AB(?:D\d|\*)|IR|IP|OF|MI|IN|LN)", remainder):
                    remainder = "%" + remainder
                if not remainder or re.match(
                        r"[%GXYDMIJ*]", remainder):
                    # 开行同行注释链后 % 扩展命令（Round
                    # SL）：%AMFOO*G04 note*0 note*%ADD..
                    # 此前余段救援但未闭合零计数，与注释
                    # 链后分行 % 命令不一致。体段全为注释
                    # 段且余段为 % 扩展命令者计未闭合一；
                    # 含图元段真终结（..0,0*%ADD）不计。
                    # 图元段后注释链同计（Round SM）：此前
                    # %AMFOO*1,1,1,0,0,0*G04 note*0 note*
                    # %ADD../%FS../%SR.. 同行形态未闭合
                    # 零计数，分行图元+注释链+% 命令计一，
                    # 同行与分行不一致。现体段尾随 G04/0
                    # 注释链（图元段在前同）且余段为 %
                    # 扩展命令者计未闭合一，与分行救援
                    # 口径一致；无注释链真终结不计不变。
                    if pure_zero_rescue:
                        # 无 "*%" 分隔的纯 "0" 段后 % 命令
                        # 是未闭合救援（Round TB），计一；
                        # 纯链真终结 *%ADD 豁免不变。
                        unclosed_macro_block_count += 1
                    elif line.startswith("%AM") and re.match(
                            r"%[A-Za-z]{2}", remainder):
                        am_body = re.match(
                            r"%AM[^*]*\*(.*)$", line[:end + 2])
                        if am_body:
                            segments = [
                                part.strip() for part in
                                am_body.group(1).split("*")]
                            if segments and segments[-1] == "%":
                                segments.pop()
                            trailing_chain = bool(segments) and (
                                segments[-1].startswith("G04")
                                or re.match(
                                    r"0(?:[ \t]|$)",
                                    segments[-1]))
                            # 纯 "0" 尾段真终结（Round SN，
                            # SM 交叉验证窄残留）：同行
                            # %AMFOO*..*0*%ADD.. 此前纯
                            # "0" 段被当注释链尾计未闭合
                            # 一，分行等价形态（0*%ADD..
                            # 行）*% 为真终结零计数。纯
                            # "0" 段后 *% 与分行同为终结
                            # 符，不计；"0 note"/G04 尾段
                            # 计一不变。豁免收窄（Round
                            # SO）：此前注释链在前同豁免，
                            # G04 note*0*%ADD 同行零计数、
                            # 分行等价与 0*G04 note*%ADD
                            # 逆序均计一，序不对称。现尾
                            # 随注释链全为纯 "0" 段才豁免，
                            # 链内含 G04/0 note 段计一，
                            # 与分行/逆序一致。
                            trailing_segments = []
                            for segment in reversed(segments):
                                if segment.startswith("G04") \
                                        or re.match(
                                            r"0(?:[ \t]|$)",
                                            segment):
                                    trailing_segments.append(
                                        segment)
                                else:
                                    break
                            pure_zero_chain = bool(
                                trailing_segments) and all(
                                    segment == "0"
                                    for segment
                                    in trailing_segments)
                            if segments and (
                                    (trailing_chain
                                     and not pure_zero_chain)
                                    or (segments[-1] != "0" and
                                        am_comment_chain_residual(
                                            am_body.group(1)) in (
                                                "", "%"))):
                                unclosed_macro_block_count += 1
                    if remainder:
                        logical_lines.insert(line_index, remainder)
                    line = line[:end] if pure_zero_rescue \
                        else line[:end + 2]
                    break
        # 注释链同行 % 扩展命令救援（Round SL）：此前
        # G04 note*0 note*%ADD.. 整行进 G04 分支吞，
        # 0 note*%ADD.. 同吞，% 命令不入表与分行救援
        # 不一致。现注释链余段为 % 扩展命令者插回
        # 逻辑行链式解析，注释段本身不入账。
        if line.startswith("G04") or re.match(
                r"0(?:[ \t]|$)", line):
            chain_residual = am_comment_chain_residual(line)
            if re.match(r"%[A-Za-z]{2}", chain_residual):
                logical_lines.insert(line_index, chain_residual)
                continue
        # 同行尾随无终止符 %FS 拆行（Round UJ，UI
        # 交叉残留）：文件末尾无换行、坐标块后直跟
        # %FSLAX46Y46（无 *% 终止）此前整行进坐标
        # 分支尾随段静默忽略零计数，与分行无终止
        # 符 %FS 计 malformed_format_commands 不
        # 一致。现拆出余段插回逻辑行走 %FS 分支
        # 计数不应用。
        # G04 判定按末段命令（Round UK，UJ 交叉残
        # 留）：此前 group(1) 任一处含 "G04" 即不
        # 拆——坐标段前有注释段（G04 a*0 b*X..D03*
        # %FS）或坐标后注释段（X..D03*G04 note*
        # %FS）尾随 %FS 漏拆零计数、规范形态亦不
        # 应用。%FS 恒在 * 块终结之后为独立命令，
        # 注释内字样（G04 与 %FS 间无 * 分隔）正
        # 则不匹配不拆，口径不变。
        trailing_fs = re.match(
            r"^(.*\*)\s*(%[Ff][Ss][^*%]*\*?%?)$", line)
        if trailing_fs and not line.startswith("%"):
            logical_lines.insert(
                line_index, trailing_fs.group(2))
            line = trailing_fs.group(1)
        prefix = re.match(
            r"(%(?:FS[^*]*|MO(?:MM|IN)|LP[CD]|SR[^*]*"
            r"|ADD\d+[A-Za-z][^*%]*)\*%)(.+)$",
            line,
        )
        if prefix is None:
            prefix = re.match(
                r"(%(?:T[AFDO](?:\.[^%]*)?|AM[^%]*)\*%)"
                r"(\s*[%GXYDMIJ*].*)$",
                line,
            )
        if prefix is None:
            prefix = re.match(
                r"(G04[^*]*\*)(\s*[%GXYDMIJ*].*)$", line)
        if prefix is None:
            # Round SA 未知扩展命令泛化拆行（见上方注释）：
            # 两字母代码、体内无 "%"、余段块首门；%AM 与
            # %TF/%TA/%TD/%TO 排除，走上方扫描拆行。
            prefix = re.match(
                r"(%(?!(?:AM|T[AFDO]))[A-Za-z]{2}[^%]*\*%)"
                r"(\s*[%GXYDMIJ*].*)$",
                line,
            )
        if prefix and prefix.group(2).strip():
            logical_lines.insert(line_index, prefix.group(2).strip())
            line = prefix.group(1)
        if line.startswith("%"):
            if line.startswith("%AM") and line.endswith("*%") \
                    and find_am_terminator(line) == len(line) - 2 \
                    and unclosed_macro_block_count \
                    == am_unclosed_at_line_start:
                # 单行真闭合 %AM 注册宏定义（Round TN）；
                # 本行已计未闭合（注释链救援）者不注册。
                am_match = re.match(r"%AM([^*]*)\*(.*)\*%$", line)
                if am_match and in_region:
                    # region 内单行 %AM 同多行口径（Round
                    # UI）：计数披露、不注册。
                    malformed_region_command_count += 1
                elif am_match:
                    register_macro(
                        am_match.group(1).strip(),
                        am_match.group(2))
            if re.match(r"%[Ff][Ss][^*%]*\*?%?$", line):
                # %FS 格式命令（Round UH）：规范形态
                # %FSLA/%FSTA（首/尾零省略+绝对记法）
                # 按 X/Y 各自整数/小数位生效；增量
                # 记法 %FSLI、任意字母模式、畸形形态
                # 此前照常生效或静默忽略零披露，现逐
                # 条计 malformed_format_commands 不
                # 应用（不猜模式/小数位）。region 内
                # %FS（规范形态亦然）同 %MO 口径按
                # 畸形 region 命令计数不应用，环点维
                # 持原格式且不泄漏 region 后。无终止
                # 符 %FS… 行（Round UI，UH 交叉残
                # 留）此前不进本分支静默忽略，现同
                # 计 malformed 不应用。
                fs_match = re.match(
                    r"%FS([LT])AX(\d)(\d)Y(\d)(\d)\*%$",
                    line)
                if in_region:
                    malformed_region_command_count += 1
                elif fs_match:
                    decimals = (
                        int(fs_match.group(3)),
                        int(fs_match.group(5)),
                        int(fs_match.group(2)),
                        int(fs_match.group(4)),
                        fs_match.group(1) == "T")
                else:
                    malformed_format_command_count += 1
            elif line in ("%MOMM*%", "%MOIN*%"):
                if in_region:
                    # region 内 %MO（Round UG）：单一
                    # 图元中途切换单位使环点混缩放，
                    # 此前照常生效；现按畸形 region
                    # 命令计数、不应用。
                    malformed_region_command_count += 1
                else:
                    units = "mm" if line == "%MOMM*%" \
                        else "inch"
            elif re.match(r"%[Mm][Oo][^*]*\*%$", line):
                # 畸形 %MO 形态（Round UG）：此前静默
                # 忽略、其后光圈孔径/坐标按旧单位判
                # 且零披露；现计数披露、不猜单位。
                # region 内同按畸形 region 命令计。
                if in_region:
                    malformed_region_command_count += 1
                else:
                    malformed_unit_command_count += 1
            elif re.match(r"%LP[CD]\*%$", line):
                if in_region:
                    # region 内 %LP（Round TU）：region 是
                    # 单一图元、极性以 G36 时为准，语句内
                    # 切换此前使 dark 环其后点整段丢弃、
                    # 环集截断仍判面积且极性泄漏 region
                    # 后。现计数披露、不应用、不收尾环。
                    malformed_region_command_count += 1
                else:
                    # 极性切换是图元边界：先收尾当前 stroke，clear 图元
                    # 不与前后 dark 图元合并成同一 stroke。
                    # 块内 stroke 至此完整收尾（Round
                    # TY），展开不再待撤回。
                    pending_stroke_retraction = None
                    flush_stroke()
                    previous = None
                    drawn_previous = None
                    polarity_clear = line[3] == "C"
            elif re.match(r"%[Ll][Pp][^*]*\*%$", line):
                # 畸形 %LP 形态（Round TR）：%LP C*%/
                # %lpc*% 等此前静默忽略、clear 图元按
                # dark 入候选零披露；现计数披露、不猜
                # 极性。规范形态已由上一分支处理。
                malformed_polarity_command_count += 1
            elif line == "%SR*%":
                # 裸 %SR*% 是块结束：格式良好且未被嵌套污染的块在此
                # 入账实例数与 pitch，并把块内 pad 端点/via 点/track
                # 绘制段/dark region 环集按网格展开（Round
                # NP/NQ/NR，超限整块降级只披露、走线抑制保留）；
                # 其余计 malformed、块内图元保持基础集、走线抑制
                # 保留。孤立的结束标记同样计 malformed（不猜它
                # 对应哪个块），但从不抑制走线 MISSING，口径不变。
                # 闭块时未收尾 stroke 候选（Round TY）：
                # 展开后若块外 D01 续画则撤回其实例。
                candidate_section = (
                    current_section if current_points else None)
                candidate_points = tuple(
                    current_points[substroke_start:])
                candidate_region_ids = tuple(
                    current_point_region_ids[substroke_start:])
                candidate_start_index = substroke_start
                flush_at_step_repeat_boundary()
                if step_repeat_open:
                    closing_serial = \
                        step_repeat_serial_stack.pop()
                    (
                        params,
                        tainted,
                        stroke_start,
                        via_start,
                        drawn_start,
                        region_start,
                        clear_primitive_start,
                        clear_open_at_open,
                        geometry_start,
                        polarity_at_open,
                        aperture_at_open,
                        interpolation_at_open,
                        single_quadrant_at_open,
                        region_id_at_open,
                        decimals_at_open,
                        units_at_open,
                        flash_start,
                        draw_start,
                        abandoned_at_open,
                    ) = step_repeat_open.pop()
                    # 块内极性不泄漏（Round TR）：%SR 块
                    # 内 %LPC 未配 %LPD 时此前块后 dark
                    # 图元全被当 clear 吞掉；闭块恢复开
                    # 块时极性（与 %AB 捕获不泄漏同口径）。
                    polarity_clear = polarity_at_open
                    # 块内光圈选择不泄漏（Round TS）：%SR
                    # 内 Dnn 选光圈此前泄漏块后，未重选
                    # 的 flash 按块内光圈判尺寸/bbox；
                    # 闭块恢复开块时选择（嵌套/畸形同一
                    # pop 路径）。块前选择块内可用不变。
                    current_aperture = aperture_at_open
                    # 块内插补/象限 modal 不泄漏（Round
                    # TT）：%SR 内 G02/G03/G74/G75 此前
                    # 泄漏块后，块后 modal 操作被当弧/
                    # 单象限判（反向块内 G01 亦吞块前
                    # G02）；闭块恢复开块时 modal，与
                    # 极性/光圈同 pop 路径。块前 modal
                    # 块内可用不变。
                    interpolation = interpolation_at_open
                    single_quadrant = single_quadrant_at_open
                    # 块内 FS/MO 不泄漏（Round TW）：%SR
                    # 内 %FS 改小数位/%MO 改单位此前泄漏
                    # 块后，块后坐标按块内格式解码（10
                    # 倍/25.4 倍错位）零披露。FS/MO 是
                    # 文件级 modal，与极性/光圈/插补同
                    # pop 路径闭块恢复开块时值；块内定
                    # 义光圈的单位快照（aperture_units）
                    # 不受恢复影响。
                    decimals = decimals_at_open
                    units = units_at_open
                    # 跨出 draw 计数依据（Round TX）：闭
                    # 块后首个 D01 起点在块内，实例段
                    # 缺口按本块实例数判（畸形块不计，
                    # 块级计数已披露）。
                    boundary_close_instances = (
                        params[0] * params[1]
                        if params is not None and not tainted
                        else 0)
                    if params is not None and not tainted:
                        repeats_x, repeats_y, step_i, step_j = params
                        instances = repeats_x * repeats_y
                        step_repeat_instance_count += instances
                        step_repeat_pitches_mm.append((step_i, step_j))
                        # 跨 SR 边界 region 派生对象不展开
                        # （Round TV）：开块时已开或闭块时
                        # 未收尾的 dark region 环集计未展
                        # 开，其环点此前仍经 pad 端点/via
                        # 点/drawn 段三通道复制成幻影实
                        # 例。完全位于块内的 region 派生
                        # 对象照常展开（与环集实例一致）；
                        # 嵌套 G36 放弃的跨界旧 region 归
                        # 属旧 id、块内新 region 不受牵连。
                        crossing_region_ids = {
                            region_id
                            for region_id in (
                                region_id_at_open,
                                current_region_id
                                if region_rings is not None
                                else None,
                            )
                            if region_id is not None
                        }
                        # 块内被放弃 region 同过滤（Round
                        # TW，TV 交叉残留）：块内开启又
                        # 被嵌套 G36 放弃者不在两端 id
                        # 内，其派生对象此前幻影展开。
                        crossing_region_ids |= (
                            abandoned_region_ids
                            - abandoned_at_open)
                        base_endpoints = GerberLayer._stroke_endpoints(
                            [
                                stroke
                                for index, stroke in enumerate(
                                    pad_strokes[stroke_start:],
                                    start=stroke_start)
                                if not crossing_region_ids.intersection(
                                    stroke.region_ids)
                                and index not in
                                crossing_pad_stroke_indices
                            ]
                        )
                        # 展开 via 点同步 region id
                        # （Round TZ，TY 交叉残留）：此前
                        # 展开点只入 via_points 不入
                        # via_point_region_ids，两序列失
                        # 同步——第二 SR 块 via_start 按
                        # via_points 计、region id 切片
                        # 错位截断，块内 via 点整段不展
                        # 开。现基点带 region id 成对展开。
                        if len(via_points) != len(
                                via_point_region_ids):
                            raise RuntimeError(
                                "via point/region id desync")
                        base_via_points = [
                            (point, region_id)
                            for index, (point, region_id) in
                            enumerate(
                                zip(
                                    via_points[via_start:],
                                    via_point_region_ids[
                                        via_start:],
                                ),
                                start=via_start)
                            if region_id
                            not in crossing_region_ids
                            and index not in
                            crossing_via_point_indices
                        ]
                        base_drawn = [
                            seg
                            for index, seg in enumerate(
                                drawn_track_segments[
                                    drawn_start:],
                                start=drawn_start)
                            if seg.region_id
                            not in crossing_region_ids
                            and index not in
                            crossing_drawn_segment_indices
                        ]
                        # 完全位于块内的 dark region 环集才展开
                        # （Round NR）：跨边界入列者（G36 在块外）
                        # 排除并计未展开；闭块时仍未收尾者
                        # （G37 在块外/缺失）未入列，同样计未展开。
                        base_regions = [
                            region
                            for index, region in enumerate(
                                regions[region_start:],
                                start=region_start,
                            )
                            if index
                            not in dark_region_crossing_indices
                        ]
                        crossing_regions = (
                            len(regions) - region_start
                            - len(base_regions)
                        )
                        base_geometry_points = (
                            aperture_geometry_bbox_points[
                                geometry_start:])
                        base_flash_operations = (
                            flash_operations[flash_start:]
                            if _expand_step_repeat_operations
                            else [])
                        base_draw_operations = (
                            [
                                op for index, op in enumerate(
                                    draw_operations[
                                        draw_start:],
                                    start=draw_start)
                                if index not in
                                crossing_draw_operation_indices
                            ]
                            if _expand_step_repeat_operations
                            else [])
                        # 待回填前向宏 flash 实例偏移
                        # （Round UN）：块内 flash 宏未
                        # 定义时无几何角点可复制，现随
                        # 展开记实例偏移，宏首定义后
                        # 解析末回填；降级/畸形块不记
                        # 偏移，与几何角点同口径。
                        base_pending_macro_flashes = [
                            pending for pending in
                            pending_macro_flash_geometry
                            if closing_serial
                            in pending["serials"]]
                        base_objects = (
                            len(base_endpoints)
                            + len(base_via_points)
                            + len(base_drawn)
                            # region 按环点计（Round
                            # UO）：展开成本与内存随环
                            # 点数走，整 region 计 1
                            # 可被大环绕过上限。
                            + sum(
                                len(ring)
                                for region in base_regions
                                for ring in region.rings)
                            + len(base_geometry_points)
                            # %AB 模板内操作按 bounds 角点计
                            # （Round UQ）：模板 bounds 每
                            # flash 实例物化 4 角点、每
                            # draw 实例物化路径点 x4 角点
                            # （弧含采样点），此前每操作
                            # 只计 1——模板内 32 flash x
                            # 256 实例物化 32768 角点、32
                            # 弧 draw 物化逾百万角点绕过
                            # 8192 上限，与主层已定义宏
                            # flash 逐角点计数分裂。现同
                            # 口径按物化角点计，超限整块
                            # 降级披露、模板 bounds 降级
                            # unknown 不猜几何。
                            + 4 * len(base_flash_operations)
                            + sum(
                                4 * (2 + (
                                    len(_arc_bbox_sample_points(
                                        op[0], op[1], op[5],
                                        clockwise=bool(op[6]),
                                        single_quadrant=bool(
                                            op[7])))
                                    if op[4] and op[5] is not None
                                    else 0))
                                for op in base_draw_operations)
                            # 待回填前向宏 flash 按角点计
                            # （Round UP）：首定义后每实例
                            # 回填 4 个 bbox 角点，此前只
                            # 计 1 个 pending 对象，16 flash
                            # x 256 实例回填 16384 角点绕
                            # 过 8192 上限；已定义宏 flash
                            # 的角点本就逐点计入
                            # base_geometry_points，两时序
                            # 同口径。
                            + 4 * len(
                                base_pending_macro_flashes)
                        )
                        via_len_before_expansion = len(via_points)
                        if base_objects and (
                            instances
                            > _STEP_REPEAT_EXPANSION_MAX_INSTANCES
                            or base_objects * instances
                            > _STEP_REPEAT_EXPANSION_MAX_ENDPOINTS
                        ):
                            step_repeat_expansion_downgraded_block_count += 1
                            step_repeat_track_suppression_required = True
                        else:
                            # 空块无可展开对象时不进网格循环：超大
                            # 重复数（未超 int 上限）否则空转死循环
                            # 中断整批（Round RH）；实例/pitch 入账
                            # 与未展开披露口径不变。
                            for repeat_x in range(
                                repeats_x if base_objects else 0
                            ):
                                for repeat_y in range(repeats_y):
                                    if repeat_x == 0 and repeat_y == 0:
                                        continue
                                    offset_x = repeat_x * step_i
                                    offset_y = repeat_y * step_j
                                    # 有限基点/步距展开仍可溢出 inf
                                    # （1e308+1e308，或偏移本身
                                    # 2*1e308，Round RH/RI）：非有限
                                    # 展开端点/via 点整点、drawn 段
                                    # 整段、region 整环不记录，不猜
                                    # 坐标（同 RF/RG 口径），计数随
                                    # 实际入账数。
                                    step_repeat_expanded_endpoints.extend(
                                        point
                                        for point in (
                                            (
                                                base[0] + offset_x,
                                                base[1] + offset_y,
                                            )
                                            for base in base_endpoints
                                        )
                                        if math.isfinite(point[0])
                                        and math.isfinite(point[1])
                                    )
                                    # 宏/%AB flash 展开角点同平移
                                    # （Round TO），非有限整点丢弃。
                                    aperture_geometry_bbox_points.extend(
                                        point
                                        for point in (
                                            (
                                                base[0] + offset_x,
                                                base[1] + offset_y,
                                            )
                                            for base
                                            in base_geometry_points
                                        )
                                        if math.isfinite(point[0])
                                        and math.isfinite(point[1])
                                    )
                                    for pending in \
                                            base_pending_macro_flashes:
                                        pending["offsets"].append(
                                            (offset_x, offset_y))
                                    expanded_via = [
                                        (
                                            (base[0] + offset_x,
                                             base[1] + offset_y),
                                            region_id,
                                        )
                                        for base, region_id
                                        in base_via_points
                                        if math.isfinite(
                                            base[0] + offset_x)
                                        and math.isfinite(
                                            base[1] + offset_y)
                                    ]
                                    via_points.extend(
                                        point for point, _rid
                                        in expanded_via)
                                    via_point_region_ids.extend(
                                        region_id
                                        for _point, region_id
                                        in expanded_via)
                                    step_repeat_expanded_via_point_count += (
                                        len(expanded_via)
                                    )
                                    expanded_drawn = [
                                        DrawnTrackSegment(
                                            start=(
                                                seg.start[0] + offset_x,
                                                seg.start[1] + offset_y,
                                            ),
                                            end=(
                                                seg.end[0] + offset_x,
                                                seg.end[1] + offset_y,
                                            ),
                                            aperture=seg.aperture,
                                            arc=seg.arc,
                                            region=seg.region,
                                            center_offset=(
                                                seg.center_offset
                                            ),
                                            clockwise=seg.clockwise,
                                            single_quadrant=(
                                                seg.single_quadrant
                                            ),
                                            region_id=seg.region_id,
                                        )
                                        for seg in base_drawn
                                        # 任一端点展开溢出 inf/nan
                                        # 时整段不记录（Round RI）：
                                        # inf 段否则进 track 匹配、
                                        # EXTRA finding 与 bbox。
                                        # center_offset 为相对圆心、
                                        # 不随平移溢出，原样保留。
                                        if math.isfinite(
                                            seg.start[0] + offset_x
                                        )
                                        and math.isfinite(
                                            seg.start[1] + offset_y
                                        )
                                        and math.isfinite(
                                            seg.end[0] + offset_x
                                        )
                                        and math.isfinite(
                                            seg.end[1] + offset_y
                                        )
                                    ]
                                    drawn_track_segments.extend(
                                        expanded_drawn
                                    )
                                    step_repeat_expanded_track_segment_count += len(
                                        expanded_drawn
                                    )
                                    # region 环集平移复制（Round
                                    # NR）：环点加偏移，弧边 I/J
                                    # 为相对圆心、原样保留，面积/
                                    # 周长不变、质心精确平移；
                                    # arc/unclosed 标记保留，复制
                                    # 后仍按既有降级口径披露。任一
                                    # 环点展开溢出 inf/nan 时整
                                    # region 不记录（Round RI）：
                                    # inf 环否则进 pour 匹配与
                                    # region 计数；不保留残环
                                    # 猜几何。region_count 与展开
                                    # 计数随实际入账数。
                                    expanded_regions = [
                                        GerberRegion(
                                            rings=tuple(
                                                tuple(
                                                    (
                                                        point[0]
                                                        + offset_x,
                                                        point[1]
                                                        + offset_y,
                                                    )
                                                    for point in ring
                                                )
                                                for ring in region.rings
                                            ),
                                            section=region.section,
                                            arc=region.arc,
                                            arc_edges=(
                                                region.arc_edges
                                            ),
                                            unclosed=region.unclosed,
                                        )
                                        for region in base_regions
                                        if all(
                                            math.isfinite(
                                                point[0] + offset_x
                                            )
                                            and math.isfinite(
                                                point[1] + offset_y
                                            )
                                            for ring in region.rings
                                            for point in ring
                                        )
                                    ]
                                    regions.extend(expanded_regions)
                                    region_count += len(
                                        expanded_regions
                                    )
                                    step_repeat_expanded_region_count += len(
                                        expanded_regions
                                    )
                                    # %AB 模板体操作展开（Round
                                    # TW）：flash 中心/draw 段
                                    # 按实例平移复制，模板
                                    # bounds 由此含全部实例
                                    # 几何（此前多实例整块降
                                    # 级 unknown）。非有限整
                                    # 操作不记录，同端点口径。
                                    flash_operations.extend(
                                        (
                                            (point[0] + offset_x,
                                             point[1] + offset_y),
                                            op_code, clear,
                                        )
                                        for point, op_code, clear
                                        in base_flash_operations
                                        if math.isfinite(
                                            point[0] + offset_x)
                                        and math.isfinite(
                                            point[1] + offset_y)
                                    )
                                    draw_operations.extend(
                                        (
                                            (start[0] + offset_x,
                                             start[1] + offset_y),
                                            (end[0] + offset_x,
                                             end[1] + offset_y),
                                            op_code, clear, arc,
                                            center_offset, clockwise,
                                            single_quadrant_op,
                                        )
                                        for (start, end, op_code,
                                             clear, arc,
                                             center_offset, clockwise,
                                             single_quadrant_op)
                                        in base_draw_operations
                                        if math.isfinite(
                                            start[0] + offset_x)
                                        and math.isfinite(
                                            start[1] + offset_y)
                                        and math.isfinite(
                                            end[0] + offset_x)
                                        and math.isfinite(
                                            end[1] + offset_y)
                                    )
                            if instances > 1 and candidate_points:
                                # 待撤回登记（Round TY）：闭
                                # 块时未收尾的块内 pad/via
                                # stroke 已随块展开；块外首
                                # 操作若 D01 续画，撤回其幻
                                # 影实例（record_point 处）。
                                # 跨入/跨 region/outline 者
                                # 本未展开，不登记。
                                cand_endpoints: list[Point] = []
                                cand_via: list[Point] = []
                                if candidate_section == "pad" \
                                        and pad_strokes:
                                    cand_stroke = pad_strokes[-1]
                                    if (len(pad_strokes) - 1
                                            >= stroke_start
                                            and len(pad_strokes) - 1
                                            not in
                                            crossing_pad_stroke_indices
                                            and not
                                            crossing_region_ids
                                            .intersection(
                                                cand_stroke
                                                .region_ids)):
                                        # 只撤末子段端点：
                                        # 批次首端点属完整
                                        # 前子段时展开保留。
                                        endpoint_indices = (
                                            [0] if cand_stroke.n == 1
                                            else [0,
                                                  cand_stroke.n - 1])
                                        cand_endpoints = [
                                            cand_stroke.point(i)
                                            for i in endpoint_indices
                                            if i >=
                                            candidate_start_index
                                            and not GerberLayer
                                            ._is_outline_stroke(
                                                cand_stroke)]
                                elif candidate_section == "via":
                                    cand_start = (
                                        via_len_before_expansion
                                        - len(candidate_points))
                                    cand_via = [
                                        point
                                        for offset, (
                                            point, region_id)
                                        in enumerate(zip(
                                            candidate_points,
                                            candidate_region_ids))
                                        if region_id not in
                                        crossing_region_ids
                                        and cand_start + offset
                                        not in
                                        crossing_via_point_indices
                                    ]
                                offsets = [
                                    (rx * step_i, ry * step_j)
                                    for rx in range(repeats_x)
                                    for ry in range(repeats_y)
                                    if rx or ry]
                                expanded_cand_endpoints = [
                                    (point[0] + ox,
                                     point[1] + oy)
                                    for point in cand_endpoints
                                    for ox, oy in offsets
                                    if math.isfinite(
                                        point[0] + ox)
                                    and math.isfinite(
                                        point[1] + oy)]
                                expanded_cand_via = [
                                    (point[0] + ox,
                                     point[1] + oy)
                                    for point in cand_via
                                    for ox, oy in offsets
                                    if math.isfinite(
                                        point[0] + ox)
                                    and math.isfinite(
                                        point[1] + oy)]
                                if expanded_cand_endpoints \
                                        or expanded_cand_via:
                                    pending_stroke_retraction = {
                                        "endpoints":
                                            expanded_cand_endpoints,
                                        "via_points":
                                            expanded_cand_via,
                                        "via_floor":
                                            via_len_before_expansion,
                                    }
                            if instances > 1:
                                # 未展开披露（Round NR）：跨边界
                                # region 与 clear 图元在已展开块
                                # 内只计基础数，实例缺口动态
                                # 计数；单实例块基础集即全集、
                                # 不计。降级/畸形块由块级计数
                                # 披露，不在此重复计。
                                step_repeat_unexpanded_region_count += (
                                    crossing_regions
                                    + (
                                        1
                                        if region_rings is not None
                                        else 0
                                    )
                                )
                                step_repeat_unexpanded_clear_primitive_count += (
                                    clear_primitive_count
                                    - clear_primitive_start
                                    + (
                                        1
                                        if clear_open_at_open
                                        else 0
                                    )
                                )
                                # 跨界 draw 段未展开计数
                                # （Round TX）：块内跨入段
                                # 基础段已记录、实例缺口
                                # 逐段披露。
                                step_repeat_unexpanded_draw_count += sum(
                                    1 for index in
                                    crossing_draw_operation_indices
                                    if draw_start <= index
                                    < len(draw_operations))
                    else:
                        step_repeat_malformed_block_count += 1
                        step_repeat_track_suppression_required = True
                else:
                    step_repeat_malformed_block_count += 1
            elif line.startswith("%SR"):
                # 带参数的 %SRX..Y..I..J..*% 开启一个 step-repeat 块。
                # 嵌套开启（栈非空）使内外层一并降级 malformed。
                flush_at_step_repeat_boundary()
                step_repeat_block_count += 1
                if region_rings is not None:
                    # 开块时 dark region 未收尾（G36 在块外）：
                    # 该 region 跨边界，入列时标记不得展开。
                    dark_region_crossing_pending = True
                nested = bool(step_repeat_open)
                if nested:
                    step_repeat_open = [
                        (
                            params, True, stroke_start, via_start,
                            drawn_start, region_start,
                            clear_primitive_start, clear_open_at_open,
                            geometry_start, polarity_at_open,
                            aperture_at_open,
                            interpolation_at_open,
                            single_quadrant_at_open,
                            region_id_at_open,
                            decimals_at_open,
                            units_at_open,
                            flash_start,
                            draw_start,
                            abandoned_at_open,
                        )
                        for (
                            params,
                            _,
                            stroke_start,
                            via_start,
                            drawn_start,
                            region_start,
                            clear_primitive_start,
                            clear_open_at_open,
                            geometry_start,
                            polarity_at_open,
                            aperture_at_open,
                            interpolation_at_open,
                            single_quadrant_at_open,
                            region_id_at_open,
                            decimals_at_open,
                            units_at_open,
                            flash_start,
                            draw_start,
                            abandoned_at_open,
                        ) in step_repeat_open
                    ]
                step_repeat_next_serial += 1
                step_repeat_serial_stack.append(
                    step_repeat_next_serial)
                step_repeat_open.append(
                    (
                        _parse_step_repeat_params(line, decimals, units),
                        nested,
                        len(pad_strokes),
                        len(via_points),
                        len(drawn_track_segments),
                        len(regions),
                        clear_primitive_count,
                        clear_region_rings is not None,
                        len(aperture_geometry_bbox_points),
                        polarity_clear,
                        current_aperture,
                        interpolation,
                        single_quadrant,
                        current_region_id
                        if region_rings is not None else None,
                        decimals,
                        units,
                        len(flash_operations),
                        len(draw_operations),
                        frozenset(abandoned_region_ids),
                    )
                )
            elif _deprecated_command_unapplied(line):
                # 弃用扩展命令非恒等语义不应用、逐条计数
                # 披露（Round SB，见字段注释）；恒等形态与
                # %IN/%LN 命名落入下方无状态口径不计数。
                unapplied_deprecated_command_count += 1
            else:
                # ADD 入表泛化（Round SA）：此前只有纯字母形状
                # +逗号参数入表，宏无参/宏名含数字符号/标准
                # 形状无参皆不入表，下游与真未定义同判
                # undefined_aperture（已定义却报未定义，口径
                # 不实；纯字母宏名又判 unknown_aperture_shape，
                # 同物异判）。现形状/宏名（字母起，续字母数字
                # _.-）后参数可缺省，一律入表：宏/O/P 判
                # unknown_aperture_shape，C/R 无参判
                # unparsable_aperture_params，真未定义仍
                # undefined_aperture。无形状 %ADD10*% 不入表。
                m = re.match(
                    r"%ADD(\d+)([A-Za-z][A-Za-z0-9_.\-]*)"
                    r"(?:\s*,\s*(.*?))?\*%$",
                    line,
                )
                if m and in_region:
                    # region 内 %ADD（Round UI）：region
                    # 语句只许轮廓命令，定义此前照常入
                    # 表泄漏 region 后（其后 flash 按区
                    # 域内定义判尺寸）零披露；现计畸形
                    # region 命令、不入表，与 region 内
                    # %MO/%FS/%LP 同口径。
                    malformed_region_command_count += 1
                elif m:
                    try:
                        code = int(m.group(1))
                        apertures[code] = {
                            "shape": m.group(2),
                            "raw": m.group(3) or "",
                        }
                        aperture_definition_counts[code] = (
                            aperture_definition_counts.get(
                                code, 0) + 1)
                        # 定义时单位随编号入表（Round RW）；同号
                        # 重定义覆盖旧单位，与 apertures 同步。
                        aperture_units[code] = units
                        # 宏体快照（Round TN）：引用已定义宏
                        # 才快照；重定义为非宏/未定义宏清除
                        # 旧快照，不留陈旧几何。
                        macro_body = macro_definitions.get(
                            m.group(2))
                        if macro_body is not None:
                            aperture_macro_bodies[code] = macro_body
                        else:
                            aperture_macro_bodies.pop(code, None)
                        # 快照等待者索引维护（Round UN）：
                        # 重定义先摘旧等待，非标准形状
                        # 且宏未定义者登记等待首定义。
                        waiting_shape = \
                            macro_snapshot_waiting_shape.pop(
                                code, None)
                        if waiting_shape is not None:
                            macro_snapshot_waiters.get(
                                waiting_shape, set()).discard(
                                    code)
                        if macro_body is None and \
                                m.group(2) not in (
                                    "R", "C", "O", "P", "AB"):
                            macro_snapshot_waiters.setdefault(
                                m.group(2), set()).add(code)
                            macro_snapshot_waiting_shape[
                                code] = m.group(2)
                        # %ADD 重定义清除 %AB 模板与 bounds
                        # 缓存（Round TO），不留陈旧几何。
                        # 缓存全清（Round UA）：%AB 模板引
                        # 用父层光圈时引用方 bounds 随被
                        # 引用定义变化，此前只失效自身编
                        # 号——flash 模板、重定义被引用光
                        # 圈、再 flash 仍按旧尺寸判 bbox。
                        aperture_block_bodies.pop(code, None)
                        aperture_block_contexts.pop(code, None)
                        aperture_block_macro_definitions.pop(
                            code, None)
                        aperture_bounds_cache.clear()
                        raw_params = m.group(3) or ""
                        # 只剥尾部空段（Round TR，TQ 交叉
                        # 残留）：尾部 X 不计参数，中间空
                        # 段是占位参数照计 extra。
                        param_parts = re.split(
                            r"[Xx]", raw_params)
                        while param_parts and not \
                                param_parts[-1].strip():
                            param_parts.pop()
                        param_count = len(param_parts)
                        if macro_body is not None:
                            referenced = [
                                int(index) for index in re.findall(
                                    r"\$(\d+)", macro_body)]
                            extra_aperture_parameter_count += max(
                                0, param_count - max(
                                    referenced, default=0))
                        elif m.group(2) == "R":
                            extra_aperture_parameter_count += max(
                                0, param_count - 3)
                        elif m.group(2) == "C":
                            extra_aperture_parameter_count += max(
                                0, param_count - 2)
                        elif m.group(2) == "O":
                            extra_aperture_parameter_count += max(
                                0, param_count - 3)
                        elif m.group(2) == "P":
                            extra_aperture_parameter_count += max(
                                0, param_count - 4)
                    except ValueError:
                        # 超长光圈编号 int() 抛 ValueError（Round RG）：
                        # 跳过该定义（后续 undefined_aperture 降级），
                        # 不中断整批解析。
                        pass
            continue

        if line.startswith("G04"):
            comment = line[3:].strip().strip("*").strip()
            layer_match = re.match(r"^Layer\s*:\s*(.+)$", comment, re.IGNORECASE)
            if layer_match:
                layer_name = layer_match.group(1).strip()
            new_section = _section_after_comment(comment, current_section)
            if new_section != current_section:
                # 区段切换断开跨 SR draw 恢复（Round
                # TX）：边界点属旧区段，不跨区段连段。
                boundary_point = None
                boundary_close_instances = 0
                pending_stroke_retraction = None
                flush_stroke()
                if current_section == "pad":
                    has_pad_section = True
                if current_section == "via":
                    has_via_section = True
                current_section = new_section
                previous = None
                drawn_previous = None
                if current_section == "track":
                    has_track_section = True
            continue

        if re.search(r"\bG0?36\b", line):
            # Region 计数并捕获环集做面积对账（Round NI）；clear
            # region 本身按 1 个 clear 图元计，其边界 D01 不再逐段
            # 重复计数，且不入浇铜环集（挖空非浇铜）。
            if in_region:
                # 嵌套 G36（Round TU）：此前静默放弃未
                # 收尾环集（整块 region 铜皮消失零披
                # 露）。现计数披露，旧环集按 unclosed
                # 入列降级（与 EOF 未收尾同口径），
                # 再开新 region。
                malformed_region_command_count += 1
                if current_region_id is not None:
                    abandoned_region_ids.add(current_region_id)
                if region_rings is not None:
                    regions.append(GerberRegion(
                        rings=tuple(
                            tuple(ring)
                            for ring in region_rings if ring),
                        section=region_section,
                        arc=region_arc,
                        arc_edges=tuple(region_arc_edges),
                        unclosed=True))
                    if dark_region_crossing_pending \
                            or step_repeat_open:
                        # SR 块内被放弃的 dark region 环
                        # 集不展开（Round TW）：unclosed
                        # 环此前随块复制成幻影实例，与
                        # 派生对象过滤同口径计未展开。
                        dark_region_crossing_indices.add(
                            len(regions) - 1)
                if clear_region_rings is not None:
                    clear_regions.append(GerberRegion(
                        rings=tuple(
                            tuple(ring)
                            for ring in clear_region_rings
                            if ring),
                        section=clear_region_section,
                        arc=clear_region_arc,
                        arc_edges=tuple(
                            clear_region_arc_edges),
                        unclosed=True))
            region_count += 1
            in_region = True
            region_seq += 1
            current_region_id = region_seq
            # 新 G36 放弃此前未收尾环集（既有口径）：跨边界
            # pending 随之清除，新 region 按自身位置判展开。
            dark_region_crossing_pending = False
            if polarity_clear:
                clear_primitive_count += 1
                clear_region_count += 1
                region_rings = None
                clear_region_rings = []
                clear_region_section = current_section
                clear_region_arc = False
                clear_region_arc_edges = []
            else:
                region_rings = []
                region_section = current_section
                region_arc = False
                region_arc_edges = []
                clear_region_rings = None
        elif re.search(r"\bG0?37\b", line):
            if not in_region:
                # 孤立 G37（Round TU）：无对应 G36，
                # 此前静默无披露。计数、不猜配对。
                malformed_region_command_count += 1
            in_region = False
            current_region_id = None
            if region_rings is not None:
                regions.append(
                    GerberRegion(
                        rings=tuple(
                            tuple(ring) for ring in region_rings if ring
                        ),
                        section=region_section,
                        arc=region_arc,
                        arc_edges=tuple(region_arc_edges),
                    )
                )
                if dark_region_crossing_pending:
                    dark_region_crossing_indices.add(len(regions) - 1)
                    dark_region_crossing_pending = False
                region_rings = None
                region_arc_edges = []
            if clear_region_rings is not None:
                clear_regions.append(
                    GerberRegion(
                        rings=tuple(
                            tuple(ring)
                            for ring in clear_region_rings
                            if ring
                        ),
                        section=clear_region_section,
                        arc=clear_region_arc,
                        arc_edges=tuple(clear_region_arc_edges),
                    )
                )
                clear_region_rings = None
                clear_region_arc_edges = []
        elif (
            polarity_clear
            and not in_region
            and re.search(r"[XY][+-]?[\d.]", line)
            and not re.search(r"\bD02\b", line, re.IGNORECASE)
        ):
            # clear 图元按带坐标的 D01/D03 操作行计（D02 移动不算图元，
            # 省略 D 码的 modal 操作行同样计）。
            clear_primitive_count += 1

        if re.search(r"\bD02\b", line, re.IGNORECASE):
            previous = None

        for match in re.finditer(r"D(\d+)", line):
            try:
                value = int(match.group(1))
            except ValueError:
                # 超长 D 码编号 int() 抛 ValueError（int 字符串
                # 转换上限，Round RJ）：仿钻孔超长工具选用
                # （Round RG）置 None 走 missing_aperture 既有
                # 降级，不保留旧光圈误归因、不中断整批解析。
                if current_section == "pad" and current_points:
                    flush_stroke()
                current_aperture = None
                break
            if value >= 4:
                if in_region:
                    # region 内 Dnn 光圈选择（Round TU）：
                    # region 语句内不许选光圈，此前照常
                    # 生效并泄漏 region 后 flash 判尺寸。
                    # 现计数披露、不应用选择。
                    malformed_region_command_count += 1
                    break
                if current_section == "pad" and current_points and current_aperture != value:
                    flush_stroke()
                current_aperture = value
                break

        # 插补模式 modal 更新（G01/G02/G03，含 G1/G2/G3 简写）；
        # G36/G37/G54/G74/G75 等不影响插补模式。象限模式 modal
        # 更新（G74/G75，Round NM）：同行出现时对本行弧边生效，
        # 一行多码时以最后出现者为准。
        for g_match in re.finditer(r"(?<![A-Z])G0?([123])(?!\d)", line):
            interpolation = int(g_match.group(1))
        for g_match in re.finditer(r"(?<![A-Z])G0?(74|75)(?!\d)", line):
            single_quadrant = g_match.group(1) == "74"
        # 弧线圆心偏移 I/J：两者都显式给出才采样，缺一即退回弦
        # 近似，不按 0 猜测（Round NE 边界口径）。
        # 坐标/IJ 按本行当前单位缩放进 mm 几何（Round RV）：
        # 此前 units 只记录、坐标/IJ 原始值进几何，英制几何
        # 小 25.4 倍且与已缩放 aperture/SR 步距混口径（SR
        # 展开点为未缩放基点+已缩放步距的混合值）；SR 基点
        # 即块内坐标，随坐标一并缩放，无单独残留。modal
        # last_x/last_y 存 mm，单位中途切换亦自洽。
        unit_scale = 25.4 if units == "inch" else 1.0
        ij_values: dict[str, float] = {}
        for ij_match in re.finditer(
            r"([IJ])\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)"
            r"(?:[eE][+-]?\d*)?)", line
        ):
            ij_decoded = _decode_formatted(
                ij_match.group(2), decimals,
                ij_match.group(1), unit_scale)
            if ij_decoded is not None:
                ij_values[ij_match.group(1)] = ij_decoded
        operation_match = re.search(
            r"D0?([123])(?!\d)", line, re.IGNORECASE
        )
        operation = int(operation_match.group(1)) if operation_match else None
        arc_start = previous
        recorded_points: list[Point] = []

        coordinate_x: float | None = None
        coordinate_y: float | None = None

        def record_point(point: Point) -> None:
            nonlocal previous, drawn_previous, region_arc
            nonlocal clear_region_arc, expanded_aperture_flash_count
            nonlocal malformed_region_command_count
            nonlocal boundary_point, boundary_close_instances
            nonlocal step_repeat_unexpanded_draw_count
            nonlocal crossing_stroke_pending
            nonlocal pending_stroke_retraction
            nonlocal step_repeat_expanded_via_point_count
            nonlocal substroke_start, crossing_substroke_ranges
            recorded_points.append(point)
            # 跨 SR 边界 draw（Round TX）：边界后首个
            # 操作是 D01/modal 且块内无起点时，段起点
            # 为边界另一侧 modal 点——恢复 previous/
            # drawn_previous 使基础段照常记录，下标
            # 标记不展开；闭块后跨出者按闭块实例数
            # 立即计数。region/clear/D02/D03 首操作
            # 不恢复（环集/挖空/新起点口径不变）。
            crossing_draw = False
            if boundary_point is not None:
                if operation in (None, 1) \
                        and previous is None \
                        and not in_region \
                        and not polarity_clear:
                    previous = boundary_point
                    if current_section == "track":
                        drawn_previous = boundary_point
                    crossing_draw = True
                    if boundary_close_instances > 1:
                        step_repeat_unexpanded_draw_count += 1
                    if current_section in ("pad", "via"):
                        # 跨界 stroke 本体标记（Round
                        # TY）：flush 时记下标，闭块展
                        # 开过滤其端点/via 点。
                        crossing_stroke_pending = True
                    if pending_stroke_retraction is not None:
                        # 块内 stroke 跨出续画（Round
                        # TY）：撤回闭块时已展开的该
                        # stroke 端点/via 点幻影实例；
                        # 基础点与未展开计数不变。
                        for value in pending_stroke_retraction[
                                "endpoints"]:
                            if value in \
                                    step_repeat_expanded_endpoints:
                                step_repeat_expanded_endpoints.remove(
                                    value)
                        via_floor = pending_stroke_retraction[
                            "via_floor"]
                        for value in pending_stroke_retraction[
                                "via_points"]:
                            for index in range(
                                    len(via_points) - 1,
                                    via_floor - 1, -1):
                                if via_points[index] == value:
                                    del via_points[index]
                                    # region id 序列同步删
                                    # （Round TZ）：两序列
                                    # 恒等长，后续 SR 块
                                    # via_start 切片不错位。
                                    if index < len(
                                            via_point_region_ids):
                                        del via_point_region_ids[
                                            index]
                                    step_repeat_expanded_via_point_count -= 1
                                    break
                        pending_stroke_retraction = None
                else:
                    # 边界后首操作非续画：块内 stroke
                    # 已完整收尾，展开站得住。
                    pending_stroke_retraction = None
                boundary_point = None
                boundary_close_instances = 0
            if operation == 3 and in_region:
                # region 内 D03 flash（Round TV）：region
                # 语句只许 D01/D02 轮廓，D03 此前照常
                # 入 flash 对账（幻影焊盘可假绿）且环
                # 点 stroke 端点同入候选。现与 region
                # 内 LP/Dnn 同口径计数披露、不入账；
                # modal 当前点照常更新。
                malformed_region_command_count += 1
                previous = point
                drawn_previous = (
                    point if current_section == "track"
                    else None)
                return
            # 操作钉住（Round TO）：%AB 模板展开逐 flash/
            # draw 取光圈 bounds，不依赖区段归类；region
            # 边由环集单独展开，不重复记 draw。
            if operation == 3:
                if current_aperture is not None and \
                        current_aperture not in apertures:
                    aperture_used_before_definition.add(
                        current_aperture)
                flash_operations.append(
                    (point, current_aperture, polarity_clear))
                if not polarity_clear and current_aperture is not None:
                    aperture = apertures.get(current_aperture, {})
                    # 宏后定义同入展开门（Round UA）：
                    # %ADD 引用未定义宏无快照、其后
                    # %AM 定义时展开函数本可回退宏表，
                    # 此前门只认快照整段跳过 bbox。
                    if aperture.get("shape") in ("AB", "O", "P") or \
                            current_aperture in aperture_macro_bodies \
                            or aperture.get("shape") \
                            in macro_definitions:
                        if current_aperture not in \
                                aperture_bounds_cache:
                            aperture_bounds_cache[
                                current_aperture] = \
                                _expanded_aperture_bounds_mm(
                                    apertures, aperture_units,
                                    aperture_macro_bodies,
                                    aperture_block_bodies,
                                    aperture_block_contexts,
                                    aperture_block_macro_definitions,
                                    macro_definitions,
                                    current_aperture, units)
                        bounds = aperture_bounds_cache[
                            current_aperture]
                        if bounds is not None:
                            expanded_aperture_flash_count += 1
                            aperture_geometry_bbox_points.extend(
                                (point[0] + dx, point[1] + dy)
                                for dx in (bounds[0], bounds[2])
                                for dy in (bounds[1], bounds[3]))
                    elif aperture.get("shape") and \
                            aperture.get("shape") not in (
                                "R", "C", "O", "P", "AB") \
                            and aperture.get("shape") \
                            not in macro_definitions:
                        # 前向宏 flash 待回填（Round
                        # UN）：形状非标准/块且宏未定
                        # 义、无快照者登记，首定义后
                        # 解析末回填几何角点。宏已定
                        # 义但 bounds 不可判形态显式
                        # 排除（Round UO，UN 交叉残
                        # 留）：此类永不回填，登记只
                        # 留死条目；维持 unknown 降级
                        # 与首定义快照口径。
                        pending_flash = {
                            "point": point,
                            "shape": aperture.get("shape"),
                            "raw": str(
                                aperture.get("raw", "")),
                            "units": aperture_units.get(
                                current_aperture, units),
                            "serials": tuple(
                                step_repeat_serial_stack),
                            "offsets": [],
                            "body": None,
                        }
                        pending_macro_flash_geometry.append(
                            pending_flash)
                        pending_macro_flash_by_shape.setdefault(
                            pending_flash["shape"],
                            []).append(pending_flash)
            elif operation in (None, 1) and previous is not None \
                    and not in_region:
                if current_aperture is not None and \
                        current_aperture not in apertures:
                    aperture_used_before_definition.add(
                        current_aperture)
                draw_operations.append((
                    previous, point, current_aperture,
                    polarity_clear, interpolation in (2, 3),
                    (ij_values["I"], ij_values["J"])
                    if interpolation in (2, 3)
                    and "I" in ij_values and "J" in ij_values
                    else None,
                    interpolation == 2
                    if interpolation in (2, 3) else None,
                    single_quadrant
                    if interpolation in (2, 3) else None,
                ))
            if in_region and clear_region_rings is not None:
                # clear region 环集捕获（Round NN）：与 dark 分开，
                # 环/弧边口径同 dark，供精确面积/质心披露。
                if interpolation in (2, 3) and operation in (None, 1):
                    clear_region_arc = True
                if operation == 2 or not clear_region_rings:
                    clear_region_rings.append([point])
                elif operation in (None, 1):
                    if interpolation in (2, 3):
                        clear_region_arc_edges.append(
                            (
                                len(clear_region_rings) - 1,
                                len(clear_region_rings[-1]) - 1,
                                (ij_values["I"], ij_values["J"])
                                if "I" in ij_values
                                and "J" in ij_values
                                else None,
                                interpolation == 2,
                                single_quadrant,
                            )
                        )
                    clear_region_rings[-1].append(point)
            if polarity_clear:
                # clear 图元是挖空而非铜：不进 pad 候选/via/track，
                # 也不与后续 dark 点连段；坐标状态（last_x/last_y）
                # 仍由调用方更新，modal 继承不受影响。
                previous = None
                drawn_previous = None
                return
            if in_region and region_rings is not None:
                # region 环集捕获（Round NI）：D02 起新环，D01/modal
                # 续点，D03 不成环边；弧插补标记整 region 不可判。
                if interpolation in (2, 3) and operation in (None, 1):
                    region_arc = True
                if operation == 2 or not region_rings:
                    region_rings.append([point])
                elif operation in (None, 1):
                    if interpolation in (2, 3):
                        # 弧边钉住（Round NK）：边序号为当前环
                        # 相邻点对序号；缺 I/J 任一记 None 降级，
                        # 不按 0 猜圆心。
                        region_arc_edges.append(
                            (
                                len(region_rings) - 1,
                                len(region_rings[-1]) - 1,
                                (ij_values["I"], ij_values["J"])
                                if "I" in ij_values
                                and "J" in ij_values
                                else None,
                                interpolation == 2,
                                single_quadrant,
                            )
                        )
                    region_rings[-1].append(point)
            if previous is not None and current_section == "track":
                track_segments.append((previous, point))
            if current_section == "track":
                # 绘制段（Round NH）：只有 D01/modal 操作成段；
                # D02 跳转与 D03 flash 只更新当前点，不成段——
                # legacy track_segments 的 D02 幻影段不进对账。
                nonlocal step_repeat_track_continuation_watch
                nonlocal step_repeat_track_suppression_required
                if step_repeat_track_continuation_watch:
                    # SR 边界后首个 track 操作（Round NQ）：D02/D03
                    # 给出块内起点，展开可证明；D01/modal 续画的
                    # 起点在块外、该腿未记录，抑制保留。
                    if operation not in (2, 3):
                        step_repeat_track_suppression_required = True
                    step_repeat_track_continuation_watch = False
                if operation in (2, 3):
                    drawn_previous = point
                else:
                    if drawn_previous is not None:
                        is_arc = interpolation in (2, 3)
                        drawn_track_segments.append(
                            DrawnTrackSegment(
                                start=drawn_previous,
                                end=point,
                                aperture=current_aperture,
                                arc=is_arc,
                                region=in_region,
                                center_offset=(
                                    (ij_values["I"], ij_values["J"])
                                    if is_arc
                                    and "I" in ij_values
                                    and "J" in ij_values
                                    else None
                                ),
                                clockwise=(
                                    interpolation == 2 if is_arc else None
                                ),
                                single_quadrant=(
                                    single_quadrant if is_arc else None
                                ),
                                region_id=(
                                    current_region_id
                                    if in_region else None
                                ),
                            )
                        )
                    drawn_previous = point
            else:
                drawn_previous = None
            if crossing_draw and step_repeat_open:
                # 块内跨入段：下标标记，闭块展开时过
                # 滤并按实例数计数（Round TX）。
                if draw_operations:
                    crossing_draw_operation_indices.add(
                        len(draw_operations) - 1)
                if drawn_track_segments:
                    crossing_drawn_segment_indices.add(
                        len(drawn_track_segments) - 1)
            previous = point
            if operation == 2:
                # D02 开新子段（Round TY）：前子段跨界
                # 范围定版，新子段完整性独立判。
                if crossing_stroke_pending:
                    crossing_substroke_ranges.append(
                        (substroke_start, len(current_points)))
                    crossing_stroke_pending = False
                substroke_start = len(current_points)
            current_points.append(point)
            current_point_region_ids.append(
                current_region_id
                if in_region and region_rings is not None
                else None)

        # 整行先校验后记录（Round RQ）：此前边解码边记录，
        # 同行重复轴先出现有效对、后出现非有限轴时有效点已
        # 记录，与「整行不记录」口径不符（RF 交叉验证残留）。
        # 现全行解码完：任一轴非有限则本行零记录；有效轴
        # modal 状态照常更新、无效轴不更新（RF 口径不变）。
        decoded_axes: list[tuple[str, float]] = []
        coordinate_invalid = False
        for match in re.finditer(
            r"([XY])\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)"
            r"(?:[eE][+-]?\d*)?)", line):
            axis = match.group(1)
            value = _decode_formatted(
                match.group(2), decimals, axis, unit_scale)
            if value is None:
                # 非有限/不完整指数坐标：整行不记录、不更新
                # 该轴 modal 状态，不猜坐标（Round RF/RQ）。
                coordinate_invalid = True
                continue
            decoded_axes.append((axis, value))
            if axis == "X":
                last_x = value
            else:
                last_y = value
        if not coordinate_invalid:
            for axis, value in decoded_axes:
                if axis == "X":
                    coordinate_x = value
                else:
                    coordinate_y = value
                if coordinate_x is not None and coordinate_y is not None:
                    record_point((coordinate_x, coordinate_y))
                    coordinate_x = None
                    coordinate_y = None
        # Modal 坐标：单轴行省略的另一轴继承上一坐标值（Gerber 允许省略
        # 未变轴）；尚无上一值时无法补全，仍丢弃该行。
        if coordinate_invalid:
            pass
        elif coordinate_x is not None and last_y is not None:
            record_point((coordinate_x, last_y))
        elif coordinate_y is not None and last_x is not None:
            record_point((last_x, coordinate_y))

        # 弧线采样只补 bbox 隆起（Round NE）：端点、counts、findings
        # 口径不变。仅限本就进 bbox 的 Pad/Via/Track 区段的绘制操作
        # （D01 或省略 D 码的 modal 操作）；clear 极性、region 内、
        # D02 移动、D03 flash、无起点、缺 I/J 任一、单行多点时
        # 无法可靠采样，退回弦近似保持现状，不猜测。modal 单轴
        # 弧行已由上方坐标补全得到终点，可正常采样。
        if (
            interpolation in (2, 3)
            and operation in (None, 1)
            and not polarity_clear
            and not in_region
            and current_section in ("pad", "via", "track")
            and arc_start is not None
            and len(recorded_points) == 1
            and "I" in ij_values
            and "J" in ij_values
        ):
            arc_bbox_points.extend(
                _arc_bbox_sample_points(
                    arc_start,
                    recorded_points[0],
                    (ij_values["I"], ij_values["J"]),
                    clockwise=interpolation == 2,
                    single_quadrant=single_quadrant,
                )
            )

    if current_section == "pad":
        has_pad_section = True
    if current_section == "via":
        has_via_section = True
    if region_rings is not None:
        # G36 无 G37 收尾（文件截断）：环集保留但标记不可判。
        regions.append(
            GerberRegion(
                rings=tuple(tuple(ring) for ring in region_rings if ring),
                section=region_section,
                arc=True,
                arc_edges=tuple(region_arc_edges),
                unclosed=True,
            )
        )
        region_rings = None
        region_arc_edges = []
    if clear_region_rings is not None:
        # clear region G36 无 G37 收尾（文件截断）：保留环集并
        # 标记不可判，只计数降级、不披露。
        clear_regions.append(
            GerberRegion(
                rings=tuple(
                    tuple(ring) for ring in clear_region_rings if ring
                ),
                section=clear_region_section,
                arc=True,
                arc_edges=tuple(clear_region_arc_edges),
                unclosed=True,
            )
        )
        clear_region_rings = None
        clear_region_arc_edges = []
    # EOF 仍未闭合的 step-repeat 块：计 malformed，不披露参数，
    # 块内图元未展开，走线 MISSING 抑制保留（Round NQ）。
    step_repeat_malformed_block_count += len(step_repeat_open)
    if step_repeat_open:
        step_repeat_track_suppression_required = True
    flush_stroke()
    # 前向宏 flash 几何回填（Round UN）：宏已首
    # 定义者按首定义宏体补基础与 SR 实例角点，
    # 与尺寸判定首定义快照同口径；未定义/宏体
    # 不可判者不猜几何，维持 unknown 降级。
    for pending in pending_macro_flash_geometry:
        if pending["body"] is None:
            continue
        bounds = _macro_aperture_bounds_mm(
            pending["body"], pending["raw"],
            25.4 if pending["units"] == "inch" else 1.0)
        if bounds is None:
            continue
        expanded_aperture_flash_count += 1
        for offset_x, offset_y in (
                (0.0, 0.0), *pending["offsets"]):
            aperture_geometry_bbox_points.extend(
                point for point in (
                    (pending["point"][0] + offset_x + dx,
                     pending["point"][1] + offset_y + dy)
                    for dx in (bounds[0], bounds[2])
                    for dy in (bounds[1], bounds[3]))
                if math.isfinite(point[0])
                and math.isfinite(point[1]))
    return GerberLayer(
        path=path,
        display_name=path,
        units=units,
        decimal_places=decimals[0],
        apertures=apertures,
        aperture_units=aperture_units,
        aperture_macro_bodies=aperture_macro_bodies,
        aperture_block_bodies=aperture_block_bodies,
        aperture_block_contexts=aperture_block_contexts,
        aperture_block_macro_definitions=(
            aperture_block_macro_definitions),
        macro_definitions=macro_definitions,
        aperture_redefined_codes=frozenset(
            code for code, count
            in aperture_definition_counts.items()
            if count > 1),
        aperture_used_before_definition_codes=frozenset(
            aperture_used_before_definition),
        flash_operations=tuple(flash_operations),
        draw_operations=tuple(draw_operations),
        aperture_geometry_bbox_points=tuple(
            aperture_geometry_bbox_points),
        expanded_aperture_flash_count=expanded_aperture_flash_count,
        extra_aperture_parameter_count=(
            extra_aperture_parameter_count),
        malformed_polarity_command_count=(
            malformed_polarity_command_count),
        malformed_region_command_count=(
            malformed_region_command_count),
        malformed_unit_command_count=(
            malformed_unit_command_count),
        malformed_format_command_count=(
            malformed_format_command_count),
        _aperture_bounds_cache=aperture_bounds_cache,
        pad_strokes=tuple(pad_strokes),
        pad_section_present=has_pad_section,
        via_points=tuple(via_points),
        via_section_present=has_via_section,
        track_segments=tuple(track_segments),
        track_section_present=has_track_section,
        drawn_track_segments=tuple(drawn_track_segments),
        layer_name=layer_name,
        region_count=region_count,
        regions=tuple(regions),
        clear_regions=tuple(clear_regions),
        clear_region_count=clear_region_count,
        clear_primitive_count=clear_primitive_count,
        step_repeat_block_count=step_repeat_block_count,
        step_repeat_instance_count=step_repeat_instance_count,
        step_repeat_malformed_block_count=(
            step_repeat_malformed_block_count
        ),
        step_repeat_pitches_mm=tuple(step_repeat_pitches_mm),
        step_repeat_expanded_endpoints=tuple(
            step_repeat_expanded_endpoints
        ),
        step_repeat_expansion_downgraded_block_count=(
            step_repeat_expansion_downgraded_block_count
        ),
        step_repeat_expanded_via_point_count=(
            step_repeat_expanded_via_point_count
        ),
        step_repeat_expanded_track_segment_count=(
            step_repeat_expanded_track_segment_count
        ),
        step_repeat_track_suppression_required=(
            step_repeat_track_suppression_required
        ),
        step_repeat_expanded_region_count=(
            step_repeat_expanded_region_count
        ),
        step_repeat_unexpanded_region_count=(
            step_repeat_unexpanded_region_count
        ),
        step_repeat_unexpanded_clear_primitive_count=(
            step_repeat_unexpanded_clear_primitive_count
        ),
        step_repeat_unexpanded_draw_count=(
            step_repeat_unexpanded_draw_count
        ),
        arc_bbox_points=tuple(arc_bbox_points),
        unapplied_deprecated_command_count=(
            unapplied_deprecated_command_count
        ),
        unclosed_aperture_block_count=(
            unclosed_aperture_block_count
        ),
        unclosed_macro_block_count=(
            unclosed_macro_block_count
        ),
    )
# ---------------------------------------------------------------------------
# Gerber 输出包选择 / 钻孔
# ---------------------------------------------------------------------------


_SENSITIVE_LAYER_TAGS = (
    "silk", "mask", "paste", "outline", "cutout", "fpc", "stiffener", "document"
)


def _member_base(name: str) -> str:
    """成员/文件名的 basename（小写）；目录段不参与层名判定（Round TH）。"""
    return name.replace("\\", "/").rsplit("/", 1)[-1].casefold()


def _top_gerber_rank(name: str) -> int | None:
    # Round TH：判定只看 basename（目录名 top_layer/silkscreen 此前
    # 劫持/误杀）；.gtl 扩展名是无歧义顶层铜皮信号，优先于
    # maskless/silk_top 类敏感子串；.gbl/.g<数字> 是底/内层扩展名，
    # 与文件名里的 top 字样冲突时以扩展名为准，不冒充顶层。
    base = _member_base(name)
    if base.endswith((".drl", ".json", ".txt", ".7z")):
        return None
    if base.endswith(".gtl"):
        return 0
    if base.endswith(".gbl") or re.search(r"\.g\d+$", base):
        return None
    if any(tag in base for tag in _SENSITIVE_LAYER_TAGS):
        return None
    if "bottom" in base or "inner" in base:
        return None
    if "top" in base and "layer" in base:
        return 1
    if base.endswith(".gbr"):
        return 2
    return None


def _pick_top_name(names: Sequence[str]) -> str | None:
    ranked = [(rank, name) for name in names if (rank := _top_gerber_rank(name)) is not None]
    if not ranked:
        return None
    return min(ranked, key=lambda item: item[0])[1]


def _zip_member_text(archive: zipfile.ZipFile, name: str) -> str:
    return archive.read(name).decode("latin-1", errors="replace")


def _parse_drill_text(text: str, source: str) -> list[DrillPoint]:
    # 单位判定头行锚定（Round RX）：此前全文子串 "METRIC"
    # 判公制，英制钻孔带 "; METRIC note" 类注释即整表误判
    # 公制、坐标/直径大 25.4 倍。现首个行首 METRIC/INCH
    # 头声明（后随行尾/空白/逗号，如 METRIC,LZ,0000.00000）
    # 为准，双声明以首个为准；注释行与行尾 ";" 注释不参与。
    # 无头声明时回退：非注释代码段含 METRIC 子串判公制
    # （保留 G90METRIC 类非标准形态的既有口径），否则英制
    # （既有默认）。
    metric: bool | None = None
    fallback_metric = False

    def strip_drill_g04(code: str) -> str:
        # G04 注释不参与单位/工具表解析（Round SL）：
        # 此前仅坐标扫描剥 G04，注释内 T1C9.9 入表
        # 覆盖真直径、定义行尾 G04 注释重定义直径、
        # 空格分隔 G04 尾段作垃圾移除条目、G04
        # METRIC 注释触发公制回退。现首个独立 G04
        # 起至行尾为注释先剥，与坐标扫描同口径。
        return re.split(
            r"(?<![A-Za-z])G04(?!\d)", code,
            flags=re.IGNORECASE)[0]

    def strip_g_codes(code: str) -> str:
        # G 码剥离统一（Round SO）：工具表扫描（SN）
        # 此前只剥非字母后 G 码且空格占位，定义参数
        # 边界三洞——T2CG91 1.1/T2FG91C1.1 的字母后
        # G 码不剥、定义不入表；T2G91XYZC1.1 空格
        # 占位使垃圾尾与 T 编号不相邻、畸形重定义
        # 沿用旧直径，与 T2XYZC1.1 移除不一致。现
        # 任意位置 G 码整段剥除（G 码非工具参数，
        # SL 同口径），仅两侧均为数字/点号时空格
        # 占位防数值粘连（T2C1G91.1 不拼成 1.1，
        # 垃圾移除不变）。
        def replace(match: re.Match) -> str:
            before = code[match.start() - 1] \
                if match.start() else ""
            after = code[match.end()] \
                if match.end() < len(code) else ""
            if before in "0123456789." \
                    and after in "0123456789.":
                return " "
            return ""
        return re.sub(r"G\d+", replace, code,
                      flags=re.IGNORECASE)

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith(";"):
            continue
        code = strip_drill_g04(
            stripped.split(";", 1)[0]).strip()
        declaration = re.match(r"(METRIC|INCH)(?=$|[\s,])", code,
                               re.IGNORECASE)
        if declaration:
            metric = declaration.group(1).upper() == "METRIC"
            break
        if "METRIC" in code.upper():
            fallback_metric = True
    if metric is None:
        metric = fallback_metric
    tool_re = re.compile(
        # 指数段整段捕获（Round RO）：此前 "T1C1e999" 直径
        # 截断为 1.0 进 DrillPoint；现 inf 不入工具表降级。
        # 非数值直径同匹配（Round SD）：此前 "T1Cabc"/
        # "T1C"/"T1C." 不匹配正则、重定义沿用旧条目，与
        # SC 畸形（inf/超界/不完整指数）移除口径不一致；
        # 现 C 后非数值起者捕获组为空，统一移除降级。
        # 合法 Excellon 工具定义 C 后必为直径数值，工具
        # 选择行 "T1" 无 C 不匹配、不误移除；同行多定义
        # 按出现顺序处理。注释段已剥离，不参与。
        # 其余参数边界（Round SE）：此前直径后尾随垃圾
        # （T1C0.5XYZ/.5/Fabc/F/S-1 的 F 无数值）与 F/S
        # 畸形（F1e/F1e999）全被忽略、直径照常入表，
        # C 前参数序（T1F00S00C0.5）不匹配不入表、畸形
        # 前参重定义（T1FabcC0.5）沿用旧条目。现 C 前/
        # 后参数须为字母+有限数值序列（F 进给/S 转速等，
        # 不消费其值、只验形态；负值如 Z 深度不判），
        # 尾随垃圾/畸形参数与畸形直径同口径移除降级；
        # 参数字母排除 C（直径标记）与 T（下一定义起，
        # 连写同行多定义 T1C0.5T2C0.6 逐个处理）。
        # 定义参数空格序（Round SP）：此前参数字母与
        # 数值间空格（T2F 00C1.1/T2C1.1S 100/选择
        # T2F 00）整段作垃圾移除条目，与 C 值空格
        # （T2C 1.1）/参数间空格（T2 F00 C1.1）入表
        # 不一致。现参数字母后可带空白再接数值（工
        # 具表/选择序列/尾段同口径），字母后无数值
        # （T2F XYZC1.1/T2F T3C1.1）仍垃圾移除。
        # 参数空格负值指数边界（Round SQ）：负值/
        # 正号/完整指数空格形态（F -1/F +1/S 1e2/
        # C 1e-1）此前已正确入表，符号空格（F - 1）
        # 与不完整指数（S 1e/S 1e999）移除；唯指数
        # 符号空格 S 1e -2/F 1e -2C1.1 被拆成参数
        # S=1+E=-2 入表，与直径 C 1e -1 移除不一致。
        # 现参数数值后紧跟 e/E 而非完整指数者整段
        # 畸形移除（工具表/选择序列/尾段同口径），
        # 空格分隔 E 参数（S 1 E-2）仍合法。
        # E 参数空格无符号值（Round SR，SQ 交叉
        # 验证）：新负前瞻过拒 T2C1.1S1E 2（大写
        # E 为参数字母、字母后空格接无符号值，
        # SP 参数空格口径），直径 None。现大写
        # E+空格+无符号数字放行作 E 参数，小写
        # e+空格（S1e 2）与 e/E+空格+符号
        # （S1E -2）仍整段畸形移除；直径粘连
        # 同口径（C1.1E 2 的 E 作参数、C1.1E -2
        # 整段捕获畸形移除）。
        r"(?<![A-Za-z])T(\d+)\s*"
        r"((?:[A-BD-SU-Z]\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d))))(?![0-9.])\s*)*)"
        # C 后参数类排除 C（Round SF，SE 交叉验证）：
        # 此前 [A-SU-Z] 含 C，T1C0.5C0.6 第二直径被当
        # 参数吞、未降级；现 C 尾随进垃圾组移除。空格
        # 分隔纯数字/点号垃圾（T1C0.5 .5/123）此前空格
        # 兜底只认字母起未降级，现任意非空 token（下一
        # T 编号定义除外）。直径后点号垃圾 T1C0.5.5
        # 此前直径前瞻使整式不匹配、畸形重定义沿用旧
        # 条目；现直径照捕、.5 进垃圾组移除。无 C 畸形
        # 重定义 T1GARBAGE 此前第二式须含 C 不匹配沿用
        # 旧条目；现字母尾非合法参数/坐标序列者同移除，
        # 合法选择参数（T1F00S00）与选择+坐标
        # （T1X3Y4）不误移除。
        r"C\s*(?:([+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        r"(?:[eE](?:[+-]?\d+|[+-]|\s+[+-]\d*)|(?-i:e))?)"
        r"|(?![+-]?(?:\d|\.\d)))"
        r"((?:\s*[A-BD-SU-Z]\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d))))(?![0-9.]))*)"
        r"((?:(?![Tt]\d)[^\s]+)?)"
        r"(?:\s+(?![Tt]\d)([^\s]+))?"
        r"|(?<![A-Za-z])T(\d+)"
        r"(?!(?:\s*[A-BD-SU-Z]\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*"
        r"(?:\s*[XY][+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        # 负前瞻终结符认下一 T 段（Round SO）：G 码
        # 整段剥除后多工具段相邻（T2F00T3C1.1），
        # 此前终结符只认空白/行尾，合法参数选择段
        # 被作垃圾移除条目（SN 回归）。空白终结须
        # 后随行尾/下一 T 段：裸空白终结使空格垃圾
        # T2 XYZC1.1 被判合法选择不移除（SO）。
        r"(?:[eE][+-]?\d*)?){0,2}"
        r"(?:\s*(?:$|(?=[Tt]\d))))"
        # 多工具连写选择（Round SG）：T1T2/T1F00T2 的
        # 后一 T 编号此前被当畸形垃圾尾移除前一工具
        # 条目；现 T 编号起不作垃圾（选择序列口径见
        # 下方选择解析），T 后非数字仍畸形移除。
        # 空格分隔垃圾尾同移除（Round SO）：此前
        # T2 XYZC1.1 垃圾与 T 编号不相邻不匹配、
        # 畸形重定义沿用旧直径，与连写 T2XYZC1.1
        # 不一致；现垃圾前可带空白，合法参数/坐标/
        # 下一 T 编号仍由上方负前瞻排除不误移除。
        # 垃圾 token 不吞下一 T 段（Round SO）：
        # T2XYZT3C1.1 只移除 T2、T3 定义照常入表。
        r"(?:\s*(?![Tt]\d)[A-Za-z]"
        r"(?:(?![Tt]\d)[^\s])*"
        r"|\s*\.(?:(?![Tt]\d)[^\s])*)",
        re.IGNORECASE,
    )
    # 超长数字串 float() 静默得 inf、超长编号 int() 抛 ValueError
    # （Round RG）：非有限直径不入工具表（后续 diameter=None 既有
    # 回退），超长编号的工具定义跳过，均不中断整批解析。
    tools: dict[int, float] = {}
    # 注释不参与工具表解析（Round RY）：此前全文 finditer，
    # 注释行/行尾注释内 ";T1C9.9" 入表覆盖真直径、仅注释
    # 定义时直径凭空出现。现逐行只取 ";" 前代码段匹配，
    # 与 RX 单位判定同口径。
    for raw_line in text.splitlines():
        code = strip_drill_g04(raw_line.split(";", 1)[0])
        # 工具段间 G 码不参与工具表解析（Round SN）：
        # 此前尾段/行首多工具段 G 码交错定义段
        # （X1Y1T2G91T3C1.1、T2G05T3C1.1）被 tool_re
        # 第二式作畸形垃圾整段匹配，选择段 T2 条目
        # 被移除、次点直径 None，与分行等价口径（选
        # T2+模式、定义 T3 不切换）不一致。G 码是模式/
        # 槽孔指令非工具参数（SL 选择段排除 G 同口
        # 径），工具表扫描前剥 G 码（strip_g_codes，
        # Round SO 统一口径），定义段照常入表、选择
        # 段不误移除；畸形尾（T1G91XYZ）剥后仍垃圾
        # 移除。
        code = strip_g_codes(code)
        for m in tool_re.finditer(code):
            try:
                tool_code = int(m.group(1) or m.group(7))
            except ValueError:
                continue
            if m.group(7) is not None and re.fullmatch(
                    r"T\d+(?:\s*[A-BD-SU-Z]\s*[+-]?"
                    r"(?:\d+(?:\.\d*)?|\.\d+)"
                    r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*\s*"
                    r"(?:T\d+(?:\s*[A-BD-SU-Z]\s*[+-]?"
                    r"(?:\d+(?:\.\d*)?|\.\d+)"
                    r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*\s*)+",
                    m.group(0), re.IGNORECASE):
                # 合法多工具选择序列（Round SG）整段被
                # 第二式误作畸形重定义时不移除条目，
                # 如 T1F00T2；单工具畸形尾仍移除。
                continue
            if m.group(7) is not None or m.group(5) or m.group(6) \
                    or not all(
                        math.isfinite(float(value))
                        for value in re.findall(
                            r"[A-Za-z]\s*([+-]?(?:\d+(?:\.\d*)?"
                            r"|\.\d+)(?:[eE][+-]?\d+)?)",
                            (m.group(2) or "") + (m.group(4) or ""),
                        )
                    ):
                # 畸形其余参数/尾随垃圾（Round SE，见
                # tool_re 注释）：移除既有条目降级，不沿用
                # 旧直径、不把畸形定义直径入表。
                tools.pop(tool_code, None)
                continue
            if m.group(3) is None:
                # 非数值直径（Round SD，见 tool_re 注释）：
                # 移除既有条目 diameter=None 降级，不沿用
                # 旧直径；其后正直径重定义恢复。
                tools.pop(tool_code, None)
                continue
            try:
                diameter = float(m.group(3))
            except ValueError:
                # 不完整指数（"T1C1e"，Round RQ）：整段捕获后
                # float 失败，不入工具表降级，不截断尾数。
                # 重定义为畸形移除既有条目（Round SC），与
                # SB 非正移除同口径，不沿用旧直径猜测。
                tools.pop(tool_code, None)
                continue
            if not metric:
                # 英制直径与坐标同换算（Round RT）：此前直径原样
                # 入表却标 diameter_mm，与坐标 /25.4 口径不一致；
                # 现先换算后判界（与 _parse_length_mm 换算后判界
                # 统一），英制原始值不再严 25.4 倍误拒。
                diameter /= 25.4
            if not math.isfinite(diameter) \
                    or abs(diameter) > _COORDINATE_BOUND:
                # 超大有限直径（T1C1e308，Round RR）/inf
                # （T1C1e999）不入工具表；重定义为畸形移除
                # 既有条目（Round SC），同上。
                tools.pop(tool_code, None)
                continue
            if diameter <= 0:
                # 非正直径不入工具表（Round SB）：此前 T1C0/
                # T1C-0.5 原样入表，点直径 0/负进对账与
                # summary。重定义为非正时移除既有条目，
                # 后续点 diameter=None 既有降级披露，不
                # 沿用旧直径猜测。
                tools.pop(tool_code, None)
            else:
                tools[tool_code] = diameter
    points: list[DrillPoint] = []
    current_tool: int | None = None
    # G93 零点偏移（Round SH）：此前 G93X10Y10 坐标被
    # 当钻孔点入账（幻影点）、后续点不偏移。现 G93
    # 坐标行只设零点不入点，后续点坐标减零点（mm
    # 口径）；G90 坐标行照常入点（绝对坐标，pin）。
    # G91 增量/G93 无坐标行（Round SI）：此前 G91
    # 坐标当绝对点入账、后续不累加，G93 裸行不设
    # 零点。现 G90/G91 为 modal（行首 G 码序列末个
    # 为准，裸行/带选择行同切换，坐标后尾段延至下
    # 一点），增量坐标以当前点（初始原点）为基累加
    # 后再减零点；G93 无坐标行以当前点为零点（无
    # 前点即原点不变），单轴残坐标行不猜不设零。
    zero_x = 0.0
    zero_y = 0.0
    last_x = 0.0
    last_y = 0.0
    incremental = False
    # route 进给模式（Round TQ）：G01/G02/G03 进给段
    # 与前一点成铣槽段，G00 快速定位只记起点，G05
    # 回钻孔模式清进给。段几何进孔对账（见 DrillPoint）。
    route_feed = False
    route_arc: int | None = None

    def parse_tool_sequence(text: str) -> tuple[bool, int | None]:
        # 工具序列解析（Round SH 定义段连写）：序列由
        # 选择段（T 编号+参数）与定义段（T 编号+参数+
        # C 直径+参数）连写而成，如 T1T2C0.6（选 T1、
        # 定义 T2 不切换）/T1C0.9T2（定义 T1、选 T2）。
        # 此前整行降级 None 沿用不了任一工具。现逐段
        # 校验（参数字母+有限数值、直径有限数值），
        # 以末个选择段为准与分行等价；纯定义段无选
        # 择返回 (True, None) 不切换；任一段畸形整行
        # 无效降级。直径入表仍由 tool_re 全文口径。
        # 参数字母排除 G（Round SL）：此前 T1G91X.. 的
        # G91 被当工具参数吞、模式不切换；G 码由选择
        # 行解析单独认（见 start_tool 处），与尾段
        # segment_re 排除 G 同口径。
        segment_re = re.compile(
            r"T(\d+)((?:\s*[A-BD-FH-SU-Z]\s*[+-]?"
            r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*)"
            r"(\s*C\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
            # 直径后畸形指数续段（Round SU）：直径
            # 数字紧跟 e/E+空白（C1.1E -2/C1.1e 2）
            # 此前被当 E 参数（值 -2/2）判合法定义
            # 段，tool_re 已整段畸形移除条目、当前
            # 工具却不降级，与其余畸形定义（T2XYZ/
            # S1E 1e -2）当前降级 None 不一致；尾段/
            # R 分隔前/第二槽前同形态亦不降级不清
            # 槽。现直径紧跟小写 e+空白或大写
            # E+空白+符号判无效段；E+空白+无符号
            # （C1.1E 2，SR 口径）与空格分隔 E 参数
            # （C1.1 E -2）仍合法。
            r"(?:[eE][+-]?\d+|(?!(?:(?-i:e)\s|(?-i:E)\s+[+-])))"
            r"(?:\s*[A-BD-FH-SU-Z]\s*[+-]?"
            r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*)?"
            r"\s*",
            re.IGNORECASE)
        pos = 0
        selected: int | None = None
        seen = False
        while pos < len(text):
            match = segment_re.match(text, pos)
            if not match or match.end() == pos:
                return False, None
            seen = True
            params = (match.group(2) or "") + (match.group(3) or "")
            if not all(
                    math.isfinite(float(value))
                    for value in re.findall(
                        r"[A-Za-z]\s*([+-]?(?:\d+(?:\.\d*)?"
                        r"|\.\d+)(?:[eE][+-]?\d+)?)", params)):
                return False, None
            if match.group(3) is None:
                try:
                    selected = int(match.group(1))
                except ValueError:
                    return False, None
            pos = match.end()
        return seen, selected
    for line in text.splitlines():
        # 行尾 ";" 注释不参与工具选择/坐标解析（Round RY）：
        # 此前坐标行尾 ";T2" 即切换当前工具、本点直径先错。
        value = line.strip().split(";", 1)[0].strip()
        # 行内 G04 注释坐标扫描前先剥（Round SK，SJ
        # 交叉验证）：此前注释内 G85/轴 token 幻影
        # 入账（X10Y10G04 G85 X20Y10 多一槽端点、
        # X1G04 note Y2 误成成对点）。现首个独立 G04
        # 起至行尾为注释先剥，注释前坐标/尾段 G 码/
        # 工具选择照常（X1Y2G91G04note 的 G91 不丢）。
        value = re.split(
            r"(?<![A-Za-z])G04(?!\d)", value,
            flags=re.IGNORECASE)[0].strip()
        if not value or value.startswith("%"):
            continue
        if not re.search(r"[XYxy]\s*[+-]?(?:\d|\.)", value):
            # 裸模式行（Round TQ）：G05/G01 单独成行
            # 同样切换 route 进给模式。
            for route_match in re.finditer(
                    r"(?<![A-Za-z])G0?([0-35])(?!\d)", value,
                    re.IGNORECASE):
                route_feed = route_match.group(1) in ("1", "2", "3")
                route_arc = int(route_match.group(1)) \
                    if route_match.group(1) in ("2", "3") else None
        # 单轴 modal 继承/R 重复/G85 槽孔（Round SJ）：
        # 此前坐标须 X..Y.. 成对，单轴行整点丢失、
        # R3X5Y0 的偏移被当坐标点 (5,0) 入账、G85
        # 槽孔第二端点丢失。现轴 token 逐个分组：
        # 单轴绝对口径继承当前点另一轴（初始原点）、
        # 增量口径另一轴增量为零，YX 序同认；G85
        # 分隔的第二组为槽孔另一端点，两端点同入账
        # （任一端畸形整槽跳过），无 G85 的连写第二
        # 组维持旧口径忽略；行尾 R<count>X<dx>Y<dy>
        # 为重复步距（单轴步距另一轴零），以当前点
        # 为基逐个累加，次数超 10000/畸形整段跳过
        # 不猜，累加超界止于界内末点。G93 单轴同
        # 继承设零（SI 单轴不设零口径随 modal 继承
        # 定版更新）。
        axis_re = re.compile(
            r"([XY])\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)"
            r"(?:[eE][+-]?\d*)?)", re.IGNORECASE)
        # R 段后尾段 pending（Round SK）：此前 R 段须
        # 锚定行尾，X1Y1R2X2Y0T2/G91 与单轴
        # X20R2Y5T2 的重复整段不认（偏移当坐标/并入
        # 单轴点），尾随选择/模式亦丢。现 R 段后可带
        # T 选择/G04 注释/G90/G91/G93 尾段，pending
        # 口径同坐标后尾段（延至下一点）。R 后 G85
        # 槽孔序定版（Round SL，SK 交叉验证）：此前
        # X1Y1R2X2Y0G85X3Y3 整段不认、重复点与槽
        # 第二端点一并丢失。现 R 段后 G85 端点与基点
        # 成槽孔两端点整组逐轮同偏移，与 G85+R 序
        # 等价；端点畸形/重复轴整槽跳过不猜。
        # R 无偏移/重复轴降级（Round SK，SJ 交叉
        # 验证）：此前 X10Y10R2T2 的 R2 无偏移整段
        # 不认、尾随 T2 静默丢弃；R2X5X6 重复轴
        # 静默取末值步距。现偏移段可空/多 token
        # 先整段捕获校验：无偏移或重复轴（>2 token
        # 同）为畸形重复整段跳过不猜，尾随工具/G
        # 码仍 pending 延至下一点。
        repeat_match = re.search(
            # 偏移/槽端点轴间 G 码交错（Round SP）：
            # 此前 R2X5G91Y0 偏移段在 G 处截断、Y 偏移
            # 丢失且 G91 不 pending，R..G85X3G91Y3 槽
            # 端点 Y 同丢。现轴 token 间可交错 G 码
            # （G85 槽分隔除外），模式码 pending 至下
            # 一点（见 segment_codes），其余忽略。
            # 轴间多模式码序（Round SQ）：坐标段多码
            # （X1G91G90Y1 末个为准、G93 与模式正交）
            # 与槽孔基点/端点轴间 G93 此前已正确；唯
            # R 偏移/槽端点轴 token 只许单个 G 前缀，
            # R2X5G93G90Y0/R..G85X3G93G90Y3 多码使偏
            # 移/端点段在第二码处截断落入尾段，Y 丢
            # 失且模式/零点 pending 一并静默丢失。现
            # 轴 token 前可连写多个 G 码，序同坐标段。
            # R 偏移空指数与槽端点统一（Round SW）：
            # 此前偏移 X5eY0/X5e+Y0 指数 \d+ 使
            # repeat 整式不匹配，重复点整组丢失、尾
            # 段 G91 一并丢、尾随 T2 降级 None，与槽
            # 端点空指数截尾数保几何（SV）不一致。现
            # 偏移组指数可空、token 截尾数同槽端点；
            # 槽组维持 SV 单轴/截尾口径，R 次数空指
            # 数 R2e 仍畸形重复整段跳过。
            r"(?<![A-Za-z])R(\d+)((?:\s*"
            r"(?:G(?!0*85(?!\d))\d+\s*)*[XY]\s*"
            r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
            r"(?:[eE][+-]?(?:\d+)?)?){0,4})"
            r"(?:\s*G0*85(?!\d)\s*((?:\s*"
            r"(?:G(?!0*85(?!\d))\d+\s*)*[XY]\s*"
            r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
            r"(?:[eE][+-]?\d+)?){1,2}))?"
            # R 尾段任意 G 码（Round SN）：此前尾段只认
            # G90/G91/G93，X10Y10R2X5Y0G05T2 的非模式
            # G 码使 repeat_match 整式不匹配，重复点与
            # 尾随选择一并丢失，与 R 中段 G05/坐标尾段
            # G05T2 照常 pending 不一致。现尾段 G 码泛
            # 化，模式码 pending、其余忽略（尾段解析同
            # 口径）；无端点 G85 尾同理只降级槽段、重
            # 复照常。垃圾尾（ZZ/GXYZ）仍整段不认。
            r"(\s*(?:T\d|G\d+).*)?$",
            value, re.IGNORECASE)
        main_value = (value[:repeat_match.start()]
                      if repeat_match else value)
        coord_specs: list[dict[str, str]] = []
        coord_start = coord_end = -1
        # 槽孔分隔前段（Round SS）：基点与 G85 之间
        # 工具段此前被坐标扫描吞没——合法选择
        # X10Y10T2G85X3Y3 的 T2 pending 静默丢失、
        # 次点沿用旧直径，畸形段 X10Y10T2XYZG85X3Y3
        # 槽端点照常执行且不降级，与畸形段后内容
        # 不猜（SR）不一致。现记录分隔前段，尾段
        # 解析处合并（合法 pending/畸形清槽降级）。
        slot_between = ""
        # 轴间工具段（Round SX）：坐标段轴 token 之间
        # 工具段此前只认 G 码（SP），合法选择
        # X3T2Y3/X10Y10G085X3T2Y3/R 基点轴间 T2 的
        # pending 静默丢失、次点沿用旧直径，畸形段
        # X3T2XYZY3/端点 E 链畸形段不降级，与分隔
        # 前段（SS 合法 pending/畸形清槽降级）及
        # R 偏移轴间段不一致。现记录同组轴间段，
        # 尾段解析处合并（合法 pending/畸形降级，
        # 端点组畸形清第二端点）；无 T 段垃圾维持
        # 旧口径忽略，G 码已由 coord_codes 计入。
        axis_between: list[tuple[int, str]] = []
        prev_axis_end = -1
        for token in axis_re.finditer(main_value):
            axis = token.group(1).upper()
            slot_transition = False
            if coord_specs and axis in coord_specs[-1]:
                if len(coord_specs) == 1 and re.search(
                        r"G0*85(?!\d)", value[:token.start()],
                        re.IGNORECASE):
                    slot_between = main_value[
                        coord_end:token.start()]
                    coord_specs.append({})
                    slot_transition = True
                else:
                    break
            if not coord_specs:
                coord_specs.append({})
                coord_start = token.start()
            elif not slot_transition and prev_axis_end >= 0:
                axis_between.append((
                    len(coord_specs) - 1,
                    main_value[prev_axis_end:token.start()]))
            raw_value = token.group(2)
            if len(coord_specs) > 1:
                # 裸槽空指数端点（Round SV，SU 交叉
                # 验证）：X10Y10G85X3eY3 此前槽 token
                # 值 "3e" float 失败整组丢基点。现槽
                # 端点空指数截尾数（端点 (3,3) 同 ZZ
                # 垃圾口径）；首组空指数维持 RQ 整行
                # 不入账。R 槽同形态见 repeat 指数
                # \d+ 与尾段救援分隔前段可空。
                raw_value = re.sub(
                    r"[eE][+-]?$", "", raw_value)
            coord_specs[-1][axis] = raw_value
            coord_end = token.end()
            prev_axis_end = token.end()
        # 坐标段轴间模式码（Round SP）：此前
        # X1G91Y1/Y1G91X1/X1G90Y1/X5G93Y5 及槽孔
        # 基点/端点轴间 G90/G91/G93 被轴 token 扫描
        # 静默丢弃，本点与次点模式均不切换，与行首
        # （立即）/坐标后尾段（pending）不一致。现
        # 轴间模式码同尾段口径 pending 至本点之后
        # （本点按原模式入账，G93 零点为本点），
        # 非模式 G 码忽略；R 偏移/槽端点段内模式
        # 码同 pending，序在尾段码之前。
        # pending 文本序（Round SQ，SP 交叉验证）：
        # 此前 segment_codes（坐标段+R 偏移/槽端点
        # 段）整组排在中段+尾段码之前，
        # X10Y10G90R2X5G91Y0 中段 G90 与 R 段 G91
        # 文本序倒置、次点走绝对而非增量。现坐标段
        # /中段/R 段/尾段四组按文本位置合并排序
        # （见尾段解析处），末个模式码为准。
        coord_codes: list[int] = []
        if coord_specs and coord_start >= 0:
            coord_codes.extend(
                int(code) for code in re.findall(
                    r"G(90|91|93)(?!\d)",
                    main_value[coord_start:coord_end],
                    re.IGNORECASE))
        offset_codes: list[int] = []
        slot_codes: list[int] = []
        if repeat_match:
            for codes_out, group in (
                    (offset_codes, repeat_match.group(2)),
                    (slot_codes, repeat_match.group(3))):
                if group:
                    codes_out.extend(
                        int(code) for code in re.findall(
                            r"G(90|91|93)(?!\d)", group,
                            re.IGNORECASE))
        repeat_codes = offset_codes + slot_codes
        segment_codes = coord_codes + repeat_codes
        repeat_spec: tuple[int, dict[str, str]] | None = None
        # 坐标与 R 段之间中段 pending（Round SK，SJ
        # 交叉验证）：此前 X10Y10G91R2X5Y0 的 G91
        # （及 T 选择中段）被 R 段截断静默丢失。现
        # 中段与 R 后尾段按序合并走同一尾段解析，
        # pending 延至下一点，重复点本身不受影响。
        mid_tail = ""
        slot_spec: dict[str, str] | None = None
        slot_malformed = False
        if repeat_match:
            if coord_start < 0:
                coord_start = repeat_match.start()
            elif coord_end >= 0:
                mid_tail = value[coord_end:repeat_match.start()]
            coord_end = (repeat_match.start(4)
                         if repeat_match.group(4)
                         else len(value))
            if repeat_match.group(3):
                slot_tokens = list(axis_re.finditer(
                    repeat_match.group(3)))
                slot_axes = [
                    t.group(1).upper() for t in slot_tokens]
                if len(set(slot_axes)) == len(slot_axes):
                    slot_spec = {
                        t.group(1).upper(): t.group(2)
                        for t in slot_tokens}
                else:
                    slot_malformed = True
            elif repeat_match.group(4):
                # R 偏移与槽分隔之间段（Round ST）：此前
                # X10Y10R2X5Y0T2G85X3Y3/G91G85/G05G85
                # 的段使 repeat 正则槽组不匹配、整段落
                # 入尾段被当第二槽跳过，槽端点整组丢失
                # 且 G91 pending 一并丢，与无 R 同形态
                # （SS 分隔前段 pending、槽端点入账）及
                # R 后直连 G85（SL 整组逐轮偏移）均不
                # 一致。现尾段首个 G85 前段作分隔前段
                # （合法工具/G 码 pending 序在偏移码后、
                # 槽端点码前，畸形段清槽与重复整组降
                # 级同 SS），其后轴段（单轴同）作槽第
                # 二端点，余段仍作尾段；无轴段不救援。
                # 空指数轴段（Round SU，ST 交叉验证）：
                # axis_seg 指数 \d* 使 X3e/X3e+ 被认轴
                # 段、槽 token 值 "3e" float 失败整组
                # 丢基点，与无轴段（基点+重复照常）不
                # 一致。现指数 \d+，空指数落无轴段
                # 口径不救援。G085 前导零（Round SU）：
                # 外层 G85(?!\d) 不认 G085、内层 int
                # 判定认第二槽，口径不一致；G090/91/93
                # 前导零既已生效，现槽分隔统一
                # G0*85(?!\d)（G850 非槽同 int 口径）。
                tail_group = repeat_match.group(4)
                sep = re.search(
                    r"G0*85(?!\d)", tail_group, re.IGNORECASE)
                # 无分隔前段空指数槽（Round SV，SU 交
                # 叉验证）：X10Y10R2X5Y0G85X3eY3 此前
                # 外层 repeat 指数 \d* 认槽 token 值
                # "3e"、float 失败整组丢基点；指数改
                # \d+ 后槽组不匹配落尾段、分隔前段空
                # 不救援，槽端点静默丢失。现分隔前段
                # 可空同救援，落 SU 单轴端点+余段畸
                # 形尾降级口径；裸槽 X10Y10G85X3eY3
                # 轴扫描端点 (3,3) 同 ZZ 垃圾口径。
                if sep:
                    axis_seg = re.match(
                        r"(?:\s*(?:G(?!0*85(?!\d))\d+\s*)*"
                        r"[XY]\s*[+-]?(?:\d+(?:\.\d*)?"
                        r"|\.\d+)(?:[eE][+-]?\d+)?){1,2}",
                        tail_group[sep.end():],
                        re.IGNORECASE)
                    if axis_seg:
                        slot_between = tail_group[:sep.start()]
                        slot_tokens = list(axis_re.finditer(
                            axis_seg.group(0)))
                        slot_axes = [
                            t.group(1).upper()
                            for t in slot_tokens]
                        if len(set(slot_axes)) == len(
                                slot_axes):
                            slot_spec = {
                                t.group(1).upper(): t.group(2)
                                for t in slot_tokens}
                        else:
                            slot_malformed = True
                        coord_end = (
                            repeat_match.start(4) + sep.end()
                            + axis_seg.end())
                        repeat_codes = (
                            offset_codes
                            + [int(code) for code in
                               re.findall(
                                   r"G(90|91|93)(?!\d)",
                                   slot_between,
                                   re.IGNORECASE)]
                            + [int(code) for code in
                               re.findall(
                                   r"G(90|91|93)(?!\d)",
                                   axis_seg.group(0),
                                   re.IGNORECASE)])
                        # R 槽端点轴间段（Round SY）：此前
                        # axis_seg 只认 G 码轴间段，端点
                        # X3T2Y3/T2C1.1E 2Y3/ZZY3 的第二
                        # 轴落尾段丢失、端点误继承基点轴
                        # (3,10)，与裸槽同形态端点 (3,3)
                        # 及 R 偏移轴间段不一致；畸形段
                        # T2XYZY3 槽照常入账不清除。现首
                        # 轴后段+第二轴延伸救援（不跨第二
                        # G85），段记 axis_between 端点组
                        # 同 SX 合并（合法 pending/定义入
                        # 表/畸形清槽降级），无 T 垃圾段
                        # 维持旧口径忽略。
                        if slot_spec is not None and len(
                                slot_tokens) == 1:
                            ext = re.match(
                                r"((?:(?![XY]\s*[+-]?"
                                r"(?:\d|\.\d)"
                                r"|G0*85(?!\d)).)+?)"
                                r"([XY])\s*([+-]?(?:"
                                r"\d+(?:\.\d*)?|\.\d+)"
                                r"(?:[eE][+-]?\d+)?)",
                                tail_group[sep.end()
                                           + axis_seg.end():],
                                re.IGNORECASE)
                            if ext and ext.group(2).upper() \
                                    not in slot_spec and not \
                                    re.fullmatch(
                                        r"\s*[eE][+-]?\s*",
                                        ext.group(1)):
                                slot_spec[ext.group(
                                    2).upper()] = ext.group(3)
                                axis_between.append(
                                    (1, ext.group(1)))
                                coord_end += ext.end()
                                repeat_codes += [
                                    int(code) for code in
                                    re.findall(
                                        r"G(90|91|93)(?!\d)",
                                        ext.group(1),
                                        re.IGNORECASE)]
                        segment_codes = (
                            coord_codes + repeat_codes)
            # 无分隔前段同形态（Round SY）：repeat
            # 槽组只认首轴单轴槽，端点轴间段+第二
            # 轴落尾段同丢、端点误继承基点轴，现
            # 尾段首段+第二轴同延伸救援（不跨第二
            # G85，段记 axis_between 端点组）。
            if repeat_match.group(3) \
                    and slot_spec is not None and len(
                        slot_tokens) == 1 \
                    and repeat_match.group(4):
                ext = re.match(
                    r"((?:(?![XY]\s*[+-]?"
                    r"(?:\d|\.\d)"
                    r"|G0*85(?!\d)).)+?)"
                    r"([XY])\s*([+-]?(?:"
                    r"\d+(?:\.\d*)?|\.\d+)"
                    r"(?:[eE][+-]?\d+)?)",
                    repeat_match.group(4),
                    re.IGNORECASE)
                if ext and ext.group(2).upper() \
                        not in slot_spec and not \
                        re.fullmatch(
                            r"\s*[eE][+-]?\s*",
                            ext.group(1)):
                    slot_spec[ext.group(
                        2).upper()] = ext.group(3)
                    axis_between.append(
                        (1, ext.group(1)))
                    coord_end = (
                        repeat_match.start(4)
                        + ext.end())
                    repeat_codes += [
                        int(code) for code in
                        re.findall(
                            r"G(90|91|93)(?!\d)",
                            ext.group(1),
                            re.IGNORECASE)]
                    segment_codes = (
                        coord_codes + repeat_codes)
            try:
                repeat_count = int(repeat_match.group(1))
            except ValueError:
                repeat_count = 0
            offset_tokens = list(axis_re.finditer(
                    repeat_match.group(2)))
            offset_axes = [
                t.group(1).upper() for t in offset_tokens]
            if 0 < repeat_count <= 10000 \
                    and offset_tokens \
                    and len(set(offset_axes)) == len(offset_axes):
                repeat_spec = (repeat_count, {
                    t.group(1).upper(): re.sub(
                        r"[eE][+-]?$", "", t.group(2))
                    for t in offset_tokens})
        has_coord = bool(coord_specs or repeat_match)
        # 工具选择行参数畸形与同行坐标（Round SF）：
        # 此前 \bT(\d+)\b 只认裸选择，T1F00/T1XYZ/
        # T1Fabc/T1X3Y4 连写不切换、沿用旧直径静默
        # 错账，T1.5 却误切换，坐标后 "X1Y2 T2" 提前
        # 对本点生效。现行首选择参数须字母+有限数值
        # 序列（定义行 T..C.. 不切换、同行坐标点沿用
        # 当前工具，与分行等价），合法参数/连写坐标
        # 切换，畸形选择降级 current=None 不沿用旧
        # 直径；坐标后选择延至下一点。
        # 多工具连写与 G 码前缀选择（Round SG）：此前
        # T1T2/T1 T2 选择序列参数校验不过降级 None
        # （且 T1T2 工具表侧移除 T1 条目，见 tool_re），
        # G90T1/G05T1 前缀连写 \bT 不匹配不切换、沿用
        # 旧直径。现行首可带 G 码前缀（G90/G05 等，
        # 可连写/空格），其后工具选择序列逐个校验
        # 参数（字母+有限数值，C 定义段不作选择），
        # 以末个工具为准与分行逐个选择等价；序列中
        # 任一段畸形整行降级 None 不沿用。坐标后选择
        # 序列（含 G 前缀/连写）延至下一点，同 SF 口径。
        # 行首 G 码序列（Round SI，见 zero_x 注释）：
        # G90/G91 modal 立即切换（末个为准），G93 待
        # 坐标判定（有坐标设零点为该坐标、无坐标设
        # 零点为当前点）；坐标后尾段 G 码 pending 至
        # 本点之后，与尾随选择同口径。
        leading_codes = [
            int(code) for code in re.findall(
                r"G(\d+)", re.match(
                    r"((?:G\d+\s*)+)", value,
                    re.IGNORECASE).group(1), re.IGNORECASE)
        ] if re.match(r"(?:G\d+\s*)+", value,
                      re.IGNORECASE) else []
        for code in leading_codes:
            if code == 90:
                incremental = False
            elif code == 91:
                incremental = True
        has_g93 = 93 in leading_codes
        pending_codes: list[int] = list(segment_codes)
        pending_tool: int | None = None
        has_pending_tool = False
        tail_parsed = False
        if has_coord:
            # 尾段 T/G 任意序+G04 注释尾（Round SJ，
            # SI 交叉验证）：此前尾段须 G 码在前，
            # X1Y2T1G91 的 G91 静默丢弃、次点不增量；
            # X1Y2G91G04note 注释尾使整尾不匹配丢
            # pending。现 G04 注释至行尾先剥，余段
            # 逐段认 G 码/工具段（任意序连写/空格），
            # 全段消费才 pending 至下一点，畸形尾段
            # 不猜（落回旧口径）。
            segment_re = re.compile(
                r"T\d+(?:\s*[A-BD-FH-SU-Z]\s*[+-]?"
                r"(?:\d+(?:\.\d*)?|\.\d+)"
                r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*"
                r"(?:\s*C\s*[+-]?(?:\d+(?:\.\d*)?"
                # 直径后畸形指数续段同 parse_tool_
                # sequence 口径（Round SU）：尾段/
                # 分隔前段 C1.1E -2 不作 E 参数。
                r"|\.\d+)(?:[eE][+-]?\d+|(?!(?:(?-i:e)\s|(?-i:E)\s+[+-])))"
                r"(?:\s*[A-BD-FH-SU-Z]\s*[+-]?"
                r"(?:\d+(?:\.\d*)?|\.\d+)"
                r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*)?",
                re.IGNORECASE)

            def parse_tail_segments(text):
                pos = 0
                codes: list[int] = []
                # 第二槽轴间段已收集模式码受保护
                # （Round TA）：此前第三槽 codes.clear()
                # 把第二槽端点轴间 G91/G93 一并清掉，
                # 与无第三槽时 pending（SZ）、第一端点
                # 轴间后接第二槽仍 pending 均不一致。
                # 现清码只清未保护段（槽前普通码维持
                # SS 不 pending 口径），轴间段码保留。
                protected = 0
                tool_text = ""
                ok = bool(text.strip())
                while ok and pos < len(text):
                    if text[pos].isspace():
                        pos += 1
                        continue
                    g_match = re.match(
                        r"G(\d+)", text[pos:], re.IGNORECASE)
                    if g_match:
                        pos += g_match.end()
                        if int(g_match.group(1)) == 85:
                            # 第二槽孔段不猜（Round SS）：
                            # 此前第二 G85 落尾段后轴
                            # token 使整尾不匹配，其后
                            # 合法工具/G 码一并触发 SR
                            # 畸形降级（..G85X4Y4T2 次
                            # 点直径 None、G91 丢失），
                            # 与第二槽单独出现不降级
                            # （SR pin）不一致。现 G85+
                            # 轴段整段跳过不入账，其后
                            # 合法段照常 pending，畸形
                            # 工具段仍降级；第二槽前已收
                            # 集模式码维持 SR 口径不
                            # pending（G91 在第二槽前不
                            # 切换，工具段照常 pending）。
                            del codes[protected:]
                            axis_skip = re.match(
                                r"(?:\s*[XY]\s*[+-]?"
                                r"(?:\d+(?:\.\d*)?|\.\d+)"
                                r"(?:[eE][+-]?\d*)?){0,2}",
                                text[pos:], re.IGNORECASE)
                            pos += axis_skip.end()
                            # 第二槽端点轴间段（Round SZ）：
                            # 此前跳段只认轴 token，第二槽
                            # 端点 X4G91Y4/G93/ZZG91 的轴
                            # 间段使整尾不匹配——无 T 段时
                            # 模式码静默丢弃（与第一端点
                            # 轴间 G91 pending、第二槽尾
                            # G91 pending 均不一致，序亦
                            # 倒置），前有合法 T 段时更误
                            # 触发畸形降级 None。现首轴后
                            # 段+第二轴延伸跳段（不跨下一
                            # G85）：合法工具/定义段
                            # pending/入表、模式码 pending
                            # 同第一端点口径，畸形工具段
                            # 仍降级，无 T 垃圾段忽略。
                            if len(re.findall(
                                    r"[XY](?=\s*[+-]?"
                                    r"(?:\d|\.\d))",
                                    axis_skip.group(0),
                                    re.IGNORECASE)) == 1:
                                ext = re.match(
                                    r"((?:(?![XY]\s*[+-]?"
                                    r"(?:\d|\.\d)"
                                    r"|G0*85(?!\d)).)+?)"
                                    r"([XY]\s*[+-]?(?:"
                                    r"\d+(?:\.\d*)?|\.\d+)"
                                    r"(?:[eE][+-]?\d*)?)",
                                    text[pos:], re.IGNORECASE)
                                if ext:
                                    segment = ext.group(1)
                                    pos += ext.end()
                                    if re.search(
                                            r"(?<![A-Za-z])T\d",
                                            segment,
                                            re.IGNORECASE):
                                        seg_ok, seg_codes, \
                                            seg_tool = \
                                            parse_tail_segments(
                                                segment)
                                        codes.extend(seg_codes)
                                        if seg_ok:
                                            tool_text += seg_tool
                                        else:
                                            ok = False
                                            break
                                    else:
                                        codes.extend(
                                            int(code) for code
                                            in re.findall(
                                                r"G(\d+)",
                                                segment,
                                                re.IGNORECASE))
                                    protected = len(codes)
                            continue
                        codes.append(int(g_match.group(1)))
                        continue
                    t_match = segment_re.match(text, pos)
                    if t_match and t_match.end() > pos:
                        tool_text += t_match.group(0)
                        pos = t_match.end()
                        # T 后 G 码与定义段连写（Round SM）：
                        # 此前尾段 X1Y1T2G91C1.1 的 G91 后
                        # C 定义段无段可归、整尾不匹配，
                        # 选择/增量 pending 一并静默丢弃，
                        # 与行首 T1G91C0.6（SL）不一致。
                        # 现工具段内 G 码逐个抽出，模式码
                        # pending、其余忽略（Round SO 多
                        # G 交错：此前只抽 G90/G91/G93，
                        # T2G05G91C1.1/T2G91G05C1.1 的
                        # 非模式 G 码使 C 续段无段可归、
                        # 整尾不匹配、G91 pending 静默
                        # 丢失，与 R 尾段任意 G 码 SN
                        # 口径不一致），其后参数/C 定义
                        # 续段并回工具段校验（定义段不
                        # 切换、选择段切换同
                        # parse_tool_sequence 口径）。
                        while True:
                            g_in = re.match(
                                r"\s*G(\d+)",
                                text[pos:], re.IGNORECASE)
                            if not g_in or int(
                                    g_in.group(1)) == 85:
                                # 第二槽前模式码统一不
                                # pending（Round ST，SS
                                # 交叉验证）：此前工具段
                                # 内 G 抽取吞 G85+轴段作
                                # 续段，T2G91G85/G91T2G85
                                # 的 G91 绕过第二槽清码生
                                # 效，与单独 G91G85 不
                                # pending（SS 口径）不对
                                # 称。现内层遇 G85 停、交
                                # 外层第二槽分支清码跳段，
                                # 工具段照常 pending。
                                break
                            codes.append(int(g_in.group(1)))
                            pos += g_in.end()
                            cont = re.match(
                                r"(?:\s*[A-BD-FH-SU-Z]\s*[+-]?"
                                r"(?:\d+(?:\.\d*)?|\.\d+)"
                                r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*"
                                r"(?:\s*C\s*[+-]?"
                                r"(?:\d+(?:\.\d*)?|\.\d+)"
                                r"(?:[eE][+-]?\d+|(?!(?:(?-i:e)\s|(?-i:E)\s+[+-])))"
                                r"(?:\s*[A-BD-FH-SU-Z]\s*[+-]?"
                                r"(?:\d+(?:\.\d*)?|\.\d+)"
                                r"(?:[eE][+-]?\d+)?(?!(?:(?-i:e)(?![+-]?\d)|(?-i:E)(?![+-]?\d|\s+(?:\d|\.\d)))))*)?",
                                text[pos:], re.IGNORECASE)
                            tool_text += cont.group(0)
                            pos += cont.end()
                        continue
                    ok = False
                return ok, codes, tool_text

            # R 中段畸形（Round SL）：此前坐标与 R 段
            # 之间垃圾中段（X10Y10 ZZ R2X5Y0）重复照常
            # 执行、pending 静默丢，与无空格形态
            # （ZZR 前瞻字母阻断 R 匹配、重复不认）
            # 不一致。现中段须全段为 T/G 序列才认重复，
            # 畸形中段重复整段不猜（基点照常入账，
            # 同畸形重复降级口径）。
            if (repeat_spec or slot_spec) \
                    and mid_tail.strip() and not (
                        parse_tail_segments(mid_tail)[0]):
                repeat_spec = None
                # 中段畸形连 G85 槽端点整段不猜（Round
                # SM，SL 交叉验证）：此前 X10Y10 ZZ
                # R2X5Y0G85X3Y3 重复段跳过、槽第二
                # 端点 (3,3) 仍入账幻影点。现中段畸形
                # 清 slot_spec，基点照常、槽端点不入。
                slot_spec = None
            mid_ok, mid_codes, mid_tool = (
                parse_tail_segments(mid_tail)
                if mid_tail.strip() else (True, [], ""))
            tail_text = value[coord_end:]
            tail_ok, codes, tool_text = parse_tail_segments(
                tail_text)
            if not tail_text.strip():
                tail_ok = True
            # 槽孔分隔前段合并（Round SS，见 slot_between
            # 注释）：G85 分隔符本身不入段，G 码已由
            # coord_codes 扫描计入不重复；合法工具段
            # pending 序在中段/尾段之前，畸形工具段
            # 清槽孔第二端点与重复整组不猜并降级
            # None（同 SR 畸形段口径）。
            between_ok, between_tool = True, ""
            if re.search(r"(?<![A-Za-z])T\d", slot_between,
                         re.IGNORECASE):
                between_ok, _between_codes, between_tool = \
                    parse_tail_segments(re.sub(
                        r"G0*85(?!\d)", "", slot_between,
                        flags=re.IGNORECASE))
                if not between_ok:
                    coord_specs = coord_specs[:1]
                    repeat_spec = None
                    slot_spec = None
            # 轴间工具段合并（Round SX，见 axis_between
            # 注释）：G 码已由 coord_codes 计入不重复；
            # 基点组段序在分隔前段之前、端点组段序在
            # 其后，合法段 pending，畸形段降级 None
            # （端点组畸形清第二端点，基点/重复照常
            # 同 R 偏移轴间畸形口径）。
            axis_ok = True
            axis_tool_pre = axis_tool_post = ""
            axis_between_text = ""
            for group_index, segment in axis_between:
                if not re.search(
                        r"(?<![A-Za-z])T\d", segment,
                        re.IGNORECASE):
                    continue
                axis_between_text += segment
                seg_ok, _seg_codes, seg_tool = \
                    parse_tail_segments(segment)
                if not seg_ok:
                    axis_ok = False
                    if group_index > 0:
                        coord_specs = coord_specs[:1]
                        # R 槽端点轴间畸形段清槽（Round
                        # SY）：基点/重复照常同 R 偏移
                        # 轴间畸形口径，端点不入账。
                        slot_spec = None
                elif group_index > 0:
                    axis_tool_post += seg_tool
                else:
                    axis_tool_pre += seg_tool
            tool_text = (axis_tool_pre + between_tool
                         + axis_tool_post + mid_tool
                         + tool_text)
            codes = mid_codes + codes
            valid, selected = (
                parse_tool_sequence(tool_text)
                if tool_text else (True, None))
            if axis_ok and between_ok and mid_ok \
                    and tail_ok and valid \
                    and (codes or tool_text):
                tail_parsed = True
                pending_codes = (
                    coord_codes + mid_codes
                    + repeat_codes
                    + codes[len(mid_codes):])
                if selected is not None:
                    pending_tool = selected
                    has_pending_tool = True
            # 降级判定词界（Round SS，SR 交叉验证）：
            # 垃圾尾内嵌 T+数字（X1Y1ABT2）此前误触
            # 发畸形工具降级 None，内嵌 T 非工具段起
            # 点；现 (?<![A-Za-z])T\d 才判工具段，
            # 空格/行首 T 段畸形仍降级。
            elif re.search(
                    r"(?<![A-Za-z])T\d",
                    axis_between_text + slot_between
                    + mid_tail + tail_text,
                    re.IGNORECASE) and not (
                    axis_ok and between_ok and mid_ok
                    and tail_ok and valid):
                # 中段/尾段畸形工具段降级（Round SR）：
                # 此前尾段选择参数指数符号空格
                # （X1Y1T2S 1e -2，SQ 同族）/垃圾尾
                # （X1Y1T2XYZ）整尾不匹配，pending
                # 选择静默丢弃、次点沿用旧工具直径，
                # 与同选择独立成行（T2S 1e -2/T2XYZ
                # 整行降级 None）及工具表移除条目不
                # 一致；R 尾段（..R2X5Y0T2S 1e -2）/
                # 中段（..T2S 1e -2R..，重复已清）同。
                # 现畸形工具段 pending 降级 None 不沿
                # 用旧直径，畸形段前已消费的模式码按
                # 文本序 pending（X1Y1G91T2XYZ 次点
                # 增量、直径 None，与行首 G91 后畸形
                # 选择同口径），畸形段后内容不猜；
                # 无工具段的畸形尾（第二 G85 槽等）
                # 维持旧口径不降级。
                tail_parsed = True
                pending_codes = (
                    coord_codes + mid_codes
                    + repeat_codes
                    + codes[len(mid_codes):])
                pending_tool = None
                has_pending_tool = True

        def apply_pending_codes() -> None:
            nonlocal incremental, zero_x, zero_y
            for code in pending_codes:
                if code == 90:
                    incremental = False
                elif code == 91:
                    incremental = True
                elif code == 93:
                    zero_x, zero_y = last_x, last_y

        start_tool = re.match(
            r"(?:G\d+\s*)*(T\d+.*)$", value, re.IGNORECASE)
        if start_tool:
            # 定义段连写（Round SH，见 parse_tool_
            # sequence）：纯定义行不切换（SF 口径），
            # 选择+定义/定义+选择以末个选择段为准，
            # 畸形序列整行降级 None。
            rest = start_tool.group(1)
            rest_coord = axis_re.search(rest)
            pre = rest[:rest_coord.start()] if rest_coord else rest
            # 选择段后 G 码（Round SL）：T1G93X10Y10/
            # T1G91X1Y1 此前 G 码被当工具参数吞，零点/
            # 增量不生效、坐标当普通点入账。现 pre 中
            # G90/G91/G93 逐个抽出（序列合法才生效，
            # 畸形选择整行降级不猜），90/91 立即切换、
            # 93 待坐标判定，与行首 G 码序列同口径。
            # 非模式 G 码同剥（Round SO）：此前只剥
            # 模式码，T2G05C1.1/T2G85C1.1/T2G05 选择/
            # 定义行序列校验不过、当前工具降级 None
            # 次点直径丢失，工具表却已入表，与尾段
            # 任意 G 码（SN/SO）口径不一致。现 pre
            # 全 G 码经 strip_g_codes 剥除再校验，
            # 模式码生效口径不变，畸形尾仍降级。
            pre_codes = [
                int(code) for code in re.findall(
                    r"G(90|91|93)(?!\d)",
                    pre, re.IGNORECASE)]
            pre_clean = strip_g_codes(pre)
            valid, selected = parse_tool_sequence(pre_clean.strip())
            if not valid:
                current_tool = None
            else:
                for code in pre_codes:
                    if code == 90:
                        incremental = False
                    elif code == 91:
                        incremental = True
                    elif code == 93:
                        has_g93 = True
                if selected is not None:
                    current_tool = selected
        elif not start_tool and not tail_parsed:
            # 非行首选择：坐标前裸 T（既有口径）或坐标
            # 后选择序列 pending。坐标后尾段须为可选
            # G 前缀+工具序列（参数同校验），畸形尾段
            # 不猜、不切换。
            tm = re.search(r"\bT(\d+)\b", value, re.IGNORECASE)
            tail = value[coord_end:] if has_coord else ""
            tail_tool = re.fullmatch(
                r"\s*(?:G\d+\s*)*(T\d+.*)",
                tail, re.IGNORECASE) if tail.strip() else None
            tail_valid, tail_selected = (
                parse_tool_sequence(tail_tool.group(1).strip())
                if tail_tool else (False, None))
            if tail_valid and tail_selected is not None:
                pending_tool = tail_selected
                has_pending_tool = True
            elif tm:
                try:
                    selected = int(tm.group(1))
                except ValueError:
                    selected = None
                if has_coord and tm.start() > coord_start:
                    pending_tool = selected
                    has_pending_tool = True
                else:
                    current_tool = selected
        if not has_coord:
            # G93 无坐标行（Round SI）：当前点为零点；
            # 裸轴残坐标不设零（Round SJ，SI 交叉
            # 验证）：G93X/G93Y- 无数字此前被判无
            # 坐标设零，残坐标不猜、零点不变。
            if has_g93 and not re.search(
                    r"[XY](?!\s*[+-]?(?:\d|\.\d))",
                    re.sub(r"^(?:G\d+\s*)+", "", value,
                           flags=re.IGNORECASE),
                    re.IGNORECASE):
                zero_x, zero_y = last_x, last_y
            if has_pending_tool:
                current_tool = pending_tool
            continue

        def resolve_spec(spec, base_x, base_y):
            # 单轴继承（Round SJ，见 coord_specs 注释）：
            # 指定轴换算/有限/判界同成对口径（英制换算
            # 后判界 RT、含界合法、不完整指数 RQ 整点
            # 跳过）；未指定轴绝对口径继承基点、增量
            # 口径增量零。累加超界整点跳过基点不更新。
            values = {}
            for axis, raw in spec.items():
                try:
                    number = float(raw)
                except ValueError:
                    return None
                if not math.isfinite(number):
                    return None
                if not metric:
                    number /= 25.4
                if abs(number) > _COORDINATE_BOUND:
                    return None
                values[axis] = number
            if incremental:
                abs_x = base_x + values.get("X", 0.0)
                abs_y = base_y + values.get("Y", 0.0)
            else:
                abs_x = values.get("X", base_x)
                abs_y = values.get("Y", base_y)
            if abs(abs_x) > _COORDINATE_BOUND \
                    or abs(abs_y) > _COORDINATE_BOUND:
                return None
            return abs_x, abs_y

        resolved: list[tuple[float, float]] = []
        base_x, base_y = last_x, last_y
        for spec in coord_specs:
            point = resolve_spec(spec, base_x, base_y)
            if point is None:
                resolved = []
                break
            resolved.append(point)
            base_x, base_y = point
        if slot_malformed or (
                slot_spec is not None and len(coord_specs) > 1):
            # R 后 G85 端点重复轴/已有槽孔再叠 G85：
            # 整槽跳过不猜（Round SL 定版）。
            resolved = []
        elif slot_spec is not None and not coord_specs:
            # 无坐标 R+G85：当前点为槽首端点整组重复。
            resolved = [(last_x, last_y)]
            slot_point = resolve_spec(slot_spec, last_x, last_y)
            if slot_point is None:
                resolved = []
            else:
                resolved.append(slot_point)
                base_x, base_y = slot_point
        elif slot_spec is not None and resolved:
            slot_point = resolve_spec(slot_spec, base_x, base_y)
            if slot_point is None:
                resolved = []
            else:
                resolved.append(slot_point)
                base_x, base_y = slot_point
        if has_g93:
            # G93 零点行（Round SH/SJ）：首组坐标（单轴
            # 继承）设零点不入点，槽孔/重复余段不猜；
            # 畸形坐标不设零。尾随 pending 照常延后。
            if resolved:
                zero_x, zero_y = resolved[0]
                last_x, last_y = resolved[0]
            elif not coord_specs:
                # G93+R 无坐标行（Round SL）：此前
                # G93R2X5Y0 重复与设零一并丢弃。现同
                # G93 无坐标口径以当前点为零点，重复
                # 段不猜不执行。
                zero_x, zero_y = last_x, last_y
            apply_pending_codes()
            if has_pending_tool:
                current_tool = pending_tool
            continue
        if repeat_spec and (resolved or not coord_specs):
            # R 重复（Round SJ）：步距恒为增量（与
            # G90/G91 无关），单轴步距另一轴零；步距
            # 畸形整段跳过，累加超界止于界内末点。
            count, offsets = repeat_spec
            step = {}
            valid_step = True
            for axis, raw in offsets.items():
                try:
                    number = float(raw)
                except ValueError:
                    valid_step = False
                    break
                if not math.isfinite(number):
                    valid_step = False
                    break
                if not metric:
                    number /= 25.4
                step[axis] = number
            if valid_step:
                # R+G85 槽孔整组重复（Round SK）：此前
                # 只以第二端点为基逐个累加，重复槽孔
                # 首端点丢失、点列错位。现本行全部端点
                # （槽孔两端/单点/无坐标行当前点）为一
                # 组逐轮同偏移，任一端点超界整组止于
                # 界内末组。G91 下基点已增量解析、步距
                # 恒增量，组合口径 pin 住。
                base_points = list(resolved) or [(base_x, base_y)]
                for iteration in range(1, count + 1):
                    candidates = [
                        (x + iteration * step.get("X", 0.0),
                         y + iteration * step.get("Y", 0.0))
                        for x, y in base_points
                    ]
                    if any(
                            abs(cand_x) > _COORDINATE_BOUND
                            or abs(cand_y) > _COORDINATE_BOUND
                            for cand_x, cand_y in candidates):
                        break
                    resolved.extend(candidates)
                    base_x, base_y = candidates[-1]
        diameter = tools.get(current_tool)
        # route 模式码（Round TQ）：本行 G01/G02/G03
        # 进给、G00 定位、G05 回钻孔；末个为准 modal。
        for route_match in re.finditer(
                r"(?<![A-Za-z])G0?([0-35])(?!\d)", value,
                re.IGNORECASE):
            route_feed = route_match.group(1) in ("1", "2", "3")
            route_arc = int(route_match.group(1)) \
                if route_match.group(1) in ("2", "3") else None
        emitted: list[DrillPoint] = []
        for abs_x, abs_y in resolved:
            point = DrillPoint(
                abs_x - zero_x, abs_y - zero_y,
                diameter, source)
            points.append(point)
            emitted.append(point)
        if (slot_spec is not None or re.search(
                r"(?<![A-Za-z])G0*85(?!\d)", value,
                re.IGNORECASE)) and len(emitted) >= 2 \
                and len(emitted) % 2 == 0:
            # G85 槽两端互记伙伴（R 整组重复逐组配对）。
            for index in range(0, len(emitted), 2):
                first, second = emitted[index], emitted[index + 1]
                first.segment_to = (second.x, second.y)
                second.segment_to = (first.x, first.y)
                # segment_to 覆写清旧弧采样（Round TT，
                # TR 交叉残留）：前段弧的 segment_via
                # 残留会把新段折线展开成幻影几何。
                first.segment_via = ()
                second.segment_via = ()
        elif route_feed and emitted:
            # route 进给段：首点与前一点、行内逐点成段。
            chain = ([points[-len(emitted) - 1]]
                     if len(points) > len(emitted) else []) + emitted
            for first, second in zip(chain, chain[1:]):
                first.segment_to = (second.x, second.y)
                second.segment_to = (first.x, first.y)
                # 同上（Round TT）：弧段后接直线段时
                # 中间点 segment_to 已覆写、旧弧采样
                # 须清；本段为弧时下方重新采样赋值。
                first.segment_via = ()
                second.segment_via = ()
                if route_arc in (2, 3) and second is emitted[-1]:
                    # G02/G03 弧段采样（Round TR）：I/J
                    # 为起点到圆心偏移；无 I/J 退弦口径
                    # 不猜圆心。采样弦高上限同 check3
                    # 0.02 mil、封顶 8192。
                    ij = {}
                    for axis, raw in re.findall(
                            r"([IJ])\s*([+-]?(?:\d+(?:\.\d*)?"
                            r"|\.\d+)(?:[eE][+-]?\d+)?)",
                            value, re.IGNORECASE):
                        try:
                            number = float(raw)
                        except ValueError:
                            continue
                        if math.isfinite(number):
                            ij[axis.upper()] = number \
                                if metric else number / 25.4
                    if "I" in ij and "J" in ij:
                        cx = first.x + ij["I"]
                        cy = first.y + ij["J"]
                        radius = math.hypot(
                            first.x - cx, first.y - cy)
                        if radius > 0:
                            start_angle = math.atan2(
                                first.y - cy, first.x - cx)
                            end_angle = math.atan2(
                                second.y - cy, second.x - cx)
                            sweep = end_angle - start_angle
                            if route_arc == 2:
                                while sweep >= 0:
                                    sweep -= 2 * math.pi
                            else:
                                while sweep <= 0:
                                    sweep += 2 * math.pi
                            sagitta = 0.02 * 0.0254
                            steps = 8
                            if radius > sagitta:
                                seg = 2.0 * math.acos(max(
                                    -1.0,
                                    1.0 - sagitta / radius))
                                if seg > 0:
                                    steps = max(steps, int(
                                        math.ceil(
                                            abs(sweep) / seg)))
                            steps = min(steps, 8192)
                            via = tuple(
                                (cx + radius * math.cos(
                                    start_angle
                                    + sweep * i / steps),
                                 cy + radius * math.sin(
                                    start_angle
                                    + sweep * i / steps))
                                for i in range(1, steps))
                            first.segment_via = via
                            second.segment_via = tuple(
                                reversed(via))
        if resolved:
            last_x, last_y = resolved[-1]
        apply_pending_codes()
        if has_pending_tool:
            current_tool = pending_tool
    return points


def _dedupe_drill_points(points: Iterable[DrillPoint]) -> list[DrillPoint]:
    seen: set[tuple[float, float, float | None]] = set()
    out: list[DrillPoint] = []
    for point in points:
        diameter = None if point.diameter is None else round(point.diameter, 6)
        key = (round(point.x, 6), round(point.y, 6), diameter)
        if key in seen:
            continue
        seen.add(key)
        out.append(point)
    return out


def _zip_has_package_content(names: Sequence[str]) -> bool:
    return any(_is_gerber_candidate(name) or _is_drill_name(name)
               for name in names)


def _pick_zip(directory: Path) -> tuple[Path | None, int]:
    """选生产包 zip，返回 (选中包, 被丢弃的有内容 zip 数)。

    只含底铜/钻孔的 zip 与散装顶层并存时散装胜出（顶层是
    主对账面），但 zip 里的底铜/钻孔此前静默丢弃、无任何
    披露（Round TI，TH 交叉残留）；多 zip 时未选中者同理。
    现丢弃计数由调用方进 ``package_notes`` 动态键披露，
    不静默。无内容 zip（说明包/空包）丢弃不计数。
    """
    if directory.is_file() and directory.suffix.lower() == ".zip":
        return directory, 0
    readable: list[tuple[Path, bool]] = []
    chosen: Path | None = None
    for path in sorted(p for p in directory.rglob("*.zip") if p.is_file()):
        try:
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
        except (OSError, zipfile.BadZipFile):
            # 损坏 zip 跳过（Round TH）：此前全损坏时回退 zips[0]，
            # 下游无守卫打开裸崩 BadZipFile，连散装 Gerber 一并陪葬。
            continue
        if chosen is None and any(
                _top_gerber_rank(name) is not None for name in names):
            chosen = path
            continue
        readable.append((path, _zip_has_package_content(names)))
    if chosen is not None:
        return chosen, sum(1 for _p, has in readable if has)
    if not readable:
        return None, 0
    # 无顶层 Gerber 的 zip 不压过散装顶层（Round TH）：此前
    # readme.zip 在场即整包只读 zip，散装顶层静默丢失。
    if any(
            p.is_file() and _top_gerber_rank(p.name) is not None
            for p in directory.rglob("*")):
        return None, sum(1 for _p, has in readable if has)
    return readable[0][0], sum(
        1 for _p, has in readable[1:] if has)


def _normalize_layer_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.casefold())


def _is_copper_layer_file(name: str, layer_name: str) -> bool:
    # Round TH：只看 basename；.gtl/.gbl 扩展名无歧义铜皮，敏感
    # 子串（maskless 等）不再误杀；.g<数字> 是内层铜皮扩展名，
    # 无 Layer 头时此前整层静默丢弃，现按铜皮入账（层映射不到
    # 源工程时走既有 unmapped 披露），Layer 头明确非铜皮才排除。
    base = _member_base(name)
    if base.endswith((".drl", ".json", ".txt", ".7z")):
        return False
    if base.endswith((".gtl", ".gbl")):
        return True
    norm = _normalize_layer_name(layer_name)
    copper_norm = (
        norm in ("toplayer", "bottomlayer", "top", "bottom")
        or norm.startswith("inner")
        or "copper" in norm
    )
    if re.search(r"\.g\d+$", base):
        # 敏感子串先于 .g<数字> 扩展名（Round TI，TH 交叉残留）：
        # silk_g1.g2 无 Layer 头此前按内层铜皮入账；Layer 头
        # 明确铜皮（copper_norm）仍优先，文件名敏感词只在
        # 无头/非铜头时排除。
        if copper_norm:
            return True
        if any(tag in base for tag in _SENSITIVE_LAYER_TAGS):
            return False
        return not norm
    if any(tag in base for tag in _SENSITIVE_LAYER_TAGS):
        return False
    if base.endswith(".gbr"):
        if copper_norm:
            return True
        return ("top" in base or "bottom" in base) and "layer" in base
    return norm in ("toplayer", "bottomlayer") or "copper" in norm or bool(
        re.match(r"^inner\d+$", norm)
    )


def _is_gerber_candidate(name: str) -> bool:
    """粗筛可能是 Gerber 的成员/文件名，避免把二进制、说明文件送去解析。"""
    base = _member_base(name)
    if base.endswith((".drl", ".json", ".txt", ".7z")):
        return False
    if base.endswith((".gtl", ".gbl")) or re.search(r"\.g\d+$", base):
        return True
    if any(tag in base for tag in _SENSITIVE_LAYER_TAGS):
        return False
    if base.endswith(".gbr"):
        return True
    return "copper" in base or (
        ("top" in base or "bottom" in base or "inner" in base) and "layer" in base
    )


# 单成员解压上限（Round TH）：zip 炸弹成员此前整段读入内存无界；
# 超限成员跳过并计数披露，不静默截断解析。
_MAX_PACKAGE_MEMBER_BYTES = 256 * 1024 * 1024

_DRILL_EXTENSIONS = (".drl", ".nc", ".xln", ".exc")


def _is_drill_name(name: str) -> bool:
    return _member_base(name).endswith(_DRILL_EXTENSIONS)


def _looks_like_excellon(text: str) -> bool:
    """``.txt`` 钻孔（Altium 导出）内容嗅探：M48 头或 FILE_FORMAT 注释。"""
    for line in text.splitlines()[:20]:
        stripped = line.strip().upper()
        if stripped.startswith("M48") or "FILE_FORMAT" in stripped:
            return True
        if stripped and not stripped.startswith(";"):
            return False
    return False


def _copper_layer_identity(entry: dict) -> str:
    """铜层文件身份键（Round TL 重复层披露用）。

    Layer 头名归一优先；无头时按扩展名类（.gtl 顶/.gbl 底/
    .g<数字> 内层号）。两个文件同身份即重复层：此前
    copy_Gerber_TopLayer.GTL 与真顶层并存静默入账，下游
    两层同映射源顶层、哪份为准无披露。
    """
    norm = _normalize_layer_name(str(entry.get("layer_name") or ""))
    if norm:
        return f"name:{norm}"
    base = _member_base(str(entry.get("member") or ""))
    if base.endswith(".gtl"):
        return "ext:top"
    if base.endswith(".gbl"):
        return "ext:bottom"
    match = re.search(r"\.g(\d+)$", base)
    if match:
        return f"ext:inner{match.group(1)}"
    return f"file:{base}"


def _count_duplicate_copper_layers(
        copper_layers: list[dict], notes: dict[str, int]) -> None:
    seen: set[str] = set()
    for entry in copper_layers:
        identity = _copper_layer_identity(entry)
        if identity in seen:
            notes["duplicate_copper_layer_count"] = \
                notes.get("duplicate_copper_layer_count", 0) + 1
        seen.add(identity)


def _read_gerber_package(production_dir: Path) -> dict:
    """返回顶层 Gerber、全部铜皮层 Gerber、钻孔点、文件清单与来源描述。

    包面畸形只计数披露（``package_notes`` 动态键，非零才进
    coverage，Round TH）：重复成员、嵌套 zip、超大成员、不可读
    成员（CRC 损坏/加密/不支持压缩）、解析失败候选、非铜皮候选。
    """
    drill_points: list[DrillPoint] = []
    drill_files: list[str] = []
    copper_layers: list[dict] = []
    notes: dict[str, int] = {}

    def bump(key: str) -> None:
        notes[key] = notes.get(key, 0) + 1

    archive, discarded_zips = _pick_zip(production_dir)
    if discarded_zips:
        notes["discarded_package_zip_count"] = discarded_zips
    if archive is not None:
        with zipfile.ZipFile(archive) as loaded:
            infos: dict[str, zipfile.ZipInfo] = {}
            names: list[str] = []
            for info in loaded.infolist():
                if info.filename.endswith("/"):
                    continue
                if info.filename in infos:
                    # 重复成员：read() 取末条，此前同名解析两遍、
                    # 铜皮层/钻孔清单双记。现只入账一次并计数。
                    bump("duplicate_zip_member_count")
                else:
                    names.append(info.filename)
                infos[info.filename] = info
            for name in names:
                if _member_base(name).endswith(".zip"):
                    bump("nested_zip_member_count")

            def member_text(name: str) -> str | None:
                if infos[name].file_size > _MAX_PACKAGE_MEMBER_BYTES:
                    bump("oversized_package_member_count")
                    return None
                try:
                    return _zip_member_text(loaded, name)
                except (OSError, EOFError, RuntimeError, NotImplementedError,
                        zipfile.BadZipFile):
                    bump("unreadable_package_member_count")
                    return None

            candidates = [name for name in names if _is_gerber_candidate(name)]
            texts = {name: member_text(name) for name in candidates}
            top_name = _pick_top_name(
                [name for name in candidates if texts[name] is not None])
            top = None
            if top_name is not None:
                try:
                    top = parse_gerber(
                        texts[top_name] or "", f"{archive.name}::{top_name}")
                except Exception:
                    bump("unparseable_gerber_candidate_count")
                    top_name = None
            for name in candidates:
                text = texts[name]
                if text is None:
                    continue
                try:
                    layer = parse_gerber(text, f"{archive.name}::{name}")
                except Exception:
                    bump("unparseable_gerber_candidate_count")
                    continue
                if not _is_copper_layer_file(name, layer.layer_name):
                    bump("non_copper_gerber_candidate_count")
                    continue
                copper_layers.append(
                    {
                        "file": f"{archive.name}::{name}",
                        "member": name,
                        "layer": layer,
                        "layer_name": layer.layer_name,
                    }
                )
            for name in names:
                if _is_drill_name(name):
                    text = member_text(name)
                    if text is None:
                        continue
                    drill_files.append(name)
                    drill_points.extend(_parse_drill_text(text, name))
                elif _member_base(name).endswith(".txt"):
                    text = member_text(name)
                    if text is not None and _looks_like_excellon(text):
                        drill_files.append(name)
                        drill_points.extend(_parse_drill_text(text, name))
            gerber_files = [name for name in names if _top_gerber_rank(name) is not None]
            _count_duplicate_copper_layers(copper_layers, notes)
            return {
                "top": top,
                "copper_layers": copper_layers,
                "drill_points": _dedupe_drill_points(drill_points),
                "drill_files": drill_files,
                "gerber_files": gerber_files,
                "gerber_source": str(archive),
                "archive": str(archive),
                "top_source": f"{archive.name}::{top_name}" if top_name else "",
                "package_notes": notes,
            }

    candidates = sorted(
        p for p in production_dir.rglob("*")
        if p.is_file() and _top_gerber_rank(p.name) is not None
    )
    top = None
    top_source = ""
    for top_path in sorted(
            candidates, key=lambda p: (_top_gerber_rank(p.name) or 99, str(p))):
        try:
            if top_path.stat().st_size > _MAX_PACKAGE_MEMBER_BYTES:
                bump("oversized_package_member_count")
                continue
            top = parse_gerber(
                top_path.read_text(encoding="latin-1", errors="replace"),
                str(top_path))
        except OSError:
            bump("unreadable_package_member_count")
            continue
        except Exception:
            bump("unparseable_gerber_candidate_count")
            continue
        top_source = str(top_path)
        break
    for path in sorted(
        p for p in production_dir.rglob("*")
        if p.is_file() and _is_gerber_candidate(p.name)
    ):
        try:
            if path.stat().st_size > _MAX_PACKAGE_MEMBER_BYTES:
                bump("oversized_package_member_count")
                continue
            text = path.read_text(encoding="latin-1", errors="replace")
            layer = parse_gerber(text, str(path))
        except OSError:
            bump("unreadable_package_member_count")
            continue
        except Exception:
            bump("unparseable_gerber_candidate_count")
            continue
        if _is_copper_layer_file(path.name, layer.layer_name):
            copper_layers.append(
                {
                    "file": str(path),
                    "member": path.name,
                    "layer": layer,
                    "layer_name": layer.layer_name,
                }
            )
        else:
            bump("non_copper_gerber_candidate_count")
    for path in sorted(
        p for p in production_dir.rglob("*")
        if p.is_file() and (_is_drill_name(p.name) or p.suffix.lower() == ".txt")
    ):
        try:
            if path.stat().st_size > _MAX_PACKAGE_MEMBER_BYTES:
                bump("oversized_package_member_count")
                continue
            text = path.read_text(encoding="latin-1", errors="replace")
        except OSError:
            bump("unreadable_package_member_count")
            continue
        if _is_drill_name(path.name) or _looks_like_excellon(text):
            drill_files.append(path.name)
            drill_points.extend(_parse_drill_text(text, path.name))
    _count_duplicate_copper_layers(copper_layers, notes)
    return {
        "top": top,
        "copper_layers": copper_layers,
        "drill_points": _dedupe_drill_points(drill_points),
        "drill_files": drill_files,
        "gerber_files": [p.name for p in candidates],
        "gerber_source": str(production_dir),
        "archive": None,
        "top_source": top_source,
        "package_notes": notes,
    }


# ---------------------------------------------------------------------------
# 匹配与检查入口
# ---------------------------------------------------------------------------


def _nearest_candidate(
    point: Point, candidates: Sequence[Point]
) -> tuple[int, float]:
    best_index = -1
    best_distance = math.inf
    for index, candidate in enumerate(candidates):
        dx = point[0] - candidate[0]
        dy = point[1] - candidate[1]
        distance = math.hypot(dx, dy)
        if distance < best_distance:
            best_index = index
            best_distance = distance
    return best_index, best_distance


def _dedupe_points(points: Iterable[Point]) -> list[Point]:
    seen: set[tuple[float, float]] = set()
    out: list[Point] = []
    for point in points:
        key = (round(point[0], 6), round(point[1], 6))
        if key in seen:
            continue
        seen.add(key)
        out.append(point)
    return out


def _bbox(points: Iterable[Point]) -> list[float] | None:
    sources = list(points)
    if not sources:
        return None
    xs = [point[0] for point in sources]
    ys = [point[1] for point in sources]
    return [round(min(xs), 6), round(min(ys), 6), round(max(xs), 6), round(max(ys), 6)]


def _is_copper_source_layer(info: dict[str, str]) -> bool:
    layer_type = info.get("layerType", "").casefold()
    if layer_type in ("top", "bottom"):
        return True
    if layer_type.startswith("inner"):
        return True
    if layer_type == "signal":
        norm = _normalize_layer_name(info.get("layerName", ""))
        return norm.startswith("inner")
    return False


def _copper_layer_label(info: dict[str, str] | None, fallback: str = "") -> str:
    if info:
        layer_type = info.get("layerType", "").casefold()
        if layer_type == "top":
            return "顶层"
        if layer_type == "bottom":
            return "底层"
        name = info.get("layerName", "")
        if name:
            return f"内层({name})"
    return fallback


def _map_copper_layer(
    model: PcbModel, layer: GerberLayer
) -> tuple[str | None, dict[str, str] | None, str, str]:
    header_norm = _normalize_layer_name(layer.layer_name)
    if not header_norm:
        return None, None, "", "Gerber header 无 G04 Layer: 名称，无法映射"
    for layer_id, info in model.layers.items():
        if not _is_copper_source_layer(info):
            continue
        if _normalize_layer_name(info.get("layerName", "")) == header_norm:
            return (
                layer_id,
                info,
                f"gerber G04 Layer '{layer.layer_name}' == source LAYER[{layer_id}].layerName '{info.get('layerName', '')}'",
                "",
            )
    # top/bottom 类型回退（Round UT）：KiCad 源层名
    # F.Cu/B.Cu 与 Gerber 头 TopLayer/BottomLayer
    # 名字永不相等，名字匹配失败后按层类型映射
    # （头归一化为 toplayer/top/fcu 或 bottom
    # 同类时），证据明示类型映射不冒充名字相等。
    header_type = {
        "toplayer": "top", "top": "top", "fcu": "top",
        "bottomlayer": "bottom", "bottom": "bottom",
        "bcu": "bottom",
    }.get(header_norm)
    if header_type is not None:
        for layer_id, info in model.layers.items():
            # 仅源层名确为 KiCad F.Cu/B.Cu 时类型
            # 映射：畸形 layerName 已计数置空者不
            # 得借类型映射复活（既有 pin 口径）。
            # 类型与层名绑定（Round UU，UT 交叉
            # 残留）：top 只绑 fcu、bottom 只绑
            # bcu，此前任一 KiCad 层名皆可借对方
            # 类型映射（B.Cu 标 top 时 TopLayer
            # 头误映射到底层）。
            if info.get("layerType", "").casefold() == header_type \
                    and _normalize_layer_name(
                        info.get("layerName", "")) == (
                        "fcu" if header_type == "top"
                        else "bcu"):
                return (
                    layer_id,
                    info,
                    f"gerber G04 Layer '{layer.layer_name}' "
                    f"按层类型映射 source LAYER[{layer_id}]"
                    f".layerType '{header_type}'",
                    "",
                )
    return None, None, "", f"Gerber Layer 头 '{layer.layer_name}' 未匹配到源工程铜皮层记录"


def _top_layer_summary(layer: GerberLayer | None) -> dict[str, object]:
    if layer is None:
        return {
            "available": False,
            "pad_strokes": 0,
            "pad_endpoints": 0,
            "via_points": 0,
            "track_segments": 0,
        }
    points: list[Point] = list(layer.pad_endpoints) + list(layer.via_points)
    for first, second in layer.track_segments:
        points.extend((first, second))
    # 绘制段端点本就是 legacy 段端点的子集（零差 bbox 不变）；
    # step-repeat 展开实例段（Round NQ）只在 drawn 集里，
    # 其端点须进 bbox，legacy 计数口径不变。
    for segment in layer.drawn_track_segments:
        points.extend((segment.start, segment.end))
    # 弧线中间采样点只进 bbox（Round NE），counts 不含采样点。
    points.extend(layer.arc_bbox_points)
    # 宏/%AB flash 展开铜皮角点进 bbox（Round TO）：
    # 此前只进 flash 中心，偏移图元铜皮落在 bbox 外。
    points.extend(layer.aperture_geometry_bbox_points)
    # flash 中心进 bbox（Round TQ，TO 交叉残留）：
    # 无区段头/定义前 flash 不进 pad 端点，此前
    # bbox 整段缺失（None）；中心本就是铜皮位置。
    # clear 极性 flash 中心不进 bbox（Round TR，TQ
    # 交叉残留）：清除图元不是铜皮，此前远处 clear
    # flash 把 bbox 拉大。
    points.extend(
        point for point, _code, clear in layer.flash_operations
        if not clear)
    summary: dict[str, object] = {
        "available": True,
        "file": layer.display_name,
        "units": layer.units,
        "decimal_places": layer.decimal_places,
        "apertures": {
            str(key): value for key, value in sorted(layer.apertures.items())
        },
        "pad_section_present": layer.pad_section_present,
        "counts": {
            "pad_strokes": len(layer.pad_strokes),
            "pad_endpoints": len(layer.pad_endpoints),
            "via_points": len(layer.via_points),
            "track_segments": len(layer.track_segments),
        },
        "bbox_mm": _bbox(points),
    }
    if layer.expanded_aperture_flash_count:
        summary["counts"]["expanded_aperture_geometry_flashes"] = \
            layer.expanded_aperture_flash_count
    if layer.unreconciled_counts:
        # 仅在包内确有 region/clear/step-repeat/outline stroke 时出现，避免无此类
        # 图元的包报告 schema 无谓变化；出现即表示已计数、未对账。
        summary["unreconciled_counts"] = layer.unreconciled_counts
    pitch_summary = layer.step_repeat_pitch_summary_mm
    if pitch_summary is not None:
        # 格式良好 step-repeat 块的 pitch 范围（Round NO），仅披露。
        summary["step_repeat_pitch_mm"] = pitch_summary
    return summary


def _append_finding(
    findings: list[Finding],
    kind: str,
    message: str,
    designator: str | None = None,
    *,
    net: str | None = None,
    x: float | None = None,
    y: float | None = None,
    detail: dict | None = None,
) -> None:
    findings.append(
        Finding(
            kind=kind,
            message=message,
            net=net or None,
            x=x,
            y=y,
            detail=detail or {},
        )
    )


def _designator_component(model: PcbModel) -> dict[str, ComponentSource]:
    return {component.designator: component for component in model.components.values()}


def _match_designators(
    external_ids: Sequence[str], source_ids: set[str]
) -> tuple[dict[str, str], list[str], list[str]]:
    """外部位号（BOM/PnP）与源工程位号配对（Round TL）。

    此前精确集合差：BOM 写 r1、源工程 R1 时同时报
    BOM_DEVICE_MISSING + BOM_DEVICE_EXTRA 双假，与 check2
    位号 casefold 配对口径分裂。现精确优先、casefold 兜底
    （与 TK 参照查找同口径）；同一源位号只被消费一次，
    后到的大小写变体按 EXTRA 返回（重复已在 parse 计数
    披露）。返回 (外部→源映射, 未匹配外部, 未匹配源)。
    """
    # 源位号 casefold 冲突（Round TM，TL 交叉残留）：源工程
    # 同时有 AB1 与 ab1 时，外部 Ab1 此前经 setdefault 静默
    # 命中排序首个。与 check2 参照冲突同口径：冲突组 fold
    # 查找不猜（外部变体按 EXTRA、源位号按 MISSING 披露），
    # 精确命中不受影响；冲突计数进 coverage 动态键
    # source_designator_casefold_conflicts（语义：每冲突组
    # 超出首个的变体数，AB1/ab1/Ab1 计 2）。
    by_casefold: dict[str, str | None] = {}
    for source_id in sorted(source_ids):
        fold = source_id.casefold()
        by_casefold[fold] = source_id if fold not in by_casefold \
            else None
    matched: dict[str, str] = {}
    consumed: set[str] = set()
    extra: list[str] = []
    for external_id in external_ids:
        source_id = external_id if external_id in source_ids else \
            by_casefold.get(external_id.casefold())
        if source_id is None or source_id in consumed:
            extra.append(external_id)
            continue
        consumed.add(source_id)
        matched[external_id] = source_id
    missing = sorted(source_ids - consumed)
    return matched, extra, missing


def _designator_casefold_conflicts(source_ids: set[str]) -> int:
    """源位号 casefold 冲突计数：每冲突组超出首个的变体数。"""
    seen: set[str] = set()
    conflicts = 0
    for source_id in source_ids:
        fold = source_id.casefold()
        if fold in seen:
            conflicts += 1
        seen.add(fold)
    return conflicts


def _eval_macro_expression(
    text: str, variables: dict[int, float]
) -> float | None:
    """宏表达式求值（Round TN）：$n 变量、四则（+ - x /）、
    括号、一元负号。手写递归下降不 eval；未定义变量、除零、
    非有限中间结果、超长/超深表达式一律 None 降级不猜。"""
    if len(text) > 512:
        return None
    tokens: list[tuple[str, float | int | None]] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char in " \t":
            index += 1
            continue
        if char == "$":
            match = re.match(r"\$(\d+)", text[index:])
            if not match:
                return None
            tokens.append(("var", int(match.group(1))))
            index += match.end()
            continue
        if char.isdigit() or char == ".":
            match = re.match(
                r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?",
                text[index:])
            if not match:
                return None
            try:
                value = float(match.group(0))
            except ValueError:
                return None
            if not math.isfinite(value):
                return None
            tokens.append(("num", value))
            index += match.end()
            continue
        if char in "+-/()xX":
            tokens.append((char, None))
            index += 1
            continue
        return None
    if not tokens:
        return None
    position = 0

    def parse_expr(depth: int) -> float | None:
        nonlocal position
        if depth > 32:
            return None
        value = parse_term(depth)
        while value is not None and position < len(tokens) \
                and tokens[position][0] in ("+", "-"):
            operator = tokens[position][0]
            position += 1
            rhs = parse_term(depth)
            if rhs is None:
                return None
            value = value + rhs if operator == "+" else value - rhs
            if not math.isfinite(value):
                return None
        return value

    def parse_term(depth: int) -> float | None:
        nonlocal position
        value = parse_factor(depth)
        while value is not None and position < len(tokens) \
                and tokens[position][0] in ("x", "X", "/"):
            operator = tokens[position][0]
            position += 1
            rhs = parse_factor(depth)
            if rhs is None:
                return None
            if operator == "/":
                if rhs == 0:
                    return None
                value = value / rhs
            else:
                value = value * rhs
            if not math.isfinite(value):
                return None
        return value

    def parse_factor(depth: int) -> float | None:
        nonlocal position
        if depth > 32 or position >= len(tokens):
            return None
        kind, payload = tokens[position]
        if kind in ("+", "-"):
            position += 1
            value = parse_factor(depth + 1)
            if value is None:
                return None
            return value if kind == "+" else -value
        if kind == "(":
            position += 1
            value = parse_expr(depth + 1)
            if value is None or position >= len(tokens) \
                    or tokens[position][0] != ")":
                return None
            position += 1
            return value
        if kind == "num":
            position += 1
            return float(payload)  # type: ignore[arg-type]
        if kind == "var":
            position += 1
            # 变量自 $1 起（Round UD）：$0 不是合法
            # 变量，未定义变量同降级不猜。
            if not payload:
                return None
            return variables.get(int(payload))  # type: ignore[arg-type]
        return None

    result = parse_expr(0)
    if result is None or position != len(tokens) \
            or not math.isfinite(result):
        return None
    return result


def _macro_aperture_bounds_mm(
    body: str, raw_params: str, scale: float
) -> tuple[float, float, float, float] | None:
    """展开宏图元包围盒（Round TN/TO，mm，含中心偏移）。

    支持图元 1 圆 / 2·20 向量线 / 21 中心矩形 / 22 左下矩形 /
    4 轮廓多边形 / 5 正多边形 / 6 莫尔 / 7 热焊盘（Round
    TP），变量 $n 由 %ADD 参数代入，宏内 $n= 赋值与四则
    表达式求值。图元 2/4/20/21/22 旋转只认 90 度倍数
    （尺寸比较按排序维度，任意角包围盒与源焊盘宽高不可
    比）；图元 1 圆任意角旋转只转中心、包围盒恒为直径
    方框，精确可判（Round UB：此前同降级，%AB 模板内
    引用此类宏整块 unknown）；5/6 的旋转是图元自身朝
    向，顶点/十字线包围盒精确计算，任意角可判。无铜
    图元（零宽向量线、无环无十字莫尔、热焊盘间隙吞
    全铜、退化轮廓）不入 bounds，此前幻影外形撑大
    尺寸/bbox；轮廓未闭合整宏降级，自交 bowtie 包
    围盒精确照常判（Round UC）。
    6/7 无曝光字段（恒曝光）；
    曝光关闭图元（挖孔/切边改变外形语义）、未知图元、
    参数缺失/畸形、非正尺寸一律 None 降级
    （unknown_aperture_shape 计数口径不变）。尺寸判定只
    用宽高，flash bbox 用完整 bounds 含图元偏移。
    """
    variables: dict[int, float] = {}
    if raw_params.strip():
        for index, part in enumerate(
                re.split(r"[Xx]", raw_params), start=1):
            # 参数严格十进制（Round UD）：float() 此前
            # 接受下划线分隔（1_0=10）等非 Gerber
            # 形态，尺寸按猜测值判；现整段锚定降级。
            if not re.fullmatch(
                    r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
                    r"(?:[eE][+-]?\d+)?", part.strip()):
                return None
            value = float(part)
            if not math.isfinite(value):
                return None
            variables[index] = value
    segments = [segment.strip() for segment in body.split("*")]
    if len(segments) > 10000:
        return None
    points: list[Point] = []

    def rotate(point: Point, rotation: float) -> Point | None:
        turns = rotation / 90.0
        if abs(turns - round(turns)) > 1e-9:
            return None
        quadrant = int(round(turns)) % 4
        x, y = point
        return ((x, y), (-y, x), (-x, -y), (y, -x))[quadrant]

    for segment in segments:
        if not segment or segment.startswith("G04") \
                or re.match(r"0(?:[ \t]|$)", segment):
            continue
        assignment = re.match(r"\$(\d+)\s*=(.+)$", segment)
        if assignment:
            # 超长变量号/图元码（Round UD）：int() 对
            # >4300 位数字抛 ValueError，此前整层解析
            # 裸崩；$0 赋值同非法。现一律降级不猜。
            if len(assignment.group(1)) > 9 \
                    or int(assignment.group(1)) == 0:
                return None
            value = _eval_macro_expression(
                assignment.group(2), variables)
            if value is None:
                return None
            variables[int(assignment.group(1))] = value
            continue
        fields = [field.strip() for field in segment.split(",")]
        if not re.fullmatch(r"\d{1,9}", fields[0]):
            return None
        code = int(fields[0])
        values: list[float] = []
        for field in fields[1:]:
            value = _eval_macro_expression(field, variables)
            if value is None:
                return None
            values.append(value)
        if code not in (1, 2, 4, 5, 6, 7, 20, 21, 22):
            return None
        if code in (6, 7):
            # 莫尔/热焊盘无曝光字段，首参即中心坐标
            # （Round TP）；其余图元首参为曝光。
            rotation = 0.0
            if code == 6:
                # 6 参无十字线形态（Round TQ，TP 交叉
                # 残留）：中心/外径/环厚/间隙/环数，
                # 十字线缺省为零，包围盒即外径圆。
                if len(values) not in (6, 8, 9):
                    return None
                if len(values) == 6:
                    values = values + [0.0, 0.0]
                (cx, cy, outer, ring_t, gap, max_rings,
                 cross_t, cross_len) = values[:8]
                rotation = values[8] if len(values) == 9 else 0.0
                if (outer <= 0 or ring_t < 0 or gap < 0
                        or max_rings < 0
                        or max_rings != int(max_rings)
                        or cross_t < 0 or cross_len < 0):
                    return None
                # 外径圆与十字线（长 cross_len、宽 cross_t，
                # 旋转 rotation）包围盒并集，精确计算。
                # 无环（max_rings=0 或环厚 0）时外径不是
                # 铜、十字线缺失时同理（Round UB）：只取
                # 实际有铜分量，两者皆无则整图元无铜。
                rad = math.radians(rotation)
                cos_r, sin_r = abs(math.cos(rad)), abs(math.sin(rad))
                half = max(
                    outer / 2 if max_rings >= 1 and ring_t > 0
                    else 0.0,
                    (cross_len * cos_r + cross_t * sin_r) / 2
                    if cross_t > 0 and cross_len > 0 else 0.0,
                    (cross_len * sin_r + cross_t * cos_r) / 2
                    if cross_t > 0 and cross_len > 0 else 0.0)
                if half == 0:
                    continue
                corners = [(cx - half, cy - half),
                           (cx + half, cy + half)]
            else:
                if len(values) not in (5, 6):
                    return None
                cx, cy, outer, inner, gap_t = values[:5]
                if outer <= 0 or inner < 0 or inner >= outer \
                        or gap_t < 0:
                    return None
                if gap_t >= outer:
                    # 十字间隙吞全铜（Round UB）：无铜
                    # 图元不入 bounds。
                    continue
                corners = [(cx - outer / 2, cy - outer / 2),
                           (cx + outer / 2, cy + outer / 2)]
            for corner in corners:
                if not all(math.isfinite(axis) for axis in corner):
                    return None
                points.append(corner)
            continue
        if not values or values[0] != 1:
            # 曝光关闭/畸形曝光：外形语义不可靠，降级。
            return None
        if code == 1:
            if len(values) not in (4, 5):
                return None
            _, diameter, cx, cy = values[:4]
            rotation = values[4] if len(values) == 5 else 0.0
            if diameter <= 0:
                return None
            # 圆任意角旋转（Round UB）：旋转绕宏原点转
            # 中心，包围盒恒为中心 ± 半径（转方框角点
            # 会虚增）；尺寸恒直径、与源焊盘可比，不
            # 随矩形/线图元一同降级。
            rad = math.radians(rotation)
            rcx = cx * math.cos(rad) - cy * math.sin(rad)
            rcy = cx * math.sin(rad) + cy * math.cos(rad)
            corners = [(rcx - diameter / 2, rcy - diameter / 2),
                       (rcx + diameter / 2, rcy + diameter / 2)]
            for corner in corners:
                if not all(math.isfinite(axis) for axis in corner):
                    return None
                points.append(corner)
            continue
        elif code in (2, 20):
            if len(values) not in (6, 7):
                return None
            _, width, x1, y1, x2, y2 = values[:6]
            rotation = values[6] if len(values) == 7 else 0.0
            if width < 0:
                return None
            if width == 0:
                # 零宽向量线无铜（Round UB）：端点此前
                # 入 bounds 幻影撑大尺寸/bbox。
                continue
            # 斜线精确 AABB（Round TO，TN 交叉残留）：
            # 矩形向量线角点为端点 ± 法向半宽，此前
            # 端点 ± 半宽双轴方框与真外形不符（尺寸
            # 可低估约 0.41mm 假绿）。零长线法向未定，
            # 宽度非零时降级不猜。
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)
            if length == 0:
                if width:
                    return None
                corners = [(x1, y1)]
            else:
                nx, ny = -dy / length * width / 2, \
                    dx / length * width / 2
                corners = [(x1 + nx, y1 + ny),
                           (x1 - nx, y1 - ny),
                           (x2 + nx, y2 + ny),
                           (x2 - nx, y2 - ny)]
        elif code == 21:
            if len(values) not in (5, 6):
                return None
            _, width, height, cx, cy = values[:5]
            rotation = values[5] if len(values) == 6 else 0.0
            if width <= 0 or height <= 0:
                return None
            corners = [(cx - width / 2, cy - height / 2),
                       (cx + width / 2, cy - height / 2),
                       (cx + width / 2, cy + height / 2),
                       (cx - width / 2, cy + height / 2)]
        elif code == 22:
            if len(values) not in (5, 6):
                return None
            _, width, height, xll, yll = values[:5]
            rotation = values[5] if len(values) == 6 else 0.0
            if width <= 0 or height <= 0:
                return None
            corners = [(xll, yll), (xll + width, yll),
                       (xll + width, yll + height),
                       (xll, yll + height)]
        elif code == 5:
            # 正多边形（Round TP）：曝光、顶点数、中心、
            # 外接圆直径、旋转（可省略缺省 0）。首顶点在
            # rotation 方向，顶点包围盒精确计算。
            if len(values) not in (5, 6):
                return None
            _, vertex_count, cx, cy, diameter = values[:5]
            rotation = values[5] if len(values) == 6 else 0.0
            if (vertex_count != int(vertex_count)
                    or not 3 <= vertex_count <= 10000
                    or diameter <= 0):
                return None
            radius = diameter / 2
            corners = [
                (cx + radius * math.cos(math.radians(
                    rotation + 360.0 * i / vertex_count)),
                 cy + radius * math.sin(math.radians(
                     rotation + 360.0 * i / vertex_count)))
                for i in range(int(vertex_count))]
            for corner in corners:
                if not all(math.isfinite(axis) for axis in corner):
                    return None
                points.append(corner)
            continue
        else:  # code == 4 轮廓
            if len(values) < 4:
                return None
            vertex_count = values[1]
            if vertex_count != int(vertex_count) \
                    or vertex_count < 1 or vertex_count > 10000:
                return None
            expected = 2 + 2 * (int(vertex_count) + 1)
            if len(values) not in (expected, expected + 1):
                return None
            rotation = values[-1] if len(values) == expected + 1 \
                else 0.0
            corners = [
                (values[2 + 2 * i], values[3 + 2 * i])
                for i in range(int(vertex_count) + 1)
            ]
            # 轮廓退化/自交（Round UC）：规范要求首尾
            # 点重合闭合，未闭合此前照常按顶点判尺寸
            # （外形语义不可靠）现整宏降级；退化轮廓
            # （ distinct 点 <3 或全共线）无铜面积，
            # 此前与真图元混合时幻影撑大 bounds（共
            # 线段 ±5 与 2x1 矩形判 10x1）、单独出现
            # 时线形 bounds 入 flash bbox，现同 UB 无
            # 铜图元口径跳过不入 bounds。自交 bowtie
            # 两叶有铜、包围盒精确，照常判。
            if math.hypot(corners[0][0] - corners[-1][0],
                          corners[0][1] - corners[-1][1]) > 1e-9:
                return None
            distinct = list(dict.fromkeys(corners[:-1]))
            if len(distinct) < 3:
                continue
            (x0, y0), (x1, y1) = distinct[0], max(
                distinct[1:],
                key=lambda p: (p[0] - distinct[0][0]) ** 2
                + (p[1] - distinct[0][1]) ** 2)
            span2 = (x1 - x0) ** 2 + (y1 - y0) ** 2
            if all(abs((x1 - x0) * (py - y0)
                       - (y1 - y0) * (px - x0))
                   <= 1e-12 * (span2 + 1.0)
                   for px, py in distinct):
                continue
        for corner in corners:
            rotated = rotate(corner, rotation)
            if rotated is None or not all(
                    math.isfinite(axis) for axis in rotated):
                return None
            points.append(rotated)
    if not points:
        return None
    bounds = (
        min(p[0] for p in points) * scale,
        min(p[1] for p in points) * scale,
        max(p[0] for p in points) * scale,
        max(p[1] for p in points) * scale,
    )
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    if not all(math.isfinite(value)
               and abs(value) <= _COORDINATE_BOUND
               for value in bounds) or not all(
            math.isfinite(value) and 0 <= value <= _COORDINATE_BOUND
            for value in (width, height)) or width == height == 0:
        return None
    return bounds


def _macro_aperture_size_mm(
    body: str, raw_params: str, scale: float
) -> tuple[float, float] | None:
    bounds = _macro_aperture_bounds_mm(body, raw_params, scale)
    if bounds is None:
        return None
    size = (bounds[2] - bounds[0], bounds[3] - bounds[1])
    return size if all(value > 0 for value in size) else None


def _standard_aperture_params(
    shape: str, raw: str
) -> list[float] | None:
    """标准光圈 R/C/O/P 参数严格解析（Round UF）。

    此前只解析到首个畸形段即截断：孔径位/旋转位
    畸形（``C,1Xabc``、``P,2X6Xabc``）被静默忽略、
    旋转按缺省 0 猜几何照常判尺寸，孔径吞全铜
    （``C,1X2``）同样照常判外尺寸，%AB 模板引用
    时 bounds 幻影展开。现合法位内每段须严格十进
    制（拒下划线/inf/nan 字面量）且有限：必需位
    为正、孔径位非负（0 为无孔）且不吞全铜（C/P
    孔径 < 直径、R 孔径 < 对角线、O 孔径 < 长边，
    等号即无铜），畸形一律 None 降级不猜。合法位
    之外多余参数维持既有口径（ADD 时计
    extra_aperture_parameters 披露、尺寸照常判）；
    尾部空段维持 TR 口径不计参数。
    """
    caps = {"R": 3, "C": 2, "O": 3, "P": 4}
    needed = {"R": 2, "C": 1, "O": 2, "P": 2}
    if shape not in caps:
        return None
    parts = re.split(r"[Xx]", raw)
    while parts and not parts[-1].strip():
        parts.pop()
    if len(parts) < needed[shape]:
        return None
    params: list[float] = []
    for part in parts[:caps[shape]]:
        text = part.strip()
        if not re.fullmatch(
                r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
                r"(?:[eE][+-]?\d+)?", text):
            return None
        value = float(text)
        if not math.isfinite(value):
            return None
        params.append(value)
    if any(value <= 0 for value in params[:needed[shape]]):
        return None
    hole_index = {"C": 1, "R": 2, "O": 2, "P": 3}[shape]
    if len(params) > hole_index:
        hole = params[hole_index]
        if hole < 0:
            return None
        if shape in ("C", "P"):
            swallow = params[0]
        elif shape == "R":
            swallow = math.hypot(params[0], params[1])
        else:
            swallow = max(params[0], params[1])
        if hole >= swallow:
            return None
    return params


def _standard_aperture_bounds_mm(
    shape: str, raw: str, scale: float
) -> tuple[float, float, float, float] | None:
    """标准光圈 R/C/O/P 展开 bounds（mm，中心原点）。

    O  obround 取宽 X 高；P 正多边形取外接圆直径 X
    顶点数 [X 旋转 [X 孔径]]，顶点包围盒精确计算
    （Round TP：此前 O/P 一律 unknown_aperture_shape
    降级，obround/多边形焊盘尺寸错配不可检）。参数
    缺失/非正/顶点数非 3–12 整数一律 None 降级；
    孔径/旋转位畸形与吞铜孔径同降级（Round UF，
    见 _standard_aperture_params）。
    """
    params = _standard_aperture_params(shape, raw)
    if params is None:
        return None
    if shape == "P":
        diameter, vertex_count = params[0], params[1]
        if vertex_count != int(vertex_count) \
                or not 3 <= vertex_count <= 12:
            return None
        rotation = params[2] if len(params) > 2 else 0.0
        if not math.isfinite(rotation):
            return None
        radius = diameter / 2 * scale
        xs = [radius * math.cos(math.radians(
            rotation + 360.0 * i / vertex_count))
            for i in range(int(vertex_count))]
        ys = [radius * math.sin(math.radians(
            rotation + 360.0 * i / vertex_count))
            for i in range(int(vertex_count))]
        bounds = (min(xs), min(ys), max(xs), max(ys))
    else:
        width = params[0] * scale
        height = (params[1] if shape in ("R", "O")
                  else params[0]) * scale
        bounds = (-width / 2, -height / 2, width / 2, height / 2)
    if not all(math.isfinite(value)
               and abs(value) <= _COORDINATE_BOUND
               for value in bounds):
        return None
    return bounds


def _expanded_aperture_bounds_mm(
    apertures: dict[int, dict[str, object]],
    aperture_units: dict[int, str],
    aperture_macro_bodies: dict[int, str],
    aperture_block_bodies: dict[int, str],
    aperture_block_contexts: dict[int, tuple[str, int]],
    aperture_block_macro_definitions: dict[int, dict[str, str]],
    macro_definitions: dict[str, str],
    code: int | None,
    fallback_units: str,
    seen: frozenset[int] = frozenset(),
    _parents: tuple = (),
) -> tuple[float, float, float, float] | None:
    """宏/%AB 光圈展开 bounds（Round TO，mm）。

    %AB 模板按定义时单位/小数位递归解析，flash/draw/
    region 几何并集；模板内 SR 多实例按实例展开几何
    （Round TW，此前整块降级），clear、SR 畸形/降级/
    未展开、未闭合、弃用命令、弧 region、自引用/超
    深嵌套仍降级。模板内引用块外已定义光圈时回退
    父层定义；嵌套模板逐层回退祖父层（Round UJ：
    此前内层模板引用最外层光圈时回退链在中间层
    断裂、整块 unknown 降级）。
    """
    if code is None or code in seen or len(seen) >= 8:
        return None
    aperture = apertures.get(code)
    if aperture is None:
        return None
    shape = str(aperture.get("shape", ""))
    defined_units = aperture_units.get(code, fallback_units)
    scale = 25.4 if defined_units == "inch" else 1.0
    if shape in ("R", "C", "O", "P"):
        return _standard_aperture_bounds_mm(
            shape, str(aperture.get("raw", "")), scale)
    if shape != "AB":
        macro_body = aperture_macro_bodies.get(code) or \
            macro_definitions.get(shape)
        if macro_body is None:
            return None
        return _macro_aperture_bounds_mm(
            macro_body, str(aperture.get("raw", "")), scale)
    body = aperture_block_bodies.get(code)
    context = aperture_block_contexts.get(code)
    if body is None or context is None:
        return None
    block_units, block_decimals = context
    if isinstance(block_decimals, int):
        block_decimals = (
            block_decimals, block_decimals, 4, 4, False)
    dec_x, dec_y, int_x, int_y, trailing = block_decimals
    header = (
        f"%FS{'T' if trailing else 'L'}A"
        f"X{int_x}{dec_x}Y{int_y}{dec_y}*%\n"
        f"%MO{'IN' if block_units == 'inch' else 'MM'}*%\n")
    parsed = parse_gerber(
        header + body, "aperture-block",
        _macro_definitions=aperture_block_macro_definitions.get(
            code, {}),
        _expand_step_repeat_operations=True)
    # 畸形极性/region 命令同降级（Round TZ）：模板
    # 内 %LP 畸形形态与 region 内 LP/Dnn/D03 此前
    # 只计数不应用，bounds 却照常按 dark/丢弃后
    # 几何判尺寸——SR 块内 region 内 D03 flash 被
    # 丢弃时 bounds 系统性偏小假绿。极性/图元去
    # 向不可判即整块降级，不猜几何。
    if (parsed.clear_primitive_count or parsed.clear_regions
            or parsed.unclosed_aperture_block_count
            or parsed.unclosed_macro_block_count
            or parsed.malformed_polarity_command_count
            or parsed.malformed_region_command_count
            or parsed.malformed_unit_command_count
            or parsed.malformed_format_command_count
            or parsed.unapplied_deprecated_command_count
            or parsed.step_repeat_malformed_block_count
            or parsed.step_repeat_expansion_downgraded_block_count
            or parsed.step_repeat_unexpanded_region_count
            or parsed.step_repeat_unexpanded_draw_count
            or parsed.step_repeat_unexpanded_clear_primitive_count):
        return None
    # 定义时序歧义降级（Round UL）：模板内（含
    # %SR 内）被引用光圈同号重定义、或先引用后
    # 定义（父层回退/未定义先行）时，操作只记
    # 编号、展开按终表解析会把先行 flash/draw
    # 按新尺寸判——缩小重定义 bounds 偏小假绿
    # （合成坐实宽 21 对真 25.5）。时序不可判
    # 即整块降级不猜几何；父层光圈未在模板内
    # 定义者回退口径不变（UJ），模板内单次定义
    # 后引用照常判。
    referenced_codes = {
        op_code for _point, op_code, _clear
        in parsed.flash_operations
        if op_code is not None} | {
        op_code
        for _start, _end, op_code, *_rest
        in parsed.draw_operations
        if op_code is not None}
    if referenced_codes & parsed.aperture_redefined_codes:
        return None
    if referenced_codes & (
            parsed.aperture_used_before_definition_codes
            & parsed.apertures.keys()):
        return None

    # 操作 bounds 按编号记忆（Round UR）：嵌套
    # %AB flash/draw 此前每操作重解析内层模板
    # 并重物化其全部角点——外层 %SR 256 实例
    # flash 内层（内层 8 flash x SR256 恰界
    # 8192 角点）物化逾 200 万角点、解析逾
    # 6 秒，各层单独均未超 8192 上限、组合绕
    # 过。bounds 只依赖编号（seen 固定），同
    # 编号只算一次，几何口径不变。缓存键前提
    # （Round US 固化）：本调用内 parsed/父层表
    # 不可变、seen 固定、编号解析路径确定，且
    # 重定义时序歧义已在上方整块降级——任一前
    # 提变化（表可变/seen 随操作变）时键须扩维。
    operation_bounds_cache: dict[
        int | None,
        tuple[float, float, float, float] | None] = {}

    def operation_bounds(op_code: int | None):
        if op_code in operation_bounds_cache:
            return operation_bounds_cache[op_code]
        result = _operation_bounds(op_code)
        operation_bounds_cache[op_code] = result
        return result

    def _operation_bounds(op_code: int | None):
        # 回退链（Round UJ）：本层表为模板体的父层，
        # 其上再接祖父层链；内层模板体引用只在最外
        # 层定义的光圈时逐层回退，不在中间层断裂。
        current = (
            apertures, aperture_units, aperture_macro_bodies,
            aperture_block_bodies, aperture_block_contexts,
            aperture_block_macro_definitions, macro_definitions,
            fallback_units)
        if op_code is not None and op_code in parsed.apertures:
            return _expanded_aperture_bounds_mm(
                parsed.apertures, parsed.aperture_units,
                parsed.aperture_macro_bodies,
                parsed.aperture_block_bodies,
                parsed.aperture_block_contexts,
                parsed.aperture_block_macro_definitions,
                # 宏前向定义回退终表（Round UL）：
                # 模板内 %ADD 引用未定义宏、其后
                # %AM 定义（含 %SR 内）此前回退只
                # 认定义时父层快照，整块降级，与
                # 主层 UA 回退宏表口径分裂。子解
                # 析宏表以快照为底、模板内定义覆
                # 盖；已有快照者仍快照优先（TN），
                # 宏重定义不回溯。
                parsed.macro_definitions,
                op_code, parsed.units, seen | {code},
                _parents=(current,) + _parents)
        for index, level in enumerate((current,) + _parents):
            if op_code is not None and op_code in level[0]:
                return _expanded_aperture_bounds_mm(
                    *level[:7], op_code, level[7],
                    seen | {code},
                    _parents=((current,) + _parents)[index + 1:])
        return None

    points: list[Point] = []
    for point, op_code, clear in parsed.flash_operations:
        if clear:
            return None
        bounds = operation_bounds(op_code)
        if bounds is None:
            return None
        points.extend(
            (point[0] + dx, point[1] + dy)
            for dx in (bounds[0], bounds[2])
            for dy in (bounds[1], bounds[3]))
    for (start, end, op_code, clear, arc, center_offset,
         clockwise, single_quadrant) in parsed.draw_operations:
        if clear:
            return None
        bounds = operation_bounds(op_code)
        if bounds is None:
            return None
        path_points = [start, end]
        if arc:
            if center_offset is None or clockwise is None:
                return None
            path_points.extend(_arc_bbox_sample_points(
                start, end, center_offset, clockwise=clockwise,
                single_quadrant=bool(single_quadrant)))
        points.extend(
            (point[0] + dx, point[1] + dy)
            for point in path_points
            for dx in (bounds[0], bounds[2])
            for dy in (bounds[1], bounds[3]))
    for region in parsed.regions:
        if region.arc or region.unclosed:
            return None
        for ring in region.rings:
            points.extend(ring)
    if not points:
        return None
    bounds = (
        min(point[0] for point in points),
        min(point[1] for point in points),
        max(point[0] for point in points),
        max(point[1] for point in points),
    )
    if not all(math.isfinite(value)
               and abs(value) <= _COORDINATE_BOUND
               for value in bounds):
        return None
    return bounds


def _aperture_size_mm(
    layer: GerberLayer, code: int | None
) -> tuple[tuple[float, float] | None, str]:
    """解析标准光圈尺寸（mm）；不可靠时返回 (None, 降级原因)，不猜测。

    R 取宽 X 高、C 取直径（按 (直径, 直径) 返回），孔径位
    严格校验（Round UF：畸形/吞铜降级，不再忽略）；
    O 取宽 X 高、P 取正多边形顶点包围盒（Round TP）；宏光圈
    展开 bounds 判尺寸；未定义光圈、参数缺失/非正一律降级。
    """
    if code is None:
        return None, "missing_aperture"
    aperture = layer.apertures.get(code)
    if aperture is None:
        return None, "undefined_aperture"
    shape = str(aperture.get("shape", ""))
    if shape in ("O", "P"):
        defined_units = layer.aperture_units.get(code, layer.units)
        scale = 25.4 if defined_units == "inch" else 1.0
        bounds = _standard_aperture_bounds_mm(
            shape, str(aperture.get("raw", "")), scale)
        if bounds is None:
            return None, "unparsable_aperture_params"
        size = (bounds[2] - bounds[0], bounds[3] - bounds[1])
        if all(value > 0 for value in size):
            return size, ""
        return None, "unparsable_aperture_params"
    if shape not in ("R", "C"):
        # 宏/%AB 光圈展开（Round TN/TO）：按展开 bounds
        # 宽高判尺寸；未定义/展开降级维持
        # unknown_aperture_shape。
        if code not in layer._aperture_bounds_cache:
            layer._aperture_bounds_cache[code] = \
                _expanded_aperture_bounds_mm(
                    layer.apertures, layer.aperture_units,
                    layer.aperture_macro_bodies,
                    layer.aperture_block_bodies,
                    layer.aperture_block_contexts,
                    layer.aperture_block_macro_definitions,
                    layer.macro_definitions, code, layer.units)
        bounds = layer._aperture_bounds_cache[code]
        if bounds is not None:
            size = (bounds[2] - bounds[0],
                    bounds[3] - bounds[1])
            if all(value > 0 for value in size):
                return size, ""
        return None, "unknown_aperture_shape"
    params = _standard_aperture_params(
        shape, str(aperture.get("raw", "")))
    if params is None:
        return None, "unparsable_aperture_params"
    # 按定义时单位缩放（Round RW）：%ADD 后中途 %MO 切换不
    # 回溯先定义光圈；未入表（手工构造）回退 layer 最终 units。
    defined_units = layer.aperture_units.get(code, layer.units)
    scale = 25.4 if defined_units == "inch" else 1.0
    # 判界只在缩放后 mm 口径（Round RT，与钻孔/长度统一）：
    # 此前原始参数与缩放后双判，英制原始判界与毫米口径不一
    # （缩放因子 ≥1 时双判结果等价，今只留缩放后一判）。
    # 有限参数 inch 缩放后仍可溢出 inf（1e308×25.4，Round RG），
    # 缩放结果须验有限与界，沿用既有降级原因。
    if shape == "R":
        size = (params[0] * scale, params[1] * scale)
    else:
        size = (params[0] * scale, params[0] * scale)
    if not all(math.isfinite(value) and value <= _COORDINATE_BOUND
               for value in size):
        return None, "unparsable_aperture_params"
    return size, ""


def _match_pad_endpoints(
    model: PcbModel,
    layer: GerberLayer,
    tolerance_mm: float,
    *,
    pads: Sequence[PadSource] | None = None,
    layer_label: str = "顶层",
    layer_key: str | None = None,
) -> tuple[list[Finding], dict[str, object]]:
    layer_pads = [pad for pad in (model.pads if pads is None else pads) if pad.designator]
    pad_notes: dict[str, object] = {
        "method": "pad-stroke-endpoints",
        "layer": layer_key or layer.display_name,
        "pad_endpoint_count": len(layer.pad_endpoints),
        "source_pad_count": len(layer_pads),
    }
    if layer.outline_stroke_count:
        # 仅在确有闭合/多点 pad stroke 时出现，零计数时 schema 不变。
        pad_notes["outline_strokes_uncovered"] = layer.outline_stroke_count
    if not layer.pad_section_present or not layer.pad_strokes:
        if not layer_pads:
            return (
                [],
                {
                    **pad_notes,
                    "candidate_count": 0,
                    "missing_count": 0,
                    "extra_count": 0,
                    "status": "no-source-pads",
                    "reason": "no source pads on this copper layer",
                },
            )
        return (
            [],
            {
                **pad_notes,
                "status": "unavailable",
                "reason": f"no Pad Start region in {layer_label} Gerber",
            },
        )
    candidates = _dedupe_points(layer.pad_endpoints)
    pads_list = layer_pads
    missing = []
    for pad in pads_list:
        nearest_index, distance = _nearest_candidate(pad.center_mm, candidates)
        if distance > tolerance_mm:
            nearest = candidates[nearest_index] if nearest_index >= 0 else None
            missing.append((pad, distance, nearest))
    extra: list[tuple[Point, float]] = []
    for candidate in candidates:
        _, distance = _nearest_candidate(candidate, [pad.center_mm for pad in pads_list])
        if distance > tolerance_mm:
            extra.append((candidate, distance))
    pad_notes.update(
        {
            "status": "degraded" if extra or missing else "matched",
            "source_pad_count": len(pads_list),
            "candidate_count": len(candidates),
            "missing_count": len(missing),
            "extra_count": len(extra),
            "note": (
                "未比较 pad 外形：当前导出器把两焊脚 SMD 的 Pad 写成一条开放连线，"
                "端点才对应焊盘中心；闭合 pad 外形的其他导出格式不在 v1 验证范围。"
            ),
        }
    )
    findings: list[Finding] = []
    for pad, distance, nearest in missing:
        _append_finding(
            findings,
            "GERBER_PAD_MISSING",
            f"{layer_label} Gerber 缺少 {pad.designator} {pad.number} 焊盘"
            f"（源中心 {pad.center_mm[0]:.3f},{pad.center_mm[1]:.3f} mm）",
            designator=pad.designator,
            net=pad.net or None,
            x=pad.center_mm[0],
            y=pad.center_mm[1],
            detail={
                "designator": pad.designator,
                "pad": pad.number,
                "net": pad.net,
                "layer": layer_key or layer.display_name,
                "source_center_mm": [round(pad.center_mm[0], 6), round(pad.center_mm[1], 6)],
                "nearest_gerber_endpoint_mm": (
                    [round(nearest[0], 6), round(nearest[1], 6)]
                    if nearest is not None
                    else None
                ),
                "nearest_distance_mm": round(distance, 6),
                "match_mode": "pad-stroke-endpoints",
            },
        )
    for candidate, distance in extra:
        _append_finding(
            findings,
            "GERBER_PAD_EXTRA",
            f"{layer_label} Gerber Pad stroke 端点没有对应的源工程焊盘（{candidate[0]:.3f},{candidate[1]:.3f} mm）",
            x=float(candidate[0]),
            y=float(candidate[1]),
            detail={
                "source": "gerber",
                "layer": layer_key or layer.display_name,
                "point_mm": [round(candidate[0], 6), round(candidate[1], 6)],
                "nearest_source_distance_mm": round(distance, 6),
                "match_mode": "pad-stroke-endpoints",
            },
        )
    # 光圈尺寸对账（Round NF）：端点唯一匹配到源焊盘且光圈为标准
    # R/C 时按排序 (宽, 高) 对逐维比较；其余情形计数披露不猜测。
    # 无匹配端点已由 GERBER_PAD_EXTRA 披露，不在此重复计数。
    size_mismatch_count = 0
    size_uncovered_reasons: dict[str, int] = {}
    seen_size_checks: set[tuple[str, int | None, str]] = set()
    for stroke in layer.pad_strokes:
        if stroke.n == 0 or layer._is_outline_stroke(stroke):
            continue
        endpoints = [stroke.point(0)]
        if stroke.n > 1:
            endpoints.append(stroke.point(stroke.n - 1))
        for endpoint in endpoints:
            matched = [
                pad for pad in pads_list
                if math.hypot(
                    endpoint[0] - pad.center_mm[0],
                    endpoint[1] - pad.center_mm[1],
                ) <= tolerance_mm
            ]
            if not matched:
                continue
            if len(matched) > 1:
                key = (
                    "ambiguous:" + ",".join(
                        sorted(pad.pad_id or f"{pad.designator}:{pad.number}"
                               for pad in matched)
                    ),
                    stroke.aperture,
                    "ambiguous_match",
                )
                if key not in seen_size_checks:
                    seen_size_checks.add(key)
                    size_uncovered_reasons["ambiguous_match"] = (
                        size_uncovered_reasons.get("ambiguous_match", 0) + 1
                    )
                continue
            pad = matched[0]
            size, reason = _aperture_size_mm(layer, stroke.aperture)
            if size is not None and (pad.width_mm <= 0 or pad.height_mm <= 0):
                size, reason = None, "unknown_source_size"
            dedupe_key = (
                pad.pad_id or f"{pad.designator}:{pad.number}",
                stroke.aperture,
                reason or "compared",
            )
            if dedupe_key in seen_size_checks:
                continue
            seen_size_checks.add(dedupe_key)
            if size is None:
                size_uncovered_reasons[reason] = (
                    size_uncovered_reasons.get(reason, 0) + 1
                )
                continue
            aperture_sorted = sorted(size)
            source_sorted = sorted((pad.width_mm, pad.height_mm))
            deltas = [
                abs(aperture_sorted[index] - source_sorted[index])
                for index in range(2)
            ]
            if max(deltas) <= tolerance_mm:
                continue
            size_mismatch_count += 1
            aperture = layer.apertures.get(stroke.aperture or -1, {})
            _append_finding(
                findings,
                "GERBER_PAD_SIZE_MISMATCH",
                f"{layer_label} Gerber {pad.designator} {pad.number} 焊盘"
                f"光圈尺寸与源工程不一致（光圈 D{stroke.aperture} "
                f"{aperture.get('shape', '')},{aperture.get('raw', '')} "
                f"≈ {size[0]:.3f}x{size[1]:.3f} mm，源焊盘 "
                f"{pad.width_mm:.3f}x{pad.height_mm:.3f} mm）",
                designator=pad.designator,
                net=pad.net or None,
                x=pad.center_mm[0],
                y=pad.center_mm[1],
                detail={
                    "designator": pad.designator,
                    "pad": pad.number,
                    "net": pad.net,
                    "layer": layer_key or layer.display_name,
                    "aperture": stroke.aperture,
                    "aperture_shape": aperture.get("shape"),
                    "aperture_raw": aperture.get("raw"),
                    "aperture_size_mm": [round(size[0], 6), round(size[1], 6)],
                    "source_size_mm": [
                        round(pad.width_mm, 6), round(pad.height_mm, 6),
                    ],
                    "sorted_delta_mm": [round(delta, 6) for delta in deltas],
                    "tolerance_mm": tolerance_mm,
                    "point_mm": [round(endpoint[0], 6), round(endpoint[1], 6)],
                    "match_mode": "pad-aperture-size",
                },
            )
    if size_mismatch_count:
        pad_notes["pad_size_mismatch_count"] = size_mismatch_count
        pad_notes["status"] = "degraded"
    if size_uncovered_reasons:
        pad_notes["pad_size_uncovered_count"] = sum(
            size_uncovered_reasons.values()
        )
        pad_notes["pad_size_uncovered_reasons"] = dict(
            sorted(size_uncovered_reasons.items())
        )
    return findings, pad_notes


def _match_via_points(
    model: PcbModel,
    layers: Sequence[tuple[GerberLayer, str]],
    tolerance_mm: float,
    *,
    unmapped_via_point_count: int = 0,
) -> tuple[list[Finding], dict[str, object] | None]:
    """Gerber via 点并集与源 VIA 中心双向对账（Round NG）。

    源 VIA 无 layerId、通孔在各铜皮层重复 flash，故已映射铜皮层
    的 via_points 层内去重后取并集再匹配，不猜层归属。零差且零
    披露计数时返回 notes=None，报告 schema 不加键。
    """
    if not layers:
        if not unmapped_via_point_count:
            return [], None
        return [], {
            "method": "via-point-union",
            "status": "unmapped",
            "source_via_count": len(model.vias),
            "gerber_via_point_count": 0,
            "missing_count": 0,
            "extra_count": 0,
            "unmapped_via_point_count": unmapped_via_point_count,
        }
    if not any(
        layer.via_section_present or layer.via_points
        for layer, _label in layers
    ):
        if not model.vias and not unmapped_via_point_count:
            return [], None
        notes: dict[str, object] = {
            "method": "via-point-union",
            "status": "unavailable",
            "reason": "no Via Start region in mapped copper Gerber",
            "source_via_count": len(model.vias),
            "gerber_via_point_count": 0,
            "missing_count": 0,
            "extra_count": 0,
        }
        if unmapped_via_point_count:
            notes["unmapped_via_point_count"] = unmapped_via_point_count
        return [], notes

    duplicate_count = 0
    point_layers: dict[tuple[float, float], list[str]] = {}
    union_points: list[Point] = []
    for layer, label in layers:
        deduped = _dedupe_points(layer.via_points)
        duplicate_count += len(layer.via_points) - len(deduped)
        for point in deduped:
            key = (round(point[0], 6), round(point[1], 6))
            if key not in point_layers:
                point_layers[key] = []
                union_points.append(point)
            if label not in point_layers[key]:
                point_layers[key].append(label)

    source_centers = [center for center, _diameter in model.vias]
    # 歧义计数：容差内一对多/多对一只披露、不猜身份（双向最近
    # 匹配与 pad/钻孔同口径，歧义本身不产生 finding）。
    gerber_ambiguous = sum(
        1
        for point in union_points
        if sum(
            1
            for center in source_centers
            if math.hypot(point[0] - center[0], point[1] - center[1])
            <= tolerance_mm
        )
        > 1
    )
    source_ambiguous = sum(
        1
        for center in source_centers
        if sum(
            1
            for point in union_points
            if math.hypot(point[0] - center[0], point[1] - center[1])
            <= tolerance_mm
        )
        > 1
    )

    findings: list[Finding] = []
    missing_count = 0
    suppressed_missing = 0
    for center, diameter in model.vias:
        nearest_index, distance = _nearest_candidate(center, union_points)
        if distance <= tolerance_mm:
            continue
        if unmapped_via_point_count:
            # 未映射铜皮层的 via 点未参与匹配，缺失不可证明：
            # 抑制 MISSING 并计数披露，不猜测。
            suppressed_missing += 1
            continue
        missing_count += 1
        nearest = (
            union_points[nearest_index] if nearest_index >= 0 else None
        )
        _append_finding(
            findings,
            "GERBER_VIA_MISSING",
            f"铜皮 Gerber 缺少源工程过孔（源中心 "
            f"{center[0]:.3f},{center[1]:.3f} mm）",
            x=center[0],
            y=center[1],
            detail={
                "source": "pcb",
                "source_center_mm": [round(center[0], 6), round(center[1], 6)],
                "hole_diameter_mm": round(diameter, 6),
                "nearest_gerber_via_mm": (
                    [round(nearest[0], 6), round(nearest[1], 6)]
                    if nearest is not None
                    else None
                ),
                "nearest_distance_mm": (
                    round(distance, 6) if math.isfinite(distance) else None
                ),
                "tolerance_mm": tolerance_mm,
                "match_mode": "via-point-union",
            },
        )
    extra_count = 0
    for point in union_points:
        _, distance = _nearest_candidate(point, source_centers)
        if distance <= tolerance_mm:
            continue
        extra_count += 1
        key = (round(point[0], 6), round(point[1], 6))
        _append_finding(
            findings,
            "GERBER_VIA_EXTRA",
            f"铜皮 Gerber 过孔点没有对应的源工程过孔"
            f"（{point[0]:.3f},{point[1]:.3f} mm）",
            x=float(point[0]),
            y=float(point[1]),
            detail={
                "source": "gerber",
                "layers": point_layers.get(key, []),
                "point_mm": [round(point[0], 6), round(point[1], 6)],
                "nearest_source_distance_mm": (
                    round(distance, 6) if math.isfinite(distance) else None
                ),
                "tolerance_mm": tolerance_mm,
                "match_mode": "via-point-union",
            },
        )

    if not (
        missing_count
        or extra_count
        or duplicate_count
        or gerber_ambiguous
        or source_ambiguous
        or unmapped_via_point_count
        or suppressed_missing
    ):
        return findings, None
    notes = {
        "method": "via-point-union",
        "status": "degraded" if missing_count or extra_count else "matched",
        "source_via_count": len(model.vias),
        "gerber_via_point_count": len(union_points),
        "missing_count": missing_count,
        "extra_count": extra_count,
    }
    if duplicate_count:
        notes["duplicate_via_point_count"] = duplicate_count
    if gerber_ambiguous or source_ambiguous:
        notes["ambiguous_gerber_point_count"] = gerber_ambiguous
        notes["ambiguous_source_via_count"] = source_ambiguous
    if unmapped_via_point_count:
        notes["unmapped_via_point_count"] = unmapped_via_point_count
    if suppressed_missing:
        notes["missing_suppressed_count"] = suppressed_missing
    return findings, notes


def _segment_matches(
    first: tuple[Point, Point],
    second: tuple[Point, Point],
    tolerance_mm: float,
) -> bool:
    """两段端点在容差内对应（方向无关）。"""
    def close(a: Point, b: Point) -> bool:
        return math.hypot(a[0] - b[0], a[1] - b[1]) <= tolerance_mm

    return (close(first[0], second[0]) and close(first[1], second[1])) or (
        close(first[0], second[1]) and close(first[1], second[0])
    )


def _segment_covered_by_union(
    segment: tuple[Point, Point],
    others: Sequence[tuple[Point, Point]],
    tolerance_mm: float,
) -> bool:
    """segment 是否被 others 中共线段的并集覆盖（拆分/合并形态）。

    只认共线覆盖：对方段两端到本段直线的垂距均在容差内，投影区间
    并集盖满本段（间隙与端部余量均不超过容差）。不做几何猜测，
    覆盖成立只降级披露、不报 finding。
    """
    (ax, ay), (bx, by) = segment
    length = math.hypot(bx - ax, by - ay)
    if length <= tolerance_mm:
        return False
    ux, uy = (bx - ax) / length, (by - ay) / length
    intervals: list[tuple[float, float]] = []
    for (cx, cy), (dx, dy) in others:
        if abs((cx - ax) * uy - (cy - ay) * ux) > tolerance_mm:
            continue
        if abs((dx - ax) * uy - (dy - ay) * ux) > tolerance_mm:
            continue
        t1 = (cx - ax) * ux + (cy - ay) * uy
        t2 = (dx - ax) * ux + (dy - ay) * uy
        lo = max(min(t1, t2), -tolerance_mm)
        hi = min(max(t1, t2), length + tolerance_mm)
        if hi >= lo:
            intervals.append((lo, hi))
    covered_to = 0.0
    for lo, hi in sorted(intervals):
        if lo > covered_to + tolerance_mm:
            return False
        covered_to = max(covered_to, hi)
    return covered_to >= length - tolerance_mm


def _match_track_segments(
    model: PcbModel,
    layers: Sequence[tuple[GerberLayer, str, str]],
    tolerance_mm: float,
    *,
    unmapped_track_segment_count: int = 0,
) -> tuple[list[Finding], dict[str, object] | None]:
    """Gerber 绘制走线段与源 LINE 逐层对账（Round NH）。

    layers 为 (Gerber 层, 源 layerId, 层标签)。段集双向匹配；
    残余段被对方共线并集覆盖时按拆分/合并降级披露。弧段、region
    内段不参与段匹配；未映射层有绘制段、该层有弧段、或
    step-repeat 块未展开（畸形/嵌套/未闭合/降级/跨边界续画，
    Round NQ）时 MISSING 不可证明、抑制并计数；格式良好块内
    绘制段已展开实例段，不再抑制。零差且零披露时 notes=None，
    报告 schema 不加键。
    """
    if not layers:
        if not unmapped_track_segment_count and not (
            model.arc_record_uncovered_count
        ):
            return [], None
        notes: dict[str, object] = {
            "method": "track-segment-per-layer",
            "status": "unmapped",
            "source_line_count": len(model.lines),
            "gerber_drawn_segment_count": 0,
            "matched_count": 0,
            "missing_count": 0,
            "extra_count": 0,
        }
        if unmapped_track_segment_count:
            notes["unmapped_track_segment_count"] = (
                unmapped_track_segment_count
            )
        if model.arc_record_uncovered_count:
            notes["arc_record_uncovered_count"] = (
                model.arc_record_uncovered_count
            )
        return [], notes

    findings: list[Finding] = []
    counts = {
        "source_line_count": 0,
        "gerber_drawn_segment_count": 0,
        "matched_count": 0,
        "missing_count": 0,
        "extra_count": 0,
        "ambiguous_source_line_count": 0,
        "ambiguous_gerber_segment_count": 0,
        "split_merge_covered_source_count": 0,
        "split_merge_covered_gerber_count": 0,
        "arc_track_segment_count": 0,
        "region_track_segment_count": 0,
        "width_mismatch_count": 0,
        "width_uncovered_count": 0,
        "degenerate_source_line_count": 0,
        "degenerate_gerber_segment_count": 0,
        "missing_suppressed_count": 0,
        "unavailable_source_line_count": 0,
        "arc_record_uncovered_count": model.arc_record_uncovered_count,
    }
    mapped_layer_ids = {layer_id for _layer, layer_id, _label in layers}
    without_mapped = sum(
        1 for line in model.lines if line.layer_id not in mapped_layer_ids
    )

    for layer, layer_id, label in layers:
        source_all = [line for line in model.lines if line.layer_id == layer_id]
        drawn = layer.drawn_track_segments
        if not layer.track_section_present and not drawn:
            # 无 Track 区块：与过孔无 Via 区块同口径，只披露不报。
            counts["unavailable_source_line_count"] += len(source_all)
            continue
        arc_segments = [seg for seg in drawn if seg.arc and not seg.region]
        counts["arc_track_segment_count"] += len(arc_segments)
        counts["region_track_segment_count"] += sum(
            1 for seg in drawn if seg.region
        )
        straight = [seg for seg in drawn if not seg.arc and not seg.region]
        source: list[TrackSource] = []
        for line in source_all:
            if math.hypot(
                line.end_mm[0] - line.start_mm[0],
                line.end_mm[1] - line.start_mm[1],
            ) <= tolerance_mm:
                counts["degenerate_source_line_count"] += 1
            else:
                source.append(line)
        gerber: list[DrawnTrackSegment] = []
        for seg in straight:
            if math.hypot(
                seg.end[0] - seg.start[0], seg.end[1] - seg.start[1]
            ) <= tolerance_mm:
                counts["degenerate_gerber_segment_count"] += 1
            else:
                gerber.append(seg)
        counts["source_line_count"] += len(source)
        counts["gerber_drawn_segment_count"] += len(gerber)

        source_segments = [(line.start_mm, line.end_mm) for line in source]
        gerber_segments = [(seg.start, seg.end) for seg in gerber]
        candidates: list[list[int]] = [
            [
                j
                for j, gerber_segment in enumerate(gerber_segments)
                if _segment_matches(source_segment, gerber_segment, tolerance_mm)
            ]
            for source_segment in source_segments
        ]
        counts["ambiguous_source_line_count"] += sum(
            1 for options in candidates if len(options) > 1
        )
        counts["ambiguous_gerber_segment_count"] += sum(
            1
            for j in range(len(gerber))
            if sum(1 for options in candidates if j in options) > 1
        )
        # 最大二分匹配（增广路），避免贪心顺序把可匹配段误报残余。
        matched_gerber_for_source: dict[int, int] = {}
        matched_source_for_gerber: dict[int, int] = {}

        def augment(source_index: int, seen: set[int]) -> bool:
            for gerber_index in candidates[source_index]:
                if gerber_index in seen:
                    continue
                seen.add(gerber_index)
                owner = matched_source_for_gerber.get(gerber_index)
                if owner is None or augment(owner, seen):
                    matched_gerber_for_source[source_index] = gerber_index
                    matched_source_for_gerber[gerber_index] = source_index
                    return True
            return False

        for source_index in range(len(source)):
            augment(source_index, set())
        counts["matched_count"] += len(matched_gerber_for_source)

        # 线宽对账只对已匹配段：C 光圈直径 vs 源 width；非 C/未知
        # 光圈/源宽未知降级计数，超差计数披露，均不另报 finding。
        for source_index, gerber_index in matched_gerber_for_source.items():
            line = source[source_index]
            seg = gerber[gerber_index]
            aperture = (
                layer.apertures.get(seg.aperture)
                if seg.aperture is not None
                else None
            )
            size, _reason = _aperture_size_mm(layer, seg.aperture)
            if (
                size is None
                or aperture is None
                or str(aperture.get("shape", "")) != "C"
                or line.width_mm <= 0
            ):
                counts["width_uncovered_count"] += 1
            elif abs(size[0] - line.width_mm) > tolerance_mm:
                counts["width_mismatch_count"] += 1

        suppress_missing = bool(
            unmapped_track_segment_count
            or arc_segments
            or layer.step_repeat_track_suppression_required
        )
        for source_index, line in enumerate(source):
            if source_index in matched_gerber_for_source:
                continue
            if _segment_covered_by_union(
                source_segments[source_index], gerber_segments, tolerance_mm
            ):
                counts["split_merge_covered_source_count"] += 1
                continue
            if suppress_missing:
                counts["missing_suppressed_count"] += 1
                continue
            counts["missing_count"] += 1
            _append_finding(
                findings,
                "GERBER_TRACK_MISSING",
                f"铜皮 Gerber 缺少源工程走线段（{label}，网络 "
                f"{line.net or '-'}，{line.start_mm[0]:.3f},"
                f"{line.start_mm[1]:.3f} mm → {line.end_mm[0]:.3f},"
                f"{line.end_mm[1]:.3f} mm）",
                net=line.net or None,
                x=(line.start_mm[0] + line.end_mm[0]) / 2,
                y=(line.start_mm[1] + line.end_mm[1]) / 2,
                detail={
                    "source": "pcb",
                    "layer": label,
                    "source_layer_id": layer_id,
                    "net": line.net or None,
                    "source_start_mm": [
                        round(line.start_mm[0], 6),
                        round(line.start_mm[1], 6),
                    ],
                    "source_end_mm": [
                        round(line.end_mm[0], 6),
                        round(line.end_mm[1], 6),
                    ],
                    "width_mm": round(line.width_mm, 6),
                    "tolerance_mm": tolerance_mm,
                    "match_mode": "track-segment-per-layer",
                },
            )
        for gerber_index, seg in enumerate(gerber):
            if gerber_index in matched_source_for_gerber:
                continue
            if _segment_covered_by_union(
                gerber_segments[gerber_index], source_segments, tolerance_mm
            ):
                counts["split_merge_covered_gerber_count"] += 1
                continue
            counts["extra_count"] += 1
            _append_finding(
                findings,
                "GERBER_TRACK_EXTRA",
                f"铜皮 Gerber 走线段没有对应的源工程走线（{label}，"
                f"{seg.start[0]:.3f},{seg.start[1]:.3f} mm → "
                f"{seg.end[0]:.3f},{seg.end[1]:.3f} mm）",
                x=(seg.start[0] + seg.end[0]) / 2,
                y=(seg.start[1] + seg.end[1]) / 2,
                detail={
                    "source": "gerber",
                    "layer": label,
                    "source_layer_id": layer_id,
                    "start_mm": [round(seg.start[0], 6), round(seg.start[1], 6)],
                    "end_mm": [round(seg.end[0], 6), round(seg.end[1], 6)],
                    "aperture": seg.aperture,
                    "tolerance_mm": tolerance_mm,
                    "match_mode": "track-segment-per-layer",
                },
            )

    disclosure_keys = [
        key
        for key in counts
        if key
        not in (
            "source_line_count",
            "gerber_drawn_segment_count",
            "matched_count",
            "missing_count",
            "extra_count",
        )
        and counts[key]
    ]
    if not (
        counts["missing_count"]
        or counts["extra_count"]
        or disclosure_keys
        or without_mapped
        or unmapped_track_segment_count
    ):
        return findings, None
    if counts["missing_count"] or counts["extra_count"]:
        status = "degraded"
    elif counts["unavailable_source_line_count"] and not counts["matched_count"]:
        status = "unavailable"
    else:
        status = "matched"
    notes: dict[str, object] = {
        "method": "track-segment-per-layer",
        "status": status,
        "source_line_count": counts["source_line_count"],
        "gerber_drawn_segment_count": counts["gerber_drawn_segment_count"],
        "matched_count": counts["matched_count"],
        "missing_count": counts["missing_count"],
        "extra_count": counts["extra_count"],
    }
    for key in disclosure_keys:
        notes[key] = counts[key]
    if without_mapped:
        notes["source_lines_without_mapped_layer_count"] = without_mapped
    if unmapped_track_segment_count:
        notes["unmapped_track_segment_count"] = unmapped_track_segment_count
    return findings, notes


def _ring_metrics(
    ring: Sequence[Point],
) -> tuple[float, float, Point] | None:
    """单环 (面积 mm², 周长 mm, 质心 mm)；退化/未闭合返回 None。

    环序/方向无关（面积取绝对值）；重复闭合点先剥掉。Gerber 环
    须显式闭合（首尾重合，容差外不猜补边），源环解析时已保证。
    """
    points = list(ring)
    if len(points) >= 2 and points[0] == points[-1]:
        points.pop()
    if len(set(points)) < 3:
        return None
    twice_area = 0.0
    perimeter = 0.0
    centroid_x = 0.0
    centroid_y = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        cross = x1 * y2 - x2 * y1
        twice_area += cross
        perimeter += math.hypot(x2 - x1, y2 - y1)
        centroid_x += (x1 + x2) * cross
        centroid_y += (y1 + y2) * cross
    if twice_area == 0 or perimeter == 0:
        return None
    factor = 1.0 / (3.0 * twice_area)
    return (
        abs(twice_area) / 2.0,
        perimeter,
        (centroid_x * factor, centroid_y * factor),
    )


def _gerber_arc_sweep(
    start: Point,
    end: Point,
    offset: Point,
    clockwise: bool,
    single_quadrant: bool,
    tolerance_mm: float,
) -> tuple[Point, float, float] | None:
    """Gerber 弧边 → (圆心, 半径, 有符号扫掠)；不可判返回 None。

    圆心 = 起点 + I/J，G03 扫掠为正、G02 为负。半径为零、端点
    不在圆上（超容差）、扫掠为零（终点与起点同方向但不重合，
    0/整圆歧义）一律 None。起点=终点：G75 多象限（及未声明的
    既有口径）按整圆 ``θ=±2π``；G74 单象限（Round NM）不按
    整圆、扫掠超 90° 与单象限语义矛盾，均 None 降级，不猜。
    """
    radius = math.hypot(offset[0], offset[1])
    if radius == 0:
        return None
    center = (start[0] + offset[0], start[1] + offset[1])
    if (
        abs(math.hypot(end[0] - center[0], end[1] - center[1]) - radius)
        > tolerance_mm
    ):
        return None
    if start == end:
        if single_quadrant:
            return None
        sweep = -2.0 * math.pi if clockwise else 2.0 * math.pi
    else:
        angle0 = math.atan2(start[1] - center[1], start[0] - center[0])
        angle1 = math.atan2(end[1] - center[1], end[0] - center[0])
        if clockwise:
            sweep = -((angle0 - angle1) % (2.0 * math.pi))
        else:
            sweep = (angle1 - angle0) % (2.0 * math.pi)
        if sweep == 0:
            return None
        if single_quadrant and abs(sweep) > math.pi / 2.0 + 1e-9:
            return None
    return center, radius, sweep


def _gerber_ring_signed_metrics(
    ring: Sequence[Point],
    arc_by_edge: dict[int, tuple[Point, bool, bool]],
    tolerance_mm: float,
) -> tuple[float, float, float, float, int, int] | None:
    """单环 → (带符号面积, 周长, 一阶矩 Mx, My, 弧边数, 边数)。

    面积/一阶矩 = 弦多边形 shoelace/一阶矩加每弧边圆弧段修正
    （见 ``_arc_segment_correction`` 与 ``_gerber_arc_sweep``）；
    周长弧边取 ``r|θ|``。环须显式闭合（首尾精确重合）；弧边
    不可判、退化面积（带符号面积为零）一律 None，不猜。环向
    决定带符号面积/一阶矩符号，质心 = 一阶矩/带符号面积。
    """
    if len(ring) < 2 or ring[0] != ring[-1]:
        return None
    twice_area = 0.0
    perimeter = 0.0
    moment_x = 0.0
    moment_y = 0.0
    for edge_index, (start, end) in enumerate(zip(ring, ring[1:])):
        cross = start[0] * end[1] - end[0] * start[1]
        twice_area += cross
        moment_x += (start[0] + end[0]) * cross / 6.0
        moment_y += (start[1] + end[1]) * cross / 6.0
        arc = arc_by_edge.get(edge_index)
        if arc is None:
            perimeter += math.hypot(end[0] - start[0], end[1] - start[1])
            continue
        offset, clockwise, single_quadrant = arc
        resolved = _gerber_arc_sweep(
            start, end, offset, clockwise, single_quadrant, tolerance_mm
        )
        if resolved is None:
            return None
        center, radius, sweep = resolved
        twice_corr, corr_x, corr_y = _arc_segment_correction(
            start, end, center, radius, sweep
        )
        twice_area += twice_corr
        moment_x += corr_x
        moment_y += corr_y
        perimeter += radius * abs(sweep)
    signed_area = twice_area / 2.0
    if signed_area == 0 or perimeter == 0:
        return None
    return (
        signed_area,
        perimeter,
        moment_x,
        moment_y,
        len(arc_by_edge),
        len(ring) - 1,
    )


def _region_arc_edges_by_ring(
    region: GerberRegion,
) -> list[dict[int, tuple[Point, bool, bool]]] | None:
    """region 弧边按环分组；缺 I/J、索引越界、重复边一律 None。"""
    by_ring: list[dict[int, tuple[Point, bool, bool]]] = [
        {} for _ring in region.rings
    ]
    for entry in region.arc_edges:
        ring_index, edge_index, offset, clockwise = entry[:4]
        single_quadrant = entry[4] if len(entry) > 4 else False
        if offset is None:
            return None
        if not 0 <= ring_index < len(region.rings):
            return None
        if not 0 <= edge_index < len(region.rings[ring_index]) - 1:
            return None
        if edge_index in by_ring[ring_index]:
            return None
        by_ring[ring_index][edge_index] = (
            offset,
            clockwise,
            single_quadrant,
        )
    return by_ring


def _gerber_arc_region_metrics(
    region: GerberRegion, tolerance_mm: float
) -> tuple[float, float, int, Point, int] | None:
    """单环弧边 Gerber region → (面积 mm², 周长 mm, 弧边数, 质心, 边数)。

    精确口径见 ``_gerber_ring_signed_metrics``；G74 单象限弧
    起点=终点或扫掠超 90° 不可判（Round NM），G75 起点=终点
    按整圆。多环、未闭合（G36 无 G37 或首尾不精确重合）、缺
    I/J、退化面积一律 None，保留既有计数降级，不猜。
    """
    if region.unclosed or not region.arc or len(region.rings) != 1:
        return None
    by_ring = _region_arc_edges_by_ring(region)
    if by_ring is None or not by_ring[0]:
        return None
    metrics = _gerber_ring_signed_metrics(
        region.rings[0], by_ring[0], tolerance_mm
    )
    if metrics is None:
        return None
    signed_area, perimeter, moment_x, moment_y, arcs, edges = metrics
    centroid = (moment_x / signed_area, moment_y / signed_area)
    return abs(signed_area), perimeter, arcs, centroid, edges


def _point_segment_distance(
    point: Point, start: Point, end: Point
) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    t = (
        (point[0] - start[0]) * dx + (point[1] - start[1]) * dy
    ) / length_sq
    t = max(0.0, min(1.0, t))
    return math.hypot(
        point[0] - (start[0] + t * dx), point[1] - (start[1] + t * dy)
    )


def _segments_distance(
    a1: Point, a2: Point, b1: Point, b2: Point
) -> float:
    """两线段最小距离；相交/相切为 0。"""

    def orient(p: Point, q: Point, r: Point) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (
            r[0] - p[0]
        )

    def on_segment(p: Point, q: Point, r: Point) -> bool:
        return (
            min(p[0], r[0]) <= q[0] <= max(p[0], r[0])
            and min(p[1], r[1]) <= q[1] <= max(p[1], r[1])
        )

    o1, o2 = orient(a1, a2, b1), orient(a1, a2, b2)
    o3, o4 = orient(b1, b2, a1), orient(b1, b2, a2)
    if (
        (o1 > 0) != (o2 > 0)
        and (o3 > 0) != (o4 > 0)
        and o1 != 0
        and o2 != 0
        and o3 != 0
        and o4 != 0
    ):
        return 0.0
    if o1 == 0 and on_segment(a1, b1, a2):
        return 0.0
    if o2 == 0 and on_segment(a1, b2, a2):
        return 0.0
    if o3 == 0 and on_segment(b1, a1, b2):
        return 0.0
    if o4 == 0 and on_segment(b1, a2, b2):
        return 0.0
    return min(
        _point_segment_distance(a1, b1, b2),
        _point_segment_distance(a2, b1, b2),
        _point_segment_distance(b1, a1, a2),
        _point_segment_distance(b2, a1, a2),
    )


def _ring_polyline(
    ring: Sequence[Point],
    arc_by_edge: dict[int, tuple[Point, bool, bool]],
    tolerance_mm: float,
    sagitta_mm: float,
) -> list[Point] | None:
    """环界折线近似（不含重复闭合点），仅供嵌套/相交判定。

    弧边按弦高不超过 ``sagitta_mm`` 细分，折线与真弧界距离
    不超过弦高；调用方以远大于弦高的间隔门判定嵌套与相交，
    故近似不改变判定。弧边不可判或细分点数超上限返回 None。
    """
    points: list[Point] = []
    for edge_index, (start, end) in enumerate(zip(ring, ring[1:])):
        points.append(start)
        arc = arc_by_edge.get(edge_index)
        if arc is None:
            continue
        offset, clockwise, single_quadrant = arc
        resolved = _gerber_arc_sweep(
            start, end, offset, clockwise, single_quadrant, tolerance_mm
        )
        if resolved is None:
            return None
        center, radius, sweep = resolved
        step = math.sqrt(8.0 * sagitta_mm / radius)
        steps = max(1, math.ceil(abs(sweep) / step))
        if steps > 4096:
            return None
        angle0 = math.atan2(start[1] - center[1], start[0] - center[0])
        for index in range(1, steps):
            angle = angle0 + sweep * index / steps
            points.append(
                (
                    center[0] + radius * math.cos(angle),
                    center[1] + radius * math.sin(angle),
                )
            )
        if len(points) > 4096:
            return None
    return points


def _point_in_polyline(point: Point, polyline: Sequence[Point]) -> bool:
    """射线法点在闭合折线内判定；调用方保证点远离环界。"""
    inside = False
    for (x1, y1), (x2, y2) in zip(
        polyline, list(polyline[1:]) + list(polyline[:1])
    ):
        if (y1 > point[1]) != (y2 > point[1]):
            cross_x = x1 + (point[1] - y1) * (x2 - x1) / (y2 - y1)
            if point[0] < cross_x:
                inside = not inside
    return inside


def _gerber_multi_ring_arc_region_metrics(
    region: GerberRegion, tolerance_mm: float
) -> tuple[float, float, int, Point, int] | None:
    """多环弧边 Gerber region → (净面积, 周长和, 弧边数, 质心, 环数)。

    只在可安全判定子集内成立（Round NM，只披露、不进浇铜匹
    配）：至少两环且含弧边；各环显式闭合且带符号面积/一阶矩
    可判（缺 I/J、G74 起点=终点或扫掠超 90°、端点不在圆上
    一律不可判）；环界互不接触/相交（间隔须超容差门）、单环
    不自交/不回折；嵌套深度由环界折线近似判定（弦高远小于
    间隔门，判定不受近似影响）；环向须与深度奇偶一致（深度
    偶数环同向、奇数环反向），使带符号合成与外减挖空一致。
    净面积 = Σ (-1)^深度 × |环面积|，一阶矩同号合成，质心
    = 净一阶矩/净面积；周长为各环周长和。任一条件不满足
    （含环向与嵌套不一致、相交/相切、未闭合）返回 None，
    保留降级计数，不猜挖空/孤岛语义。
    """
    if region.unclosed or not region.arc or len(region.rings) < 2:
        return None
    by_ring = _region_arc_edges_by_ring(region)
    if by_ring is None or not any(by_ring):
        return None
    sagitta = min(max(tolerance_mm, 1e-4), 0.01) / 20.0
    margin = max(tolerance_mm, 10.0 * sagitta)
    ring_metrics: list[tuple[float, float, float, float, int, int]] = []
    polylines: list[list[Point]] = []
    for ring, arc_by_edge in zip(region.rings, by_ring):
        metrics = _gerber_ring_signed_metrics(
            ring, arc_by_edge, tolerance_mm
        )
        if metrics is None or abs(metrics[0]) <= tolerance_mm * tolerance_mm:
            return None
        polyline = _ring_polyline(
            ring, arc_by_edge, tolerance_mm, sagitta
        )
        if polyline is None or len(polyline) < 3:
            return None
        # 单环不回折：相邻折线段共线反向即尖刺退化，不判。
        count = len(polyline)
        for index in range(count):
            prev = polyline[index - 1]
            vertex = polyline[index]
            nxt = polyline[(index + 1) % count]
            v1 = (vertex[0] - prev[0], vertex[1] - prev[1])
            v2 = (nxt[0] - vertex[0], nxt[1] - vertex[1])
            if v1 == (0.0, 0.0) or v2 == (0.0, 0.0):
                return None
            cross = v1[0] * v2[1] - v1[1] * v2[0]
            dot = v1[0] * v2[0] + v1[1] * v2[1]
            if cross == 0 and dot < 0:
                return None
        # 单环不自交/自触：非相邻折线段间隔须超门。
        for i in range(count):
            a1, a2 = polyline[i], polyline[(i + 1) % count]
            for j in range(i + 2, count):
                if i == 0 and j == count - 1:
                    continue
                b1, b2 = polyline[j], polyline[(j + 1) % count]
                if _segments_distance(a1, a2, b1, b2) <= margin:
                    return None
        ring_metrics.append(metrics)
        polylines.append(polyline)
    # 环界互不接触/相交，嵌套深度才可判。
    for i in range(len(polylines)):
        for j in range(i + 1, len(polylines)):
            for a_index in range(len(polylines[i])):
                a1 = polylines[i][a_index]
                a2 = polylines[i][(a_index + 1) % len(polylines[i])]
                for b_index in range(len(polylines[j])):
                    b1 = polylines[j][b_index]
                    b2 = polylines[j][
                        (b_index + 1) % len(polylines[j])
                    ]
                    if _segments_distance(a1, a2, b1, b2) <= margin:
                        return None
    depths: list[int] = []
    for j, polyline in enumerate(polylines):
        representative = polyline[0]
        depth = sum(
            1
            for i, other in enumerate(polylines)
            if i != j and _point_in_polyline(representative, other)
        )
        depths.append(depth)
    outer_sign = 0.0
    for metrics, depth in zip(ring_metrics, depths):
        sign = 1.0 if metrics[0] > 0 else -1.0
        if depth % 2 == 0:
            if outer_sign == 0:
                outer_sign = sign
            elif sign != outer_sign:
                return None
        elif outer_sign and sign != -outer_sign:
            return None
    # 奇数深度环可能先于偶数深度环出现，环向一致性复核一遍。
    for metrics, depth in zip(ring_metrics, depths):
        sign = 1.0 if metrics[0] > 0 else -1.0
        expected = outer_sign if depth % 2 == 0 else -outer_sign
        if sign != expected:
            return None
    net_area = 0.0
    net_moment_x = 0.0
    net_moment_y = 0.0
    perimeter = 0.0
    arc_count = 0
    for metrics, depth in zip(ring_metrics, depths):
        signed_area, ring_perimeter, moment_x, moment_y, arcs, _e = (
            metrics
        )
        depth_sign = 1.0 if depth % 2 == 0 else -1.0
        orientation_sign = 1.0 if signed_area > 0 else -1.0
        net_area += depth_sign * abs(signed_area)
        net_moment_x += depth_sign * orientation_sign * moment_x
        net_moment_y += depth_sign * orientation_sign * moment_y
        perimeter += ring_perimeter
        arc_count += arcs
    if net_area <= tolerance_mm * tolerance_mm or perimeter == 0:
        return None
    centroid = (net_moment_x / net_area, net_moment_y / net_area)
    return net_area, perimeter, arc_count, centroid, len(region.rings)


def _match_pour_regions(
    model: PcbModel,
    layers: Sequence[tuple[GerberLayer, str, str]],
    tolerance_mm: float,
    *,
    unmapped_region_count: int = 0,
    unmapped_clear_region_count: int = 0,
) -> dict[str, object] | None:
    """Gerber dark region 与源浇铜逐层面积/周长对账（Round NI）。

    只披露、不报 finding：源 POUR 是意图外框，Gerber region 是
    最终铜皮，避让挖空/孤岛删除 legitimately 改变面积与环数，
    面积差不可证明生产包错误。单环精确匹配（质心容差内且面积/
    周长在边界带容差内）静默；其余一律动态计数并给 reason。
    单环弧边源浇铜与弧边 Gerber region（Round NL）以精确面积/
    周长/质心同口径进匹配，弧参与的 matched/unmatched 与
    mismatch 差值另动态披露；可判多环弧边 region（Round NM）
    只披露净面积/周长/质心、不进匹配；不可判弧边（嵌套/环向
    不一致、未闭合、缺 I/J、退化）与未映射层弧边保留降级
    计数，不猜。零差且零披露时返回 None，报告 schema 不加键。
    """
    counts = {
        "source_pour_count": 0,
        "gerber_region_count": 0,
        "matched_count": 0,
        "area_perimeter_mismatch_count": 0,
        "unmatched_source_pour_count": 0,
        "unmatched_gerber_region_count": 0,
        "multi_ring_region_count": 0,
        "multi_ring_arc_region_count": 0,
        "arc_or_unclosed_region_count": 0,
        "degenerate_region_count": 0,
        "clear_region_count": unmapped_clear_region_count,
        "clear_arc_region_count": 0,
        "clear_multi_ring_arc_region_count": 0,
        "source_pour_uncovered_count": model.pour_uncovered_count,
        "source_arc_segment_count": model.source_arc_segment_count,
        "source_pours_without_mapped_layer_count": 0,
        "unmapped_region_count": unmapped_region_count,
    }
    mapped_layer_ids = {layer_id for _layer, layer_id, _label in layers}
    counts["source_pours_without_mapped_layer_count"] = sum(
        1 for pour in model.pours if pour.layer_id not in mapped_layer_ids
    ) + sum(
        1
        for probe in model.arc_pour_probes
        if probe.layer_id not in mapped_layer_ids
    )
    # 弧边精确面积/周长/质心（Round NK/NL）：可判单环弧边进
    # 披露匹配并另记 arc_pour_matching；无弧边参与时不加键。
    gerber_arc_probes: list[dict[str, object]] = []
    # 可判多环弧边 region 净面积披露（Round NM）：不进匹配。
    multi_ring_arc_probes: list[dict[str, object]] = []
    # clear 极性弧边 region 精确面积/质心披露（Round NN）：
    # 只披露、不进匹配、不计 unmatched、不报 finding。
    clear_arc_probes: list[dict[str, object]] = []
    clear_multi_ring_arc_probes: list[dict[str, object]] = []
    arc_matching = {
        "matched_count": 0,
        "area_perimeter_mismatch_count": 0,
        "unmatched_source_arc_pour_count": 0,
        "unmatched_gerber_arc_region_count": 0,
    }
    arc_mismatch_deltas: list[dict[str, object]] = []
    arc_participated = False

    for layer, layer_id, _label in layers:
        counts["clear_region_count"] += layer.clear_region_count
        source = [pour for pour in model.pours if pour.layer_id == layer_id]
        source_metrics: list[tuple[float, float, Point] | None] = [
            _ring_metrics(pour.ring_mm) for pour in source
        ]
        source_vertex_counts = [len(pour.ring_mm) for pour in source]
        source_is_arc = [False] * len(source)
        for probe in model.arc_pour_probes:
            if probe.layer_id != layer_id:
                continue
            source_metrics.append(
                (probe.area_mm2, probe.perimeter_mm, probe.centroid_mm)
            )
            source_vertex_counts.append(probe.edge_count)
            source_is_arc.append(True)
        gerber_metrics: list[tuple[float, float, Point] | None] = []
        gerber_vertex_counts: list[int] = []
        gerber_is_arc: list[bool] = []
        for region in layer.regions:
            counts["gerber_region_count"] += 1
            if region.arc:
                probe = _gerber_arc_region_metrics(region, tolerance_mm)
                multi_probe = (
                    _gerber_multi_ring_arc_region_metrics(
                        region, tolerance_mm
                    )
                    if probe is None and len(region.rings) >= 2
                    else None
                )
                if multi_probe is not None:
                    # 可判多环弧边（Round NM）：净面积/质心只
                    # 披露，不进浇铜匹配、不计 unmatched。
                    counts["multi_ring_arc_region_count"] += 1
                    multi_ring_arc_probes.append(
                        {
                            "area_mm2": round(multi_probe[0], 6),
                            "perimeter_mm": round(multi_probe[1], 6),
                            "arc_segment_count": multi_probe[2],
                            "centroid_x_mm": round(multi_probe[3][0], 6),
                            "centroid_y_mm": round(multi_probe[3][1], 6),
                            "ring_count": multi_probe[4],
                        }
                    )
                    gerber_metrics.append(None)
                    gerber_vertex_counts.append(0)
                    gerber_is_arc.append(False)
                elif probe is None:
                    # 不可判弧边/未闭合：保留降级计数，不猜。
                    counts["arc_or_unclosed_region_count"] += 1
                    gerber_metrics.append(None)
                    gerber_vertex_counts.append(0)
                    gerber_is_arc.append(False)
                else:
                    gerber_arc_probes.append(
                        {
                            "area_mm2": round(probe[0], 6),
                            "perimeter_mm": round(probe[1], 6),
                            "arc_segment_count": probe[2],
                            "centroid_x_mm": round(probe[3][0], 6),
                            "centroid_y_mm": round(probe[3][1], 6),
                        }
                    )
                    if probe[0] <= tolerance_mm * tolerance_mm:
                        counts["degenerate_region_count"] += 1
                    gerber_metrics.append((probe[0], probe[1], probe[3]))
                    gerber_vertex_counts.append(probe[4])
                    gerber_is_arc.append(True)
            elif len(region.rings) != 1:
                # 多环：挖空/孤岛/切入语义不可判，不按净面积猜。
                counts["multi_ring_region_count"] += 1
                gerber_metrics.append(None)
                gerber_vertex_counts.append(0)
                gerber_is_arc.append(False)
            elif (
                len(region.rings[0]) < 2
                or math.hypot(
                    region.rings[0][0][0] - region.rings[0][-1][0],
                    region.rings[0][0][1] - region.rings[0][-1][1],
                )
                > tolerance_mm
            ):
                counts["arc_or_unclosed_region_count"] += 1
                gerber_metrics.append(None)
                gerber_vertex_counts.append(0)
                gerber_is_arc.append(False)
            else:
                metrics = _ring_metrics(region.rings[0])
                if metrics is None or metrics[0] <= tolerance_mm * tolerance_mm:
                    counts["degenerate_region_count"] += 1
                gerber_metrics.append(metrics)
                gerber_vertex_counts.append(len(region.rings[0]))
                gerber_is_arc.append(False)
        for region in layer.clear_regions:
            if not region.arc:
                continue
            probe = _gerber_arc_region_metrics(region, tolerance_mm)
            if probe is not None:
                if probe[0] <= tolerance_mm * tolerance_mm:
                    # 退化 clear 弧边 region：保留 clear_region_count
                    # 降级，不披露零面积/不猜。
                    continue
                counts["clear_arc_region_count"] += 1
                clear_arc_probes.append(
                    {
                        "area_mm2": round(probe[0], 6),
                        "perimeter_mm": round(probe[1], 6),
                        "arc_segment_count": probe[2],
                        "centroid_x_mm": round(probe[3][0], 6),
                        "centroid_y_mm": round(probe[3][1], 6),
                    }
                )
            elif len(region.rings) >= 2:
                multi_probe = _gerber_multi_ring_arc_region_metrics(
                    region, tolerance_mm
                )
                if multi_probe is None:
                    continue
                counts["clear_arc_region_count"] += 1
                counts["clear_multi_ring_arc_region_count"] += 1
                clear_multi_ring_arc_probes.append(
                    {
                        "area_mm2": round(multi_probe[0], 6),
                        "perimeter_mm": round(multi_probe[1], 6),
                        "arc_segment_count": multi_probe[2],
                        "centroid_x_mm": round(multi_probe[3][0], 6),
                        "centroid_y_mm": round(multi_probe[3][1], 6),
                        "ring_count": multi_probe[4],
                    }
                )
        counts["source_pour_count"] += len(source_metrics)
        decidable_source = [
            index
            for index, metrics in enumerate(source_metrics)
            if metrics is not None
        ]
        counts["degenerate_region_count"] += len(source_metrics) - len(
            decidable_source
        )
        decidable_gerber = [
            index
            for index, metrics in enumerate(gerber_metrics)
            if metrics is not None and metrics[0] > tolerance_mm * tolerance_mm
        ]
        if any(source_is_arc[index] for index in decidable_source) or any(
            gerber_is_arc[index] for index in decidable_gerber
        ):
            arc_participated = True

        def close_centroid(
            source_index: int, gerber_index: int
        ) -> bool:
            source_centroid = source_metrics[source_index][2]  # type: ignore[index]
            gerber_centroid = gerber_metrics[gerber_index][2]  # type: ignore[index]
            return (
                math.hypot(
                    source_centroid[0] - gerber_centroid[0],
                    source_centroid[1] - gerber_centroid[1],
                )
                <= tolerance_mm
            )

        def exact_match(source_index: int, gerber_index: int) -> bool:
            source_area, source_perimeter, _ = source_metrics[  # type: ignore[misc]
                source_index
            ]
            gerber_area, gerber_perimeter, _ = gerber_metrics[  # type: ignore[misc]
                gerber_index
            ]
            # 边界带容差：每条边法向偏移容差时面积变化上界约
            # 周长×容差；周长变化上界约 2×顶点数×容差。
            area_tolerance = tolerance_mm * max(
                source_perimeter, gerber_perimeter
            )
            perimeter_tolerance = 2.0 * tolerance_mm * max(
                source_vertex_counts[source_index],
                gerber_vertex_counts[gerber_index],
            )
            return (
                close_centroid(source_index, gerber_index)
                and abs(source_area - gerber_area) <= area_tolerance
                and abs(source_perimeter - gerber_perimeter)
                <= perimeter_tolerance
            )

        # 最大二分匹配（与走线对账同口径），避免贪心顺序误报残余。
        candidates = {
            source_index: [
                gerber_index
                for gerber_index in decidable_gerber
                if exact_match(source_index, gerber_index)
            ]
            for source_index in decidable_source
        }
        matched_gerber_for_source: dict[int, int] = {}
        matched_source_for_gerber: dict[int, int] = {}

        def augment(source_index: int, seen: set[int]) -> bool:
            for gerber_index in candidates[source_index]:
                if gerber_index in seen:
                    continue
                seen.add(gerber_index)
                owner = matched_source_for_gerber.get(gerber_index)
                if owner is None or augment(owner, seen):
                    matched_gerber_for_source[source_index] = gerber_index
                    matched_source_for_gerber[gerber_index] = source_index
                    return True
            return False

        for source_index in decidable_source:
            augment(source_index, set())
        counts["matched_count"] += len(matched_gerber_for_source)
        arc_matching["matched_count"] += sum(
            1
            for source_index, gerber_index in (
                matched_gerber_for_source.items()
            )
            if source_is_arc[source_index] or gerber_is_arc[gerber_index]
        )

        # 残余同质心配对 = 同一块浇铜面积/周长超差（避让挖空等
        # legitimately 改变面积）；配不上才是单侧未匹配。两者都
        # 只计数披露，不报 finding。
        residual_source = [
            index
            for index in decidable_source
            if index not in matched_gerber_for_source
        ]
        residual_gerber = [
            index
            for index in decidable_gerber
            if index not in matched_source_for_gerber
        ]
        paired_gerber: set[int] = set()
        for source_index in residual_source:
            partner = next(
                (
                    gerber_index
                    for gerber_index in residual_gerber
                    if gerber_index not in paired_gerber
                    and close_centroid(source_index, gerber_index)
                ),
                None,
            )
            if partner is None:
                counts["unmatched_source_pour_count"] += 1
                if source_is_arc[source_index]:
                    arc_matching[
                        "unmatched_source_arc_pour_count"
                    ] += 1
            else:
                paired_gerber.add(partner)
                counts["area_perimeter_mismatch_count"] += 1
                if source_is_arc[source_index] or gerber_is_arc[partner]:
                    arc_matching[
                        "area_perimeter_mismatch_count"
                    ] += 1
                    source_area, source_perimeter, source_centroid = (
                        source_metrics[source_index]  # type: ignore[misc]
                    )
                    gerber_area, gerber_perimeter, gerber_centroid = (
                        gerber_metrics[partner]  # type: ignore[misc]
                    )
                    arc_mismatch_deltas.append(
                        {
                            "area_delta_mm2": round(
                                gerber_area - source_area, 6
                            ),
                            "perimeter_delta_mm": round(
                                gerber_perimeter - source_perimeter, 6
                            ),
                            "centroid_delta_mm": round(
                                math.hypot(
                                    gerber_centroid[0]
                                    - source_centroid[0],
                                    gerber_centroid[1]
                                    - source_centroid[1],
                                ),
                                6,
                            ),
                            "source_arc": source_is_arc[source_index],
                            "gerber_arc": gerber_is_arc[partner],
                        }
                    )
        counts["unmatched_gerber_region_count"] += len(residual_gerber) - len(
            paired_gerber
        )
        arc_matching["unmatched_gerber_arc_region_count"] += sum(
            1
            for gerber_index in residual_gerber
            if gerber_index not in paired_gerber
            and gerber_is_arc[gerber_index]
        )

    disclosure_keys = [
        key
        for key in counts
        if key
        not in ("source_pour_count", "gerber_region_count", "matched_count")
        and counts[key]
    ]
    if not disclosure_keys and not arc_participated:
        return None
    notes: dict[str, object] = {
        "method": "pour-region-area-perimeter-per-layer",
        "status": "disclosed",
        "reason": (
            "source POUR is pour intent, Gerber region is final copper; "
            "area/perimeter differences are disclosed, not findings"
        ),
        "source_pour_count": counts["source_pour_count"],
        "gerber_region_count": counts["gerber_region_count"],
        "matched_count": counts["matched_count"],
    }
    for key in disclosure_keys:
        notes[key] = counts[key]
    if model.arc_pour_probes:
        notes["source_arc_pour_area_perimeter"] = [
            {
                "area_mm2": round(probe.area_mm2, 6),
                "perimeter_mm": round(probe.perimeter_mm, 6),
                "arc_segment_count": probe.arc_segment_count,
                "centroid_x_mm": round(probe.centroid_mm[0], 6),
                "centroid_y_mm": round(probe.centroid_mm[1], 6),
            }
            for probe in model.arc_pour_probes
        ]
    if gerber_arc_probes:
        notes["gerber_arc_region_area_perimeter"] = gerber_arc_probes
    if multi_ring_arc_probes:
        notes["gerber_multi_ring_arc_region_area_perimeter"] = (
            multi_ring_arc_probes
        )
        notes["multi_ring_arc_region_note"] = (
            "exact net area/perimeter/centroid disclosed for "
            "multi-ring arc-edge region(s) (outer minus holes by "
            "nesting depth and ring orientation); not included "
            "in pour matching, not findings"
        )
    if clear_arc_probes:
        notes["gerber_clear_arc_region_area_perimeter"] = clear_arc_probes
    if clear_multi_ring_arc_probes:
        notes[
            "gerber_clear_multi_ring_arc_region_area_perimeter"
        ] = clear_multi_ring_arc_probes
    if clear_arc_probes or clear_multi_ring_arc_probes:
        notes["clear_arc_region_note"] = (
            "exact area/perimeter/centroid disclosed for "
            "clear-polarity arc-edge region(s) (single-ring or "
            "decidable multi-ring net); disclosure only, not "
            "included in pour matching, not findings"
        )
    if arc_participated:
        notes["arc_pour_matching"] = {
            **arc_matching,
            "mismatch_deltas": arc_mismatch_deltas,
        }
    if model.arc_pour_probes or gerber_arc_probes:
        notes["arc_area_perimeter_note"] = (
            "exact arc-edge area/perimeter/centroid disclosed; "
            "single-ring arc-edge outlines on mapped layers are "
            "included in disclosure matching, not findings"
        )
    return notes


# ---------------------------------------------------------------------------
# 检查入口 + 报告结构
# ---------------------------------------------------------------------------


def _source_summary(model: PcbModel) -> dict[str, object]:
    pad_counts: dict[str, int] = {}
    for pad in model.pads:
        if pad.designator:
            pad_counts[pad.designator] = pad_counts.get(pad.designator, 0) + 1
    return {
        "file": model.path,
        "designators": sorted({component.designator for component in model.components.values()}),
        "components": [
            {
                "designator": component.designator,
                "x_mm": round(component.center_mm[0], 6),
                "y_mm": round(component.center_mm[1], 6),
                "pad_count": pad_counts.get(component.designator, 0),
            }
            for component in sorted(
                model.components.values(), key=lambda item: item.designator
            )
            if component.designator
        ],
        "pad_count": len(model.pads),
        "hole_count": len(model.holes),
    }


def _unreconciled_layers(package: dict) -> list[GerberLayer]:
    """铜皮层（及未被铜皮层清单收录的顶层）清单。"""
    layers = [entry["layer"] for entry in package.get("copper_layers", [])]
    top = package.get("top")
    top_source = package.get("top_source") or ""
    if top is not None and not any(
        entry["file"] == top_source for entry in package.get("copper_layers", [])
    ):
        layers.append(top)
    return layers


def _unreconciled_totals(package: dict) -> dict[str, int]:
    """铜皮层（及未被铜皮层清单收录的顶层）未对账图元计数合计。"""
    totals: dict[str, int] = {}
    for layer in _unreconciled_layers(package):
        for key, value in layer.unreconciled_counts.items():
            totals[key] = totals.get(key, 0) + value
    return totals


def _step_repeat_pitch_range_mm(
    package: dict,
) -> tuple[float, float, float, float] | None:
    """全包格式良好 step-repeat 块的 (min_i, max_i, min_j, max_j) mm。"""
    pitches = [
        pitch
        for layer in _unreconciled_layers(package)
        for pitch in layer.step_repeat_pitches_mm
    ]
    if not pitches:
        return None
    return (
        round(min(pitch[0] for pitch in pitches), 6),
        round(max(pitch[0] for pitch in pitches), 6),
        round(min(pitch[1] for pitch in pitches), 6),
        round(max(pitch[1] for pitch in pitches), 6),
    )


def _coverage(package: dict, bom_info: dict | None,
            pnp_info: dict | None, tolerance_mm: float,
            pad_size_uncovered: int = 0,
            via_notes: dict | None = None,
            track_notes: dict | None = None,
            pour_notes: dict | None = None,
            malformed_rotation_inputs: int = 0,
            malformed_mirror_inputs: int = 0,
            malformed_check4_pad_center_inputs: int = 0,
            malformed_check4_pad_size_inputs: int = 0,
            malformed_check4_pad_hole_inputs: int = 0,
            malformed_check4_position_inputs: int = 0,
            malformed_check4_via_center_inputs: int = 0,
            malformed_check4_via_hole_inputs: int = 0,
            malformed_check4_line_endpoint_inputs: int = 0,
            malformed_check4_line_width_inputs: int = 0,
            malformed_check4_layer_id_inputs: int = 0,
            malformed_check4_net_name_inputs: int = 0,
            malformed_check4_doc_type_inputs: int = 0,
            malformed_check4_layer_type_inputs: int = 0,
            malformed_check4_layer_name_inputs: int = 0,
            malformed_check4_pad_net_inputs: int = 0,
            malformed_check4_designator_value_inputs: int = 0,
            malformed_check4_pad_num_inputs: int = 0,
            malformed_check4_attr_key_inputs: int = 0,
            malformed_check4_attr_parent_id_inputs: int = 0,
            malformed_check4_pad_net_component_id_inputs: int = 0,
            malformed_check4_pad_net_pad_id_inputs: int = 0,
            malformed_check4_pad_net_number_inputs: int = 0,
            malformed_check4_layer_head_id_inputs: int = 0,
            malformed_check4_pad_id_inputs: int = 0,
            malformed_check4_component_id_inputs: int = 0,
            malformed_record_lines: int = 0,
            malformed_record_duplicate_keys: int = 0,
            malformed_record_nonfinite_constants: int = 0,
            source_designator_casefold_conflicts: int = 0
            ) -> dict[str, object]:
    coverage: dict[str, object] = {
        "bom": "by Designator set" if bom_info is not None else "not present",
        "pick_and_place": "by Designator set + Mid X/Mid Y" if pnp_info is not None else "not present",
        "gerber_top_copper": "line primitives" if package.get("top") is not None else "unavailable",
        "gerber_copper_layers": (
            f"{len(package.get('copper_layers', []))} copper layer(s) parsed: "
            + ", ".join(
                f"{entry['layer'].layer_name or entry['member']}({entry['member']})"
                for entry in package.get("copper_layers", [])
            )
            if package.get("copper_layers")
            else "unavailable"
        ),
        "gerber_pad_geometry": "stroke endpoints as pad centres per mapped copper layer"
        if package.get("copper_layers")
        else "unavailable",
        "drill": "Excellon holes" if package.get("drill_points") else (
            "referenced but zero holes" if package.get("drill_files") else "no drill file"
        ),
        "tolerance_mm": tolerance_mm,
    }
    # 包面畸形计数（Round TH）：非零才出现，零畸形基线逐字不变。
    for key, value in sorted((package.get("package_notes") or {}).items()):
        if value:
            coverage[key] = value
    totals = _unreconciled_totals(package)
    via_unreconciled = bool(via_notes) and bool(
        via_notes.get("duplicate_via_point_count")
        or via_notes.get("ambiguous_gerber_point_count")
        or via_notes.get("ambiguous_source_via_count")
        or via_notes.get("unmapped_via_point_count")
        or via_notes.get("status") in ("unavailable", "unmapped")
    )
    track_unreconciled = bool(track_notes) and bool(
        track_notes.get("ambiguous_source_line_count")
        or track_notes.get("ambiguous_gerber_segment_count")
        or track_notes.get("split_merge_covered_source_count")
        or track_notes.get("split_merge_covered_gerber_count")
        or track_notes.get("arc_track_segment_count")
        or track_notes.get("region_track_segment_count")
        or track_notes.get("width_mismatch_count")
        or track_notes.get("width_uncovered_count")
        or track_notes.get("degenerate_source_line_count")
        or track_notes.get("degenerate_gerber_segment_count")
        or track_notes.get("unmapped_track_segment_count")
        or track_notes.get("source_lines_without_mapped_layer_count")
        or track_notes.get("arc_record_uncovered_count")
        or track_notes.get("status") in ("unavailable", "unmapped")
    )
    if (
        totals
        or pad_size_uncovered
        or via_unreconciled
        or track_unreconciled
        or pour_notes
    ):
        parts = []
        if totals.get("regions"):
            parts.append(f"{totals['regions']} pour region(s)")
        if totals.get("clear_primitives"):
            parts.append(
                f"{totals['clear_primitives']} clear-polarity primitive(s)"
            )
        if totals.get("step_repeat_blocks"):
            part = f"{totals['step_repeat_blocks']} step-repeat block(s)"
            if totals.get("step_repeat_instances"):
                part += (
                    f" ({totals['step_repeat_instances']} instance(s) "
                    "total"
                )
                pitch_range = _step_repeat_pitch_range_mm(package)
                if pitch_range is not None:
                    part += (
                        f", pitch I {pitch_range[0]:g}.."
                        f"{pitch_range[1]:g} mm, J {pitch_range[2]:g}.."
                        f"{pitch_range[3]:g} mm"
                    )
                part += ")"
            if totals.get("step_repeat_expanded_endpoints"):
                part += (
                    f", {totals['step_repeat_expanded_endpoints']} "
                    "expanded pad endpoint(s) reconciled"
                )
            if totals.get("step_repeat_expanded_via_points"):
                part += (
                    f", {totals['step_repeat_expanded_via_points']} "
                    "expanded via point(s) reconciled"
                )
            if totals.get("step_repeat_expanded_track_segments"):
                part += (
                    f", {totals['step_repeat_expanded_track_segments']} "
                    "expanded track segment(s) reconciled"
                )
            if totals.get("step_repeat_expanded_regions"):
                part += (
                    f", {totals['step_repeat_expanded_regions']} "
                    "expanded pour region(s) reconciled"
                )
            if totals.get("step_repeat_unexpanded_regions"):
                part += (
                    f", {totals['step_repeat_unexpanded_regions']} "
                    "boundary-crossing region(s) not expanded"
                )
            if totals.get("step_repeat_unexpanded_clear_primitives"):
                part += (
                    ", "
                    f"{totals['step_repeat_unexpanded_clear_primitives']} "
                    "clear primitive(s) in step-repeat block(s) "
                    "not expanded"
                )
            if totals.get("step_repeat_expansion_downgraded_blocks"):
                part += (
                    f", {totals['step_repeat_expansion_downgraded_blocks']} "
                    "block(s) over expansion cap counted only"
                )
            parts.append(part)
        if totals.get("step_repeat_malformed_blocks"):
            parts.append(
                f"{totals['step_repeat_malformed_blocks']} malformed "
                "step-repeat block(s) counted only"
            )
        if totals.get("outline_strokes"):
            parts.append(
                f"{totals['outline_strokes']} closed/multi-point "
                "pad outline stroke(s)"
            )
        if pad_size_uncovered:
            parts.append(
                f"{pad_size_uncovered} matched pad endpoint(s) with "
                "pad-size comparison uncovered (unknown/macro aperture, "
                "ambiguous match, or unknown source size)"
            )
        if via_unreconciled:
            assert via_notes is not None
            if via_notes.get("duplicate_via_point_count"):
                parts.append(
                    f"{via_notes['duplicate_via_point_count']} duplicate "
                    "Gerber via point(s) within a copper layer (deduped)"
                )
            ambiguous_total = int(
                via_notes.get("ambiguous_gerber_point_count", 0)
            ) + int(via_notes.get("ambiguous_source_via_count", 0))
            if ambiguous_total:
                parts.append(
                    f"{ambiguous_total} ambiguous via match(es) within "
                    "tolerance (identity not guessed)"
                )
            if via_notes.get("unmapped_via_point_count"):
                parts.append(
                    f"{via_notes['unmapped_via_point_count']} via point(s) "
                    "on unmapped copper layer(s), excluded from via "
                    "reconciliation"
                )
            if via_notes.get("status") in ("unavailable", "unmapped"):
                parts.append(
                    "via reconciliation unavailable (no Via Start region "
                    "in mapped copper Gerber)"
                )
        if track_unreconciled:
            assert track_notes is not None
            ambiguous_total = int(
                track_notes.get("ambiguous_source_line_count", 0)
            ) + int(track_notes.get("ambiguous_gerber_segment_count", 0))
            if ambiguous_total:
                parts.append(
                    f"{ambiguous_total} ambiguous track segment match(es) "
                    "within tolerance (identity not guessed)"
                )
            split_merge_total = int(
                track_notes.get("split_merge_covered_source_count", 0)
            ) + int(track_notes.get("split_merge_covered_gerber_count", 0))
            if split_merge_total:
                parts.append(
                    f"{split_merge_total} track segment(s) covered only "
                    "by collinear split/merge union (not segment-matched)"
                )
            if track_notes.get("arc_track_segment_count"):
                parts.append(
                    f"{track_notes['arc_track_segment_count']} arc track "
                    "segment(s), excluded from track reconciliation"
                )
            if track_notes.get("region_track_segment_count"):
                parts.append(
                    f"{track_notes['region_track_segment_count']} region "
                    "segment(s) inside Track section, excluded from "
                    "track reconciliation"
                )
            if track_notes.get("width_mismatch_count"):
                parts.append(
                    f"{track_notes['width_mismatch_count']} matched track "
                    "segment(s) with aperture width beyond tolerance"
                )
            if track_notes.get("width_uncovered_count"):
                parts.append(
                    f"{track_notes['width_uncovered_count']} matched track "
                    "segment(s) with track-width comparison uncovered "
                    "(non-circle/unknown aperture or unknown source width)"
                )
            degenerate_total = int(
                track_notes.get("degenerate_source_line_count", 0)
            ) + int(track_notes.get("degenerate_gerber_segment_count", 0))
            if degenerate_total:
                parts.append(
                    f"{degenerate_total} degenerate track segment(s), "
                    "excluded from track reconciliation"
                )
            if track_notes.get("unmapped_track_segment_count"):
                parts.append(
                    f"{track_notes['unmapped_track_segment_count']} drawn "
                    "track segment(s) on unmapped copper layer(s), "
                    "excluded from track reconciliation"
                )
            if track_notes.get("source_lines_without_mapped_layer_count"):
                parts.append(
                    f"{track_notes['source_lines_without_mapped_layer_count']} "
                    "source track line(s) on layer(s) without mapped "
                    "copper Gerber, not reconciled"
                )
            if track_notes.get("arc_record_uncovered_count"):
                parts.append(
                    f"{track_notes['arc_record_uncovered_count']} source "
                    "ARC record(s) with unpinned form, excluded from "
                    "track reconciliation"
                )
            if track_notes.get("status") in ("unavailable", "unmapped"):
                parts.append(
                    "track reconciliation unavailable (no Track Start "
                    "region in mapped copper Gerber)"
                )
        if pour_notes:
            pour_parts = []
            if pour_notes.get("area_perimeter_mismatch_count"):
                pour_parts.append(
                    f"{pour_notes['area_perimeter_mismatch_count']} pour "
                    "region(s) with area/perimeter beyond tolerance "
                    "(source intent vs final copper, disclosed not a finding)"
                )
            unmatched_total = int(
                pour_notes.get("unmatched_source_pour_count", 0)
            ) + int(pour_notes.get("unmatched_gerber_region_count", 0))
            if unmatched_total:
                pour_parts.append(
                    f"{unmatched_total} unmatched pour region(s)/source "
                    "pour(s) by area/perimeter/centroid"
                )
            if pour_notes.get("multi_ring_region_count"):
                pour_parts.append(
                    f"{pour_notes['multi_ring_region_count']} multi-ring "
                    "region(s) (hole/island semantics undecidable)"
                )
            if pour_notes.get("multi_ring_arc_region_count"):
                pour_parts.append(
                    f"{pour_notes['multi_ring_arc_region_count']} "
                    "multi-ring arc-edge region(s) with exact net "
                    "area/perimeter/centroid disclosed (outer minus "
                    "holes, not in pour matching)"
                )
            if pour_notes.get("arc_or_unclosed_region_count"):
                pour_parts.append(
                    f"{pour_notes['arc_or_unclosed_region_count']} "
                    "undecidable arc or unclosed region(s)"
                )
            if pour_notes.get("clear_region_count"):
                pour_parts.append(
                    f"{pour_notes['clear_region_count']} clear-polarity "
                    "region(s), excluded from pour area"
                )
            if pour_notes.get("clear_arc_region_count"):
                pour_parts.append(
                    f"{pour_notes['clear_arc_region_count']} "
                    "clear-polarity arc-edge region(s) with exact "
                    "area/perimeter/centroid disclosed (not in pour "
                    "matching)"
                )
            if pour_notes.get("source_pour_uncovered_count"):
                pour_parts.append(
                    f"{pour_notes['source_pour_uncovered_count']} source "
                    "pour record(s) with undecidable path "
                    "(multi-ring/curve/unclosed)"
                )
            if pour_notes.get("unmapped_region_count"):
                pour_parts.append(
                    f"{pour_notes['unmapped_region_count']} region(s) on "
                    "unmapped copper layer(s)"
                )
            if pour_notes.get("source_arc_segment_count"):
                pour_parts.append(
                    f"{pour_notes['source_arc_segment_count']} source "
                    "ARC/CARC path segment(s) in pour outline(s)"
                )
            if pour_notes.get("source_pours_without_mapped_layer_count"):
                pour_parts.append(
                    f"{pour_notes['source_pours_without_mapped_layer_count']} "
                    "source pour(s) on layer(s) without mapped copper Gerber"
                )
            arc_probe_total = len(
                pour_notes.get("source_arc_pour_area_perimeter", [])  # type: ignore[arg-type]
            ) + len(
                pour_notes.get("gerber_arc_region_area_perimeter", [])  # type: ignore[arg-type]
            )
            if arc_probe_total:
                pour_parts.append(
                    f"{arc_probe_total} arc-edge pour outline(s)/region(s) "
                    "with exact area/perimeter/centroid disclosed "
                    "(single-ring outlines on mapped layers included "
                    "in disclosure matching, not findings)"
                )
            parts.extend(pour_parts)
        coverage["gerber_unreconciled_primitives"] = (
            "package contains " + ", ".join(parts) + ", counted but not reconciled"
        )
    # 畸形变换输入（Round NV）：源工程侧输入问题、非 Gerber
    # 图元，不并入 gerber_unreconciled_primitives 文案；与
    # check1/check2/extract 同名动态键，非零才出现，零畸形时
    # coverage schema 逐字节不变。
    if malformed_rotation_inputs:
        coverage["malformed_rotation_inputs"] = malformed_rotation_inputs
    if malformed_mirror_inputs:
        coverage["malformed_mirror_inputs"] = malformed_mirror_inputs
    # 畸形 PAD 字段（Round OM）：同上，非零才出现，零畸形时
    # coverage schema 逐字节不变。
    if malformed_check4_pad_center_inputs:
        coverage["malformed_check4_pad_center_inputs"] = (
            malformed_check4_pad_center_inputs)
    if malformed_check4_pad_size_inputs:
        coverage["malformed_check4_pad_size_inputs"] = (
            malformed_check4_pad_size_inputs)
    if malformed_check4_pad_hole_inputs:
        coverage["malformed_check4_pad_hole_inputs"] = (
            malformed_check4_pad_hole_inputs)
    # 畸形 COMPONENT 位置（Round ON）：同上，非零才出现。
    if malformed_check4_position_inputs:
        coverage["malformed_check4_position_inputs"] = (
            malformed_check4_position_inputs)
    # 畸形 VIA 字段（Round OO）：同上，非零才出现。
    if malformed_check4_via_center_inputs:
        coverage["malformed_check4_via_center_inputs"] = (
            malformed_check4_via_center_inputs)
    if malformed_check4_via_hole_inputs:
        coverage["malformed_check4_via_hole_inputs"] = (
            malformed_check4_via_hole_inputs)
    # 畸形 LINE 字段（Round OP）：同上，非零才出现。
    if malformed_check4_line_endpoint_inputs:
        coverage["malformed_check4_line_endpoint_inputs"] = (
            malformed_check4_line_endpoint_inputs)
    if malformed_check4_line_width_inputs:
        coverage["malformed_check4_line_width_inputs"] = (
            malformed_check4_line_width_inputs)
    # 畸形 layerId（Round OR）：同上，非零才出现。
    if malformed_check4_layer_id_inputs:
        coverage["malformed_check4_layer_id_inputs"] = (
            malformed_check4_layer_id_inputs)
    # 畸形 netName（Round OS）：同上，非零才出现。
    if malformed_check4_net_name_inputs:
        coverage["malformed_check4_net_name_inputs"] = (
            malformed_check4_net_name_inputs)
    # 畸形 DOCHEAD docType（Round OT）：同上，非零才出现。
    if malformed_check4_doc_type_inputs:
        coverage["malformed_check4_doc_type_inputs"] = (
            malformed_check4_doc_type_inputs)
    # 畸形 LAYER layerType（Round OU）：同上，非零才出现。
    if malformed_check4_layer_type_inputs:
        coverage["malformed_check4_layer_type_inputs"] = (
            malformed_check4_layer_type_inputs)
    # 畸形 LAYER layerName（Round OV）：同上，非零才出现。
    if malformed_check4_layer_name_inputs:
        coverage["malformed_check4_layer_name_inputs"] = (
            malformed_check4_layer_name_inputs)
    # 畸形 PAD_NET padNet（Round OW）：同上，非零才出现。
    if malformed_check4_pad_net_inputs:
        coverage["malformed_check4_pad_net_inputs"] = (
            malformed_check4_pad_net_inputs)
    # 畸形 ATTR Designator value（Round OX）：同上，非零才出现。
    if malformed_check4_designator_value_inputs:
        coverage["malformed_check4_designator_value_inputs"] = (
            malformed_check4_designator_value_inputs)
    # 畸形 PAD num（Round OY）：同上，非零才出现。
    if malformed_check4_pad_num_inputs:
        coverage["malformed_check4_pad_num_inputs"] = (
            malformed_check4_pad_num_inputs)
    # 畸形 ATTR key（Round QQ）：同上，非零才出现。
    if malformed_check4_attr_key_inputs:
        coverage["malformed_check4_attr_key_inputs"] = (
            malformed_check4_attr_key_inputs)
    # 畸形 ATTR parentId（Round OZ）：同上，非零才出现。
    if malformed_check4_attr_parent_id_inputs:
        coverage["malformed_check4_attr_parent_id_inputs"] = (
            malformed_check4_attr_parent_id_inputs)
    # 畸形 PAD_NET head-id 器件段（Round PA）：同上，
    # 非零才出现。
    if malformed_check4_pad_net_component_id_inputs:
        coverage["malformed_check4_pad_net_component_id_inputs"] = (
            malformed_check4_pad_net_component_id_inputs)
    # 畸形 PAD_NET head-id 焊盘段（Round PB）：同上，
    # 非零才出现。
    if malformed_check4_pad_net_pad_id_inputs:
        coverage["malformed_check4_pad_net_pad_id_inputs"] = (
            malformed_check4_pad_net_pad_id_inputs)
    # 畸形 PAD_NET head-id 焊盘号段（Round PC）：同上，
    # 非零才出现。
    if malformed_check4_pad_net_number_inputs:
        coverage["malformed_check4_pad_net_number_inputs"] = (
            malformed_check4_pad_net_number_inputs)
    # 畸形 LAYER head-id 层号段（Round PD）：同上，
    # 非零才出现。
    if malformed_check4_layer_head_id_inputs:
        coverage["malformed_check4_layer_head_id_inputs"] = (
            malformed_check4_layer_head_id_inputs)
    # 畸形 PAD head/body id（Round PE）：同上，
    # 非零才出现。
    if malformed_check4_pad_id_inputs:
        coverage["malformed_check4_pad_id_inputs"] = (
            malformed_check4_pad_id_inputs)
    # 畸形 COMPONENT head/body id（Round PF）：同上，
    # 非零才出现。
    if malformed_check4_component_id_inputs:
        coverage["malformed_check4_component_id_inputs"] = (
            malformed_check4_component_id_inputs)
    # 畸形记录行/重复键/非有限常量（Round TI）：同上，非零才出现。
    if malformed_record_lines:
        coverage["malformed_record_lines"] = malformed_record_lines
    if malformed_record_duplicate_keys:
        coverage["malformed_record_duplicate_keys"] = (
            malformed_record_duplicate_keys)
    if malformed_record_nonfinite_constants:
        coverage["malformed_record_nonfinite_constants"] = (
            malformed_record_nonfinite_constants)
    # 源位号 casefold 冲突（Round TM）：同上，非零才出现。
    if source_designator_casefold_conflicts:
        coverage["source_designator_casefold_conflicts"] = (
            source_designator_casefold_conflicts)
    return coverage


def check_production(
    production_dir: str | Path,
    pcb_path: str | Path,
    tolerance_mm: float = DEFAULT_TOLERANCE_MM,
) -> dict:
    """对账一份生产包与一份 ``*.epcb2``，返回可 JSON 序列化的报告。"""
    production_path = Path(production_dir)
    if not production_path.exists():
        raise FileNotFoundError(production_path)
    try:
        tolerance = float(tolerance_mm)
    except (TypeError, ValueError, OverflowError) as exc:
        # 超大 int（10**400）float() 抛 OverflowError（Round RH），
        # 与其他非数字入参同走既有 ValueError，不裸抛中断调用方。
        raise ValueError("tolerance_mm 必须是数字") from exc
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance_mm 必须是非负有限数")
    # 超大有限 tolerance（如 1e308）合法：各面积比较点平方用
    # 乘法而非 **，溢出得 inf 使比较恒真，不抛 OverflowError
    # 裸中断（Round RK 实测 ** 2 对 1e200 以上即抛）。

    model = load_pcb(pcb_path)
    package = _read_gerber_package(production_path)
    top = package.get("top")
    top_summary = _top_layer_summary(top)
    copper_layers_report: list[dict[str, object]] = []
    top_pad_notes: dict[str, object] | None = None
    top_handled = False
    top_source = package.get("top_source") or ""
    copper_layer_findings: list[Finding] = []
    mapped_via_layers: list[tuple[GerberLayer, str]] = []
    unmapped_via_point_count = 0
    mapped_track_layers: list[tuple[GerberLayer, str, str]] = []
    unmapped_track_segment_count = 0
    unmapped_region_count = 0
    unmapped_clear_region_count = 0
    for entry in package.get("copper_layers", []):
        layer: GerberLayer = entry["layer"]
        layer_id, source_info, evidence, reason = _map_copper_layer(model, layer)
        label = _copper_layer_label(source_info, layer.display_name)
        layer_summary = _top_layer_summary(layer)
        summary_counts = layer_summary.get("counts", {})
        is_top_entry = bool(top_source) and entry["file"] == top_source
        layer_info: dict[str, object] = {
            "file": entry["file"],
            "member": entry["member"],
            "gerber_layer_name": layer.layer_name,
            "mapped": layer_id is not None,
            "source_layer_id": layer_id,
            "source_layer_type": source_info.get("layerType") if source_info else None,
            "source_layer_name": source_info.get("layerName") if source_info else None,
            "mapping_evidence": evidence or None,
            "unmapped_reason": reason or None,
            "counts": summary_counts,
            "bbox_mm": layer_summary.get("bbox_mm"),
        }
        if layer.unreconciled_counts:
            layer_info["unreconciled_counts"] = layer.unreconciled_counts
        if "step_repeat_pitch_mm" in layer_summary:
            layer_info["step_repeat_pitch_mm"] = layer_summary[
                "step_repeat_pitch_mm"
            ]
        if layer_id is None:
            unmapped_via_point_count += len(_dedupe_points(layer.via_points))
            unmapped_track_segment_count += sum(
                1 for seg in layer.drawn_track_segments if not seg.region
            )
            unmapped_region_count += len(layer.regions)
            unmapped_clear_region_count += layer.clear_region_count
            layer_info["pad_comparison"] = {
                "status": "unmapped",
                "reason": reason,
                "source_pad_count": 0,
            }
            if layer.outline_stroke_count:
                layer_info["pad_comparison"]["outline_strokes_uncovered"] = (
                    layer.outline_stroke_count
                )
            if is_top_entry:
                top_pad_notes = layer_info["pad_comparison"]
                top_handled = True
        else:
            layer_pads = [
                pad for pad in model.pads
                if pad.designator and pad.layer_id == layer_id
            ]
            layer_type = source_info.get("layerType", "")
            layer_findings, layer_pad_notes = _match_pad_endpoints(
                model,
                layer,
                tolerance,
                pads=layer_pads,
                layer_label=label,
                layer_key=f"{layer_type}:{source_info.get('layerName', '')}",
            )
            layer_info["pad_comparison"] = layer_pad_notes
            copper_layer_findings.extend(layer_findings)
            mapped_via_layers.append(
                (layer, f"{layer_type}:{source_info.get('layerName', '')}")
            )
            mapped_track_layers.append(
                (
                    layer,
                    layer_id,
                    f"{layer_type}:{source_info.get('layerName', '')}",
                )
            )
            if is_top_entry:
                top_pad_notes = layer_pad_notes
                top_handled = True
            elif (
                top is None
                and layer_type.casefold() == "top"
                and top_pad_notes is None
            ):
                top_pad_notes = layer_pad_notes
        copper_layers_report.append(layer_info)

    findings: list[Finding] = []
    bom_info: dict | None = None
    bom_path = _find_csv(production_path, bom=True)
    if bom_path is not None:
        bom_info = parse_bom(bom_path)
    pnp_info: dict | None = None
    pnp_path = _find_csv(production_path, bom=False)
    if pnp_path is not None:
        pnp_info = parse_pick_and_place(pnp_path)

    source_components = _designator_component(model)
    source_ids = set(source_components)
    # 装配排除对账披露（Round VQ）：dnp/
    # exclude_from_bom 器件不在 BOM、dnp/
    # exclude_from_pos_files 器件不在坐标文件
    # 是合法排除，此前照报 MISSING 假 HARD。现
    # 不报 finding、位号入 excluded_designators
    # 动态披露（空时不虚构键，零案例 schema 不
    # 变）；反之 exclude_from_bom 器件出现在
    # BOM、exclude_from_pos_files 器件出现在坐
    # 标文件是排除声明与生产包不一致，报
    # *_DEVICE_EXCLUDED。dnp 出现在 BOM/坐标文
    # 件可合法（BOM 标注 DNP），只披露不报。
    # 四键并存语义（Round VR，VQ 交叉残留）：
    # bom_missing_excluded /
    # pickplace_missing_excluded /
    # dnp_in_bom / dnp_in_pickplace 四键互不
    # 排斥、各自独立入账——同一位号可同时入
    # 多键（如 dnp 件不在 BOM 入
    # bom_missing_excluded、又在坐标文件入
    # dnp_in_pickplace），键集不是器件的单一
    # 状态分类，消费方不得按互斥口径去重。
    excluded_designators: dict[str, list[str]] = {}

    if bom_info is not None:
        bom_matched, bom_extra, bom_missing = _match_designators(
            list(dict.fromkeys(bom_info["designators"])),  # type: ignore[arg-type]
            source_ids)
        for designator in bom_missing:
            component = source_components[designator]
            if component.exclude_from_bom or component.dnp:
                excluded_designators.setdefault(
                    "bom_missing_excluded", []).append(
                        designator)
                continue
            _append_finding(
                findings,
                "BOM_DEVICE_MISSING",
                f"BOM 中没有源工程器件 {designator} 的位号",
                designator=designator,
                detail={"designator": designator, "source": "pcb"},
            )
        for external_id, designator in sorted(
                bom_matched.items()):
            component = source_components[designator]
            if component.exclude_from_bom:
                _append_finding(
                    findings,
                    "BOM_DEVICE_EXCLUDED",
                    f"BOM 中有 {external_id}，但源工程器件 "
                    f"{designator} 声明 exclude_from_bom",
                    designator=designator,
                    detail={"designator": designator,
                            "source": "bom",
                            "exclude_from_bom": True},
                )
            elif component.dnp:
                excluded_designators.setdefault(
                    "dnp_in_bom", []).append(designator)
        for designator in sorted(bom_extra):
            _append_finding(
                findings,
                "BOM_DEVICE_EXTRA",
                f"BOM 中有 {designator}，但源工程 PCB 没有该器件",
                designator=designator,
                detail={"designator": designator, "source": "bom"},
            )

    pnp_positions: dict[str, Point] = {}
    if pnp_info is not None:
        raw_positions = pnp_info.get("positions_mm", {})
        if isinstance(raw_positions, dict):
            for designator, value in raw_positions.items():
                # 生产方 _parse_length_mm 已守卫有限值；入账处再严
                # 判（Round RH）：bool（int 子类）/数值字符串不认，
                # inf/nan 不入账（nan 否则 deviation 比较恒假、掩盖
                # 缺失），超大 int float() OverflowError 不中断整批。
                # 未入账者沿用既有 PICKPLACE_DEVICE_MISSING 降级。
                if (
                    isinstance(value, (list, tuple))
                    and len(value) >= 2
                    and type(value[0]) in (int, float)
                    and type(value[1]) in (int, float)
                ):
                    try:
                        position = (float(value[0]), float(value[1]))
                    except OverflowError:
                        continue
                    if math.isfinite(position[0]) and math.isfinite(
                        position[1]
                    ) and abs(position[0]) <= _COORDINATE_BOUND \
                            and abs(position[1]) <= _COORDINATE_BOUND:
                        pnp_positions[designator] = position
        pnp_matched, pnp_extra, pnp_missing = _match_designators(
            list(pnp_positions), source_ids)
        for designator in pnp_missing:
            component = source_components[designator]
            if component.exclude_from_pos_files \
                    or component.dnp:
                excluded_designators.setdefault(
                    "pickplace_missing_excluded",
                    []).append(designator)
                continue
            _append_finding(
                findings,
                "PICKPLACE_DEVICE_MISSING",
                f"坐标文件中没有源工程器件 {designator} 的装配位置",
                designator=designator,
                detail={"designator": designator, "source": "pcb"},
            )
        for external_id, designator in sorted(
                pnp_matched.items()):
            component = source_components[designator]
            if component.exclude_from_pos_files:
                _append_finding(
                    findings,
                    "PICKPLACE_DEVICE_EXCLUDED",
                    f"坐标文件中有 {external_id}，但源工程器件 "
                    f"{designator} 声明 "
                    f"exclude_from_pos_files",
                    designator=designator,
                    detail={"designator": designator,
                            "source": "pick_and_place",
                            "exclude_from_pos_files": True},
                )
            elif component.dnp:
                excluded_designators.setdefault(
                    "dnp_in_pickplace", []).append(
                        designator)
        for designator in sorted(pnp_extra):
            _append_finding(
                findings,
                "PICKPLACE_DEVICE_EXTRA",
                f"坐标文件中存在 {designator}，但源工程 PCB 没有该器件",
                designator=designator,
                detail={"designator": designator, "source": "pick_and_place"},
            )
        for designator, (x, y) in sorted(pnp_positions.items()):
            component = source_components.get(
                pnp_matched.get(designator, designator))
            if component is None:
                continue
            delta_x = float(x) - component.center_mm[0]
            delta_y = float(y) - component.center_mm[1]
            deviation = math.hypot(delta_x, delta_y)
            if deviation > tolerance:
                _append_finding(
                    findings,
                    "PICKPLACE_POSITION_DEVIATION",
                    f"坐标文件中 {designator} 的位置偏离源工程"
                    f"（{component.center_mm[0]:.3f},{component.center_mm[1]:.3f} "
                    f"mm → {x:.3f},{y:.3f} mm）",
                    designator=designator,
                    x=component.center_mm[0],
                    y=component.center_mm[1],
                    detail={
                        "designator": designator,
                        "source_mm": [round(component.center_mm[0], 6), round(component.center_mm[1], 6)],
                        "file_mm": [round(float(x), 6), round(float(y), 6)],
                        "delta_x_mm": round(delta_x, 6),
                        "delta_y_mm": round(delta_y, 6),
                        "deviation_mm": round(deviation, 6),
                        "tolerance_mm": tolerance,
                    },
                )

    pad_notes: dict[str, object] = {
        "status": "unavailable",
        "reason": "no top copper Gerber layer",
    }
    if top_pad_notes is not None:
        pad_notes = top_pad_notes
    elif top is not None and not top_handled:
        pad_findings, pad_notes = _match_pad_endpoints(model, top, tolerance)
        findings.extend(pad_findings)
    findings.extend(copper_layer_findings)

    via_layers = list(mapped_via_layers)
    if top is not None and not top_handled:
        via_layers.append((top, top.display_name))
    via_findings, via_notes = _match_via_points(
        model,
        via_layers,
        tolerance,
        unmapped_via_point_count=unmapped_via_point_count,
    )
    findings.extend(via_findings)

    if top is not None and not top_handled:
        # 顶层回退路径无源层归属：绘制段按未映射计，抑制 MISSING，
        # 不猜它对应哪一源层（与 pad 回退的层归属口径不同，如实披露）。
        unmapped_track_segment_count += sum(
            1 for seg in top.drawn_track_segments if not seg.region
        )
    track_findings, track_notes = _match_track_segments(
        model,
        mapped_track_layers,
        tolerance,
        unmapped_track_segment_count=unmapped_track_segment_count,
    )
    findings.extend(track_findings)

    if top is not None and not top_handled:
        # 顶层回退路径无源层归属：region 按未映射计（同走线口径）。
        unmapped_region_count += len(top.regions)
        unmapped_clear_region_count += top.clear_region_count
    pour_notes = _match_pour_regions(
        model,
        mapped_track_layers,
        tolerance,
        unmapped_region_count=unmapped_region_count,
        unmapped_clear_region_count=unmapped_clear_region_count,
    )

    drill_points = package.get("drill_points", [])
    if drill_points or package.get("drill_files"):
        drill_centers = [(point.x, point.y) for point in drill_points]

        def segment_distance(point_xy, first, second):
            # 点到槽/铣段距离（Round TQ）：源槽孔中心
            # 落在 G85/route 段上即几何匹配，此前只认
            # 端点，槽孔双假 MISSING+EXTRA。
            vx, vy = second[0] - first[0], second[1] - first[1]
            length_sq = vx * vx + vy * vy
            if length_sq <= 0:
                return math.hypot(point_xy[0] - first[0],
                                  point_xy[1] - first[1])
            t = max(0.0, min(1.0, (
                (point_xy[0] - first[0]) * vx
                + (point_xy[1] - first[1]) * vy) / length_sq))
            return math.hypot(
                point_xy[0] - (first[0] + t * vx),
                point_xy[1] - (first[1] + t * vy))

        drill_segments = []
        for point in drill_points:
            if point.segment_to is None:
                continue
            # 弧段按采样折线对账（Round TR），不留弦段
            # 假匹配；直线段 via 为空即原段。
            polyline = [(point.x, point.y),
                        *point.segment_via, point.segment_to]
            drill_segments.extend(zip(polyline, polyline[1:]))
        for designator, number, center, diameter in model.holes:
            nearest_index, distance = _nearest_candidate(center, drill_centers)
            for first, second in drill_segments:
                distance = min(
                    distance, segment_distance(center, first, second))
            if distance > tolerance:
                label = f"{designator} {number}" if designator else "via/TH hole"
                _append_finding(
                    findings,
                    "DRILL_HOLE_MISSING",
                    f"源工程孔 {label} 在钻孔文件中没有对应坐标（中心 {center[0]:.3f},{center[1]:.3f} mm）",
                    designator=designator or None,
                    x=center[0],
                    y=center[1],
                    detail={
                        "designator": designator or None,
                        "pad": number or None,
                        "source_center_mm": [round(center[0], 6), round(center[1], 6)],
                        "nearest_drill_distance_mm": (
                            round(distance, 6) if math.isfinite(distance) else None
                        ),
                    },
                )
        for point in drill_points:
            _, distance = _nearest_candidate(
                (point.x, point.y), [hole[2] for hole in model.holes]
            )
            if point.segment_to is not None:
                # 槽/铣段端点：段与任一源孔相交（中心落
                # 段上容差内）则整段已对账，端点不报
                # EXTRA；段远离全部源孔时两端照报。
                polyline = [(point.x, point.y),
                            *point.segment_via, point.segment_to]
                for hole in model.holes:
                    for seg_first, seg_second in zip(
                            polyline, polyline[1:]):
                        distance = min(distance, segment_distance(
                            hole[2], seg_first, seg_second))
            if distance > tolerance:
                _append_finding(
                    findings,
                    "DRILL_HOLE_EXTRA",
                    f"钻孔文件中 (x={point.x:.3f}, y={point.y:.3f} mm) 在源工程没有对应孔",
                    detail={
                        "source": "drill",
                        "center_mm": [round(point.x, 6), round(point.y, 6)],
                        "diameter_mm": None if point.diameter is None else round(point.diameter, 6),
                        "nearest_source_distance_mm": (
                            round(distance, 6) if math.isfinite(distance) else None
                        ),
                    },
                )

    sort_order = {
        "BOM_DEVICE_MISSING": 0,
        "BOM_DEVICE_EXTRA": 0,
        "BOM_DEVICE_EXCLUDED": 0,
        "PICKPLACE_DEVICE_MISSING": 1,
        "PICKPLACE_DEVICE_EXTRA": 1,
        "PICKPLACE_DEVICE_EXCLUDED": 1,
        "PICKPLACE_POSITION_DEVIATION": 2,
        "GERBER_PAD_MISSING": 3,
        "GERBER_PAD_EXTRA": 3,
        "GERBER_PAD_SIZE_MISMATCH": 3,
        "GERBER_VIA_MISSING": 3,
        "GERBER_VIA_EXTRA": 3,
        "GERBER_TRACK_MISSING": 3,
        "GERBER_TRACK_EXTRA": 3,
        "DRILL_HOLE_MISSING": 4,
        "DRILL_HOLE_EXTRA": 4,
    }
    findings.sort(
        key=lambda finding: (sort_order.get(finding.kind, 9), finding.message)
    )
    finding_dicts = [finding.to_dict() for finding in findings]
    summary = {
        "total_findings": len(finding_dicts),
    }
    for kind in sort_order:
        count = sum(1 for finding in finding_dicts if finding["kind"] == kind)
        # 光圈尺寸/过孔/走线键仅在确有超差时出现，零超差时 summary
        # schema 与引入 Round NF/NG/NH 前逐字一致。
        if kind in (
            "GERBER_PAD_SIZE_MISMATCH",
            "GERBER_VIA_MISSING",
            "GERBER_VIA_EXTRA",
            "GERBER_TRACK_MISSING",
            "GERBER_TRACK_EXTRA",
            # 排除不一致键仅在确有时出现（Round
            # VQ），零时 summary schema 不变。
            "BOM_DEVICE_EXCLUDED",
            "PICKPLACE_DEVICE_EXCLUDED",
        ) and not count:
            continue
        summary[kind.lower()] = count
    pad_size_uncovered_total = sum(
        int(entry["pad_comparison"].get("pad_size_uncovered_count", 0))
        for entry in copper_layers_report
    )
    if top is not None and not top_handled:
        pad_size_uncovered_total += int(
            pad_notes.get("pad_size_uncovered_count", 0)
        )

    not_covered = [
        "Gerber 的 G02/G03 圆弧没有按曲线重建",
        "Gerber 的 FILL/POUR/SOLID_REGION/多环铜网没有折成独立长条",
        "异形焊盘槽孔、倒角、异形 pad 外形没有按 pad outline 逐轮廓比较",
        "丝印、钢网、Paste/Mask 开口不参与几何对账",
        "Gerber 不含网络名；本检查不做 DRC 同网/异网判定",
        "坐标文件只用 Mid X/Mid Y；Ref/Pad/分飞机位字段不参与位置校核",
        "钻孔只按坐标匹配，不把某一孔强行映射到具体器件/焊盘",
    ]
    totals = _unreconciled_totals(package)
    if totals.get("regions"):
        not_covered.append(
            f"本包铜皮层包含 {totals['regions']} 个 pour region"
            "（G36/G37），已计数并做面积/周长对账，未匹配/不可判"
            "部分动态披露、不报 finding（源 POUR 为意图外框、"
            "Gerber region 为最终铜皮）"
        )
    if totals.get("clear_primitives"):
        not_covered.append(
            f"本包铜皮层包含 {totals['clear_primitives']} 个 clear 极性图元"
            "（%LPC%），已排除出 pad 候选、未做几何对账"
        )
    if totals.get("step_repeat_blocks"):
        line = (
            f"本包铜皮层包含 {totals['step_repeat_blocks']} 个 step-repeat 块"
            "（%SR%），已计数"
        )
        expanded_parts = []
        if totals.get("step_repeat_expanded_endpoints"):
            expanded_parts.append(
                f"pad 端点 {totals['step_repeat_expanded_endpoints']} 个"
            )
        if totals.get("step_repeat_expanded_via_points"):
            expanded_parts.append(
                f"via 点 {totals['step_repeat_expanded_via_points']} 个"
            )
        if totals.get("step_repeat_expanded_track_segments"):
            expanded_parts.append(
                "track 绘制段 "
                f"{totals['step_repeat_expanded_track_segments']} 条"
            )
        if totals.get("step_repeat_expanded_regions"):
            expanded_parts.append(
                "region 环集 "
                f"{totals['step_repeat_expanded_regions']} 个"
            )
        unexpanded_parts = []
        if totals.get("step_repeat_unexpanded_regions"):
            unexpanded_parts.append(
                "跨 SR 边界 region 环集 "
                f"{totals['step_repeat_unexpanded_regions']} 个未展开"
            )
        if totals.get("step_repeat_unexpanded_clear_primitives"):
            unexpanded_parts.append(
                "clear 图元 "
                f"{totals['step_repeat_unexpanded_clear_primitives']} "
                "个未展开（只计数披露）"
            )
        if expanded_parts:
            line += (
                "；块内图元已展开实例参与对账（"
                + "、".join(expanded_parts)
                + (
                    "；" + "、".join(unexpanded_parts)
                    if unexpanded_parts
                    else ""
                )
                + "）"
            )
        elif unexpanded_parts:
            line += (
                "、重复实例未展开对账（"
                + "、".join(unexpanded_parts)
                + "）"
            )
        else:
            line += "、重复实例未展开对账"
        if totals.get("step_repeat_expansion_downgraded_blocks"):
            line += (
                f"；{totals['step_repeat_expansion_downgraded_blocks']} "
                "个块超展开上限、降级为只披露未展开"
            )
        if totals.get("step_repeat_instances"):
            line += f"；格式良好块共 {totals['step_repeat_instances']} 个实例"
            pitch_range = _step_repeat_pitch_range_mm(package)
            if pitch_range is not None:
                line += (
                    f"，pitch I {pitch_range[0]:g}..{pitch_range[1]:g} mm、"
                    f"J {pitch_range[2]:g}..{pitch_range[3]:g} mm"
                )
        not_covered.append(line)
    if totals.get("step_repeat_malformed_blocks"):
        not_covered.append(
            f"本包铜皮层包含 {totals['step_repeat_malformed_blocks']} 个畸形 "
            "step-repeat 块（缺字段/退化/嵌套/未闭合），只计数、参数未披露"
        )
    if totals.get("outline_strokes"):
        not_covered.append(
            f"本包铜皮层包含 {totals['outline_strokes']} 条闭合/多点 "
            "pad outline stroke，已计数、未做几何对账"
            "（端点不作焊盘中心候选）"
        )
    if pad_size_uncovered_total:
        not_covered.append(
            f"本包有 {pad_size_uncovered_total} 个已匹配焊盘端点的光圈"
            "尺寸未对账（宏/未知形状光圈、匹配歧义或源焊盘宽高未知），"
            "已计数披露、未猜测"
        )
    if via_notes:
        if via_notes.get("duplicate_via_point_count"):
            not_covered.append(
                f"本包铜皮层内有 {via_notes['duplicate_via_point_count']} "
                "个重复 Gerber 过孔点，已去重后对账并计数披露"
            )
        ambiguous_total = int(
            via_notes.get("ambiguous_gerber_point_count", 0)
        ) + int(via_notes.get("ambiguous_source_via_count", 0))
        if ambiguous_total:
            not_covered.append(
                f"本包有 {ambiguous_total} 处过孔容差内多对一/一对多"
                "歧义匹配，已计数披露、未猜测身份"
            )
        if via_notes.get("unmapped_via_point_count"):
            not_covered.append(
                f"本包未映射铜皮层有 "
                f"{via_notes['unmapped_via_point_count']} 个过孔点"
                "未参与过孔对账"
                + (
                    f"，{via_notes['missing_suppressed_count']} 条"
                    " GERBER_VIA_MISSING 因缺失不可证明被抑制"
                    if via_notes.get("missing_suppressed_count")
                    else ""
                )
            )
        if via_notes.get("status") == "unavailable":
            not_covered.append(
                "已映射铜皮 Gerber 无 Via Start 区块，过孔级对账未执行"
            )
    if track_notes:
        ambiguous_total = int(
            track_notes.get("ambiguous_source_line_count", 0)
        ) + int(track_notes.get("ambiguous_gerber_segment_count", 0))
        if ambiguous_total:
            not_covered.append(
                f"本包有 {ambiguous_total} 处走线段容差内多对一/一对多"
                "歧义匹配，已计数披露、未猜测身份"
            )
        split_merge_total = int(
            track_notes.get("split_merge_covered_source_count", 0)
        ) + int(track_notes.get("split_merge_covered_gerber_count", 0))
        if split_merge_total:
            not_covered.append(
                f"本包有 {split_merge_total} 条走线段仅被对方共线段"
                "并集覆盖（拆分/合并形态），未做段级匹配、已计数披露"
            )
        if track_notes.get("arc_track_segment_count"):
            not_covered.append(
                f"本包铜皮层有 {track_notes['arc_track_segment_count']} "
                "条弧走线段，未参与走线段对账"
                + (
                    f"，{track_notes['missing_suppressed_count']} 条"
                    " GERBER_TRACK_MISSING 因缺失不可证明被抑制"
                    if track_notes.get("missing_suppressed_count")
                    else ""
                )
            )
        if track_notes.get("region_track_segment_count"):
            not_covered.append(
                f"本包 Track 区块内有 "
                f"{track_notes['region_track_segment_count']} 条 region "
                "边段，未参与走线段对账"
            )
        if track_notes.get("width_mismatch_count"):
            not_covered.append(
                f"本包有 {track_notes['width_mismatch_count']} 条已匹配"
                "走线段的光圈直径与源线宽超差，已计数披露、未报 finding"
            )
        if track_notes.get("width_uncovered_count"):
            not_covered.append(
                f"本包有 {track_notes['width_uncovered_count']} 条已匹配"
                "走线段的线宽未对账（非 C/未知光圈或源线宽未知），"
                "已计数披露、未猜测"
            )
        degenerate_total = int(
            track_notes.get("degenerate_source_line_count", 0)
        ) + int(track_notes.get("degenerate_gerber_segment_count", 0))
        if degenerate_total:
            not_covered.append(
                f"本包有 {degenerate_total} 条退化走线段（长度不超过"
                "容差），未参与走线段对账"
            )
        if track_notes.get("unmapped_track_segment_count"):
            not_covered.append(
                f"本包未映射铜皮层有 "
                f"{track_notes['unmapped_track_segment_count']} 条绘制"
                "走线段未参与走线对账"
                + (
                    f"，{track_notes['missing_suppressed_count']} 条"
                    " GERBER_TRACK_MISSING 因缺失不可证明被抑制"
                    if track_notes.get("missing_suppressed_count")
                    and not track_notes.get("arc_track_segment_count")
                    else ""
                )
            )
        if track_notes.get("source_lines_without_mapped_layer_count"):
            not_covered.append(
                f"本包源工程有 "
                f"{track_notes['source_lines_without_mapped_layer_count']} "
                "条走线所在层无已映射铜皮 Gerber，未做走线对账"
            )
        if track_notes.get("arc_record_uncovered_count"):
            not_covered.append(
                f"源工程有 {track_notes['arc_record_uncovered_count']} "
                "条独立 ARC/CARC 记录，形态未钉、未解析几何，"
                "未参与走线对账"
            )
        if track_notes.get("status") == "unavailable":
            not_covered.append(
                "已映射铜皮 Gerber 无 Track Start 区块，走线段级对账未执行"
            )
    if pour_notes:
        if pour_notes.get("area_perimeter_mismatch_count"):
            not_covered.append(
                f"本包有 {pour_notes['area_perimeter_mismatch_count']} "
                "块浇铜的 Gerber region 面积/周长与源浇铜超差"
                "（避让挖空等 legitimately 改变面积），已计数披露、"
                "未报 finding"
            )
        unmatched_total = int(
            pour_notes.get("unmatched_source_pour_count", 0)
        ) + int(pour_notes.get("unmatched_gerber_region_count", 0))
        if unmatched_total:
            not_covered.append(
                f"本包有 {unmatched_total} 块浇铜/region 未按质心+"
                "面积/周长匹配（源未匹配 "
                f"{pour_notes.get('unmatched_source_pour_count', 0)}、"
                "Gerber 未匹配 "
                f"{pour_notes.get('unmatched_gerber_region_count', 0)}），"
                "已计数披露、未报 finding"
            )
        if pour_notes.get("multi_ring_region_count"):
            not_covered.append(
                f"本包铜皮层有 {pour_notes['multi_ring_region_count']} "
                "个多环 region（挖空/孤岛语义不可判），未做净面积对账"
            )
        if pour_notes.get("multi_ring_arc_region_count"):
            not_covered.append(
                f"本包铜皮层有 "
                f"{pour_notes['multi_ring_arc_region_count']} 个多环"
                "弧边 region 已按嵌套深度与环向精确计算净面积/"
                "周长/质心并在 pour_comparison 披露（外减挖空）；"
                "未进浇铜匹配、不报 finding"
            )
        if pour_notes.get("arc_or_unclosed_region_count"):
            not_covered.append(
                f"本包铜皮层有 "
                f"{pour_notes['arc_or_unclosed_region_count']} 个不可判"
                "弧边或未闭合 region，未做面积对账"
            )
        if pour_notes.get("clear_region_count"):
            not_covered.append(
                f"本包铜皮层有 {pour_notes['clear_region_count']} 个 "
                "clear 极性 region（挖空），不计入浇铜面积"
            )
        if pour_notes.get("clear_arc_region_count"):
            not_covered.append(
                f"本包铜皮层有 "
                f"{pour_notes['clear_arc_region_count']} 个 clear 极性"
                "弧边 region 已精确计算面积/周长/质心并在 "
                "pour_comparison 披露（单环或可判多环净值）；"
                "只披露、未进浇铜匹配、不报 finding"
            )
        if pour_notes.get("source_pour_uncovered_count"):
            not_covered.append(
                f"源工程有 {pour_notes['source_pour_uncovered_count']} "
                "条浇铜记录 path 不可判（多环/曲线/未闭合），未对账"
            )
        if pour_notes.get("source_arc_segment_count"):
            not_covered.append(
                f"源工程浇铜轮廓含 {pour_notes['source_arc_segment_count']} "
                "条 ARC/CARC 弧段（起点+有符号扫掠角+端点），"
                "弧段已计数披露；单环可判轮廓按精确质心参与披露"
                "匹配，不可判宿主另计 uncovered"
            )
        if pour_notes.get("unmapped_region_count"):
            not_covered.append(
                f"本包未映射铜皮层有 "
                f"{pour_notes['unmapped_region_count']} 个 region "
                "未参与浇铜对账"
            )
        if pour_notes.get("source_pours_without_mapped_layer_count"):
            not_covered.append(
                f"源工程有 "
                f"{pour_notes['source_pours_without_mapped_layer_count']} "
                "块浇铜所在层无已映射铜皮 Gerber，未做浇铜对账"
            )
        arc_probe_total = len(
            pour_notes.get("source_arc_pour_area_perimeter", [])
        ) + len(pour_notes.get("gerber_arc_region_area_perimeter", []))
        if arc_probe_total:
            not_covered.append(
                f"本包有 {arc_probe_total} 个单环弧边浇铜轮廓/region "
                "已精确计算面积/周长/质心并在 pour_comparison 披露；"
                "已映射层上的单环弧边轮廓参与披露匹配（matched/"
                "unmatched/mismatch 差值），不报 finding，未映射层"
                "与不可判者保留降级计数"
            )
    if top is None:
        not_covered.append("没有找到顶层铜皮 Gerber，焊盘级对账未执行")
    unmapped_layers = [
        layer for layer in copper_layers_report if not layer.get("mapped")
    ]
    if unmapped_layers:
        not_covered.append(
            "铜皮层无法由 Gerber Layer 头匹配源工程 LAYER 记录，未做 pad 对账："
            + ", ".join(str(layer["file"]) for layer in unmapped_layers)
        )

    return {
        "production_dir": str(production_path),
        "source_pcb": str(pcb_path),
        "tolerance_mm": tolerance,
        "package": {
            "gerber": {
                "archive": package.get("archive"),
                "top_layer_file": package.get("top_source") or (
                    top.display_name if top is not None else None
                ),
                "copper_files": [
                    entry["member"] for entry in package.get("copper_layers", [])
                ] or package.get("gerber_files", []),
            },
            "bom": bom_info if bom_info is not None else {"status": "not found"},
            "pick_and_place": pnp_info if pnp_info is not None else {"status": "not found"},
            "drill": {
                "files": package.get("drill_files", []),
                "holes": [
                    {
                        "x_mm": round(point.x, 6),
                        "y_mm": round(point.y, 6),
                        "diameter_mm": (
                            None if point.diameter is None else round(point.diameter, 6)
                        ),
                    }
                    for point in drill_points
                ],
            },
        },
        "source": _source_summary(model),
        "top_layer": top_summary,
        "copper_layers": copper_layers_report,
        "pad_comparison": pad_notes,
        # via_comparison 仅在有超差/披露计数时出现，零差时
        # schema 与引入 Round NG 前逐字一致。
        **({"via_comparison": via_notes} if via_notes else {}),
        # track_comparison 仅在有超差/披露计数时出现，零差时
        # schema 与引入 Round NH 前逐字一致。
        **({"track_comparison": track_notes} if track_notes else {}),
        # pour_comparison 仅在有超差/披露计数时出现，零差时
        # schema 与引入 Round NI 前逐字一致。
        **({"pour_comparison": pour_notes} if pour_notes else {}),
        "coverage": _coverage(
            package, bom_info, pnp_info, tolerance,
            pad_size_uncovered=pad_size_uncovered_total,
            via_notes=via_notes,
            track_notes=track_notes,
            pour_notes=pour_notes,
            malformed_rotation_inputs=model.malformed_rotation_inputs,
            malformed_mirror_inputs=model.malformed_mirror_inputs,
            malformed_check4_pad_center_inputs=(
                model.malformed_check4_pad_center_inputs),
            malformed_check4_pad_size_inputs=(
                model.malformed_check4_pad_size_inputs),
            malformed_check4_pad_hole_inputs=(
                model.malformed_check4_pad_hole_inputs),
            malformed_check4_position_inputs=(
                model.malformed_check4_position_inputs),
            malformed_check4_via_center_inputs=(
                model.malformed_check4_via_center_inputs),
            malformed_check4_via_hole_inputs=(
                model.malformed_check4_via_hole_inputs),
            malformed_check4_line_endpoint_inputs=(
                model.malformed_check4_line_endpoint_inputs),
            malformed_check4_line_width_inputs=(
                model.malformed_check4_line_width_inputs),
            malformed_check4_layer_id_inputs=(
                model.malformed_check4_layer_id_inputs),
            malformed_check4_net_name_inputs=(
                model.malformed_check4_net_name_inputs),
            malformed_check4_doc_type_inputs=(
                model.malformed_check4_doc_type_inputs),
            malformed_check4_layer_type_inputs=(
                model.malformed_check4_layer_type_inputs),
            malformed_check4_layer_name_inputs=(
                model.malformed_check4_layer_name_inputs),
            malformed_check4_pad_net_inputs=(
                model.malformed_check4_pad_net_inputs),
            malformed_check4_designator_value_inputs=(
                model.malformed_check4_designator_value_inputs),
            malformed_check4_pad_num_inputs=(
                model.malformed_check4_pad_num_inputs),
            malformed_check4_attr_key_inputs=(
                model.malformed_check4_attr_key_inputs),
            malformed_check4_attr_parent_id_inputs=(
                model.malformed_check4_attr_parent_id_inputs),
            malformed_check4_pad_net_component_id_inputs=(
                model.malformed_check4_pad_net_component_id_inputs),
            malformed_check4_pad_net_pad_id_inputs=(
                model.malformed_check4_pad_net_pad_id_inputs),
            malformed_check4_pad_net_number_inputs=(
                model.malformed_check4_pad_net_number_inputs),
            malformed_check4_layer_head_id_inputs=(
                model.malformed_check4_layer_head_id_inputs),
            malformed_check4_pad_id_inputs=(
                model.malformed_check4_pad_id_inputs),
            malformed_check4_component_id_inputs=(
                model.malformed_check4_component_id_inputs),
            malformed_record_lines=model.malformed_record_lines,
            malformed_record_duplicate_keys=(
                model.malformed_record_duplicate_keys),
            malformed_record_nonfinite_constants=(
                model.malformed_record_nonfinite_constants),
            source_designator_casefold_conflicts=(
                _designator_casefold_conflicts(source_ids)),
        ),
        "not_covered": not_covered,
        "summary": summary,
        # 排除对账披露仅在非空时出现（Round
        # VQ），零案例 schema 逐字不变。
        **({"excluded_designators": {
            key: sorted(values)
            for key, values in
            excluded_designators.items()}}
           if excluded_designators else {}),
        "findings": finding_dicts,
    }


# 供按检查名直接导入的简写；CLI 用 check_production。
check4 = check_production
