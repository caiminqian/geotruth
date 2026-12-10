"""检查③：PCB 侧异网几何间距与短路扫描（v1，直解路）。

对一份 .epcb2 做坐标级几何扫描：把网络名不同的铜图元还原成
线段 / 圆（过孔）/ 多边形（焊盘），逐对计算最小间距，并给出两种发现：

- ``FOREIGN_NET_SHORT``：异网元素实际接触或重叠（间距 ≤ 0）；
- ``SPACING_VIOLATION``：异网间距 > 0 但小于给定的最小间距阈值。

同网元素永远不报；``netName`` 为空的图元（板框、丝印、机械辅助线等非网络
图形）跳过，不参与判定。阈值默认 ``DEFAULT_MIN_SPACING = 6.0`` mil，取嘉立创
EDA 常规两层板的最小线间距量级（约 0.15 mm / 6 mil，即嘉立创工艺能力表里的
细线最小间距）；它是可配置参数，调用方可用 ``min_spacing`` 覆盖。

语料与记录盘点（本机 EDA 4.1.126，2026-12-10 实测导出，非手工拼写的 fixture）：
一份真实 .epcb2 由多份块级文档拼成，DOCHEAD 的 docType 决定所在文档。
本语料含 SYMBOL / FOOTPRINT / DEVICE / PCB 四类文档，经路径解析后：

- PCB 文档：18 条 ``LINE``（其中 11 条因多轮撤销/重布线留下的空 body 删除
  标记，不会进入几何计算；最终有效 7 条）、3 条 ``VIA``（2 条空体删除标记、
  最终有效 1 条）、4 条 ``PAD_NET``、4 条 ``COMPONENT``、4 条 ``NET``（其中
  一个为空 body 的网名清空标记）；另有板框/规则/图层等非网络记录。
- 走线与过孔的网络名直接在记录的 ``netName`` 字段上，例如
  ``LINE`` 的 ``netName`` 为 ``VCC`` / ``$1N1`` / ``GND``；
- 焊盘记录在 **FOOTPRINT 文档**里（``PAD`` 记录给出 centerX/centerY、
  默认外形宽高；``PAD`` 自身 ``netName`` 为空），网络归属由 PCB 文档里
  的 ``PAD_NET`` 以复合 id（``["PAD_NET", 元件 uuid, 焊盘编号, pad 图元 id]``）
  给出。本实现先按 ``PAD`` 图元 id 收集几何，再用 ``PAD_NET`` 的第四段索引
  回填网络、并由第二段索引找到 ``COMPONENT`` 的摆放。
- ``COMPONENT`` 的 ``x`` / ``y`` / ``angle`` 是相对画布的绝对坐标；``PAD``
  的 ``centerX`` / ``centerY`` 是**相对元件原点**的偏移，因此换算绝对坐标
  时需按元件旋转（本语料两个元件 angle 均为 0），焊盘外形朝向另取
  ``relativeAngle``（R1 的焊盘相对元件旋转 90°，D1 为 0°）。

覆盖边界（如实说明，不假装）：
- 线段（LINE）与圆形过孔（VIA）是完整支持面；
- 焊盘按「带旋转的矩形」近似，孔洞、倒角、异形焊盘不从矩形里挖掉：孔洞
  和倒角会把焊盘包络略微放大，因此相对焊盘真空洞的几何判定偏保守（更容易
  报出靠近焊盘边缘的邻近金属）；若后续需要严格按孔壁判定，需单独建模。
- 圆弧（``ARC``）不采样折线，本批语料无 ARC 故不影响本语料结论；简单直线
  ``POLY`` 若带网络名且至少 3 个点，按闭合多边形近似参与判定（复杂曲线段
  会在第一个曲线指令处停止，可能只取其中一段）。``FILL``/``POUR``/
  ``REGION`` 等多环或电镀填充不承诺等价于覆铜，本轮不当作电气铜区。
  FOOTPRINT 文档里的 ``POLY``/``FILL`` 属于封装内部图形，按 ``docType``
  排除，避免把封装图形误当成 PCB 上的铜皮。
- 本检查只判「异网铜是否接触/是否过近」，不判断电气连接是否正确
  （连接拓扑、同网贯通、netlist 一致性仍由检查①负责），也不做 DRC 规则库
  （宽度、铜皮净距、板边距离等），只做几何阈值判定。
- 距离计算为 O(n²)：每个几何体与后续每个异网几何体配对一次；本语料几十个
  几何体的规模可以接受。未来语料量级上升时可改为网格空间索引。
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .check1 import Finding
from .parse import iter_records

EPS = 1e-6
# mil，嘉立创 EDA 常规两层板细线最小间距量级（约 0.15 mm）；可经参数覆盖
DEFAULT_MIN_SPACING = 6.0
_TOUCH_EPS = 1e-6

Point = tuple[float, float]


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


def _segment_polygon_distance(a: Point, b: Point, poly: Sequence[Point]) -> float:
    """线段到多边形（封闭）的最小距离；相交返回 0。"""
    if _point_in_polygon(a, poly) or _point_in_polygon(b, poly):
        return 0.0
    best = float("inf")
    for p, q in zip(poly, poly[1:] + poly[:1]):
        d = _segment_segment_distance(a, b, p, q)
        if d <= _TOUCH_EPS:
            return 0.0
        if d < best:
            best = d
    return best


def _polygon_polygon_distance(poly_a: Sequence[Point], poly_b: Sequence[Point]) -> float:
    """两个简单多边形的无符号最小距离；交叉/包含返回 0。"""
    # 边相交
    for a, b in zip(poly_a, poly_a[1:] + poly_a[:1]):
        for c, d in zip(poly_b, poly_b[1:] + poly_b[:1]):
            if _segments_touch(a, b, c, d):
                return 0.0
    # 任意顶点落入对方内部（含整块包含）
    if any(_point_in_polygon(p, poly_b) for p in poly_a):
        return 0.0
    if any(_point_in_polygon(p, poly_a) for p in poly_b):
        return 0.0
    best = float("inf")
    for a, b in zip(poly_a, poly_a[1:] + poly_a[:1]):
        for c, d in zip(poly_b, poly_b[1:] + poly_b[:1]):
            best = min(best, _segment_segment_distance(a, b, c, d))
    return best


def _segment_circle_distance(a: Point, b: Point, center: Point,
                            radius: float) -> float:
    """线段到圆（过孔埋铜圈）的净间距：到线段距离减半径；穿过圆心内部则为负。"""
    _, d = _point_segment_closest(center, a, b)
    return d - radius


def _circle_circle_distance(c1: Point, r1: float,
                            c2: Point, r2: float) -> float:
    return _dist(c1, c2) - r1 - r2


def _polygon_circle_distance(poly: Sequence[Point], center: Point,
                             radius: float) -> float:
    if _point_in_polygon(center, poly):
        return -radius
    best = min(_point_segment_closest(center, a, b)[1]
               for a, b in zip(poly, poly[1:] + poly[:1]))
    return best - radius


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


@dataclass(frozen=True)
class Circle:
    """圆形过孔或圆形焊盘（VIA / 圆形 PAD）。"""
    net: str
    center: Point
    radius: float
    layer: int | None = None
    primitive_id: str = ""
    kind: str = "VIA"


@dataclass(frozen=True)
class Polygon:
    """多边形元素：矩形焊盘或带网络的 POLY 轮廓近似。"""
    net: str
    points: tuple[Point, ...]
    layer: int | None = None
    primitive_id: str = ""
    kind: str = "PAD"

    def center(self) -> Point:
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
    angle: float
    layer: int | None
    number: str
    hole_diameter: float | None
    shape: str


@dataclass
class _PadLink:
    component_id: str
    number: str
    net: str


def _json_id(value: object) -> list:
    if not isinstance(value, str) or not value.startswith("["):
        return []
    try:
        out = json.loads(value)
    except (json.JSONDecodeError, ValueError):
        return []
    return out if isinstance(out, list) else []


def _float(value: object, default: float = 0.0) -> float:
    try:
        out = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    if not math.isfinite(out):
        return default
    return out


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


def _parse_polyline(raw: object) -> list[Point] | None:
    """解析本语料的可选简单 POLY path；不处理 ARC/C/椭圆等曲线段。"""
    if not isinstance(raw, list) or len(raw) < 4:
        return None
    points: list[Point] = []
    i = 0
    # 形态 R 会给出 x,y,width,height,rot；本项目目前只靠接长线段，
    # 这里把 R 转成四个角点；其他曲线指令不做无损近似。
    if raw and raw[0] == "R":
        try:
            if len(raw) >= 7:
                x, y = float(raw[1]), float(raw[2])
                w, h = float(raw[3]), float(raw[4])
                rot = float(raw[5])
                pts = _pad_polygon((x, y), w, h, rot)
                if len(pts) >= 3:
                    return list(pts)
        except (TypeError, ValueError):
            return None
        return None
    if raw and not isinstance(raw[0], (int, float)):
        i = 1 if raw[0] in ("M", "L", "ARC", "CARC", "C") else 0
    x, y = _float(raw[i]) if i < len(raw) else 0.0, _float(raw[i + 1]) if i + 1 < len(raw) else 0.0
    points.append((x, y))
    i += 2
    while i + 1 < len(raw):
        token = raw[i]
        if token == "L":
            i += 1
            if i + 1 >= len(raw):
                break
            points.append((_float(raw[i]), _float(raw[i + 1])))
            i += 2
            continue
        if token in ("ARC", "CARC"):
            # 半圆/圆弧无法无损还原成折线；停在当前点，保留已收集的直线段。
            break
        if token == "C":
            break
        if isinstance(token, (int, float)) and isinstance(raw[i + 1] if i + 1 < len(raw) else None, (int, float)):
            points.append((_float(token), _float(raw[i + 1])))
            i += 2
            continue
        break
    # 去重
    out: list[Point] = []
    for p in points:
        if not out or _dist(p, out[-1]) > EPS:
            out.append(p)
    return out if len(out) >= 2 else None


class _Model:
    def __init__(self, elements: list) -> None:
        self.elements = elements


def _load_elements(path: str | Path) -> list:
    path = Path(path)
    components: dict[str, _Component] = {}
    pad_defs: dict[str, _PadDef] = {}
    pad_links: dict[str, _PadLink] = {}
    elements: list = []
    doc_type = ""
    for rec in iter_records(path):
        kind = rec.type
        body = rec.body
        if kind == "DOCHEAD":
            doc_type = str(body.get("docType", ""))
            continue
        if kind == "COMPONENT" and doc_type == "PCB":
            component_id = str(rec.head.get("id", body.get("id", "")))
            try:
                components[component_id] = _Component(
                    x=_float(body.get("x")), y=_float(body.get("y")),
                    angle=_float(body.get("angle", body.get("rotation", 0))),
                    mirror=bool(body.get("isMirror", body.get("mirror", False))))
            except (TypeError, ValueError):
                pass
            continue
        # PAD 几何来自 FOOTPRINT 文档，也可能在某些导出里直接落在 PCB 文档，
        # 因此不依赖 doc_type 先收齐；是否真正生效由 PAD_NET 与 COMPONENT 决定。
        if kind == "PAD":
            primitive_id = str(rec.head.get("id", body.get("id", "")))
            if not primitive_id:
                continue
            default_pad = body.get("defaultPad")
            if not isinstance(default_pad, dict):
                default_pad = {}
            width = _float(default_pad.get("width"))
            height = _float(default_pad.get("height"))
            center_x = _float(body.get("centerX"))
            hole = body.get("hole")
            hole_diameter = (_float(hole.get("width"))
                             if isinstance(hole, dict) and hole.get("width") is not None
                             else None)
            pad_defs[primitive_id] = _PadDef(
                center_x=center_x,
                center_y=_float(body.get("centerY")),
                width=width,
                height=height,
                angle=_float(body.get("padAngle")) + _float(body.get("relativeAngle")),
                layer=(None if _float(body.get("layerId")) in (14.0, 0.0)
                       else int(_float(body.get("layerId"))) or None),
                number=str(body.get("num", "")),
                hole_diameter=hole_diameter,
                shape=str(default_pad.get("padType", "")),
            )
            continue
        if doc_type != "PCB":
            continue
        if kind == "PAD_NET":
            parts = _json_id(rec.head.get("id"))
            if len(parts) >= 4:
                pad_id = str(parts[3]) if parts[3] is not None else ""
                if pad_id:
                    pad_links[pad_id] = _PadLink(
                        component_id=str(parts[1]),
                        number=str(parts[2]) if parts[2] is not None else "",
                        net=str(body.get("padNet") or ""),
                    )
            continue
        if kind == "LINE":
            net = str(body.get("netName") or "")
            if not net:
                continue
            try:
                a = (_float(body.get("startX")), _float(body.get("startY")))
                b = (_float(body.get("endX")), _float(body.get("endY")))
                layer = body.get("layerId")
                layer_i = int(_float(layer)) if layer is not None else None
            except (TypeError, ValueError):
                continue
            if a == b:
                continue
            elements.append(Segment(net, a, b, layer_i,
                                    str(rec.head.get("id", "")), "LINE"))
        elif kind == "VIA":
            net = str(body.get("netName") or "")
            diameter = _float(body.get("viaDiameter"))
            if not net or diameter <= 0:
                continue
            try:
                center = (_float(body.get("centerX")), _float(body.get("centerY")))
            except (TypeError, ValueError):
                continue
            elements.append(Circle(net, center, diameter / 2.0, None,
                                   str(rec.head.get("id", "")), "VIA"))
        elif kind == "POLY" and str(body.get("netName") or ""):
            # 填充/覆铜多边形：按闭合多边形近似。路径含曲线段时 _parse_polyline
            # 会停在最后一个可用点，因此结果可能偏保守，文档里同样标注。
            poly = _parse_polyline(body.get("path"))
            if poly and len(poly) >= 3:
                layer = body.get("layerId")
                layer_i = int(_float(layer)) if layer is not None else None
                elements.append(Polygon(str(body.get("netName")),
                                        tuple(poly), layer_i,
                                        str(rec.head.get("id", "")), "POLY"))
        elif kind == "FILL" and str(body.get("netName") or ""):
            # FILL 在 PCB 里可能是电镀/溢流填充，不承诺与覆铜等价；本轮不
            # 把 FILL 当作铜区，避免把非导电装饰误当几何障碍。
            continue

    # ---- 焊盘：由 PAD_NET + COMPONENT 把相对坐标落到画布 ----
    for pad_id, pad in pad_defs.items():
        link = pad_links.get(pad_id)
        if not link or not link.net:
            continue
        comp = components.get(link.component_id)
        if comp is None:
            continue
        if not (pad.width > 0 and pad.height > 0):
            continue
        local = (-pad.center_x if comp.mirror else pad.center_x,
                 -pad.center_y if comp.mirror else pad.center_y)
        rad = math.radians(comp.angle)
        cosr, sinr = math.cos(rad), math.sin(rad)
        x = comp.x + local[0] * cosr - local[1] * sinr
        y = comp.y + local[0] * sinr + local[1] * cosr
        orientation = comp.angle + pad.angle
        poly = _pad_polygon((x, y), pad.width, pad.height, orientation)
        elements.append(Polygon(link.net, poly, pad.layer,
                                str(pad_id), "PAD"))
    return elements


def _layers_compatible(a, b) -> bool:
    if isinstance(a, Circle) or isinstance(b, Circle):
        # 过孔贯穿层；与其它层的铜同等对待。
        return True
    la, lb = getattr(a, "layer", None), getattr(b, "layer", None)
    if la is None or lb is None:
        return True
    return la == lb


def _distance(a, b) -> float:
    if isinstance(a, Segment) and isinstance(b, Segment):
        return _segment_segment_distance(a.a, a.b, b.a, b.b)
    if isinstance(a, Circle) and isinstance(b, Circle):
        return _circle_circle_distance(a.center, a.radius, b.center, b.radius)
    if isinstance(a, Segment) and isinstance(b, Circle):
        return _segment_circle_distance(a.a, a.b, b.center, b.radius)
    if isinstance(a, Circle) and isinstance(b, Segment):
        return _segment_circle_distance(b.a, b.b, a.center, a.radius)
    if isinstance(a, Polygon) and isinstance(b, Segment):
        return _segment_polygon_distance(b.a, b.b, a.points)
    if isinstance(a, Segment) and isinstance(b, Polygon):
        return _segment_polygon_distance(a.a, a.b, b.points)
    if isinstance(a, Polygon) and isinstance(b, Circle):
        return _polygon_circle_distance(a.points, b.center, b.radius)
    if isinstance(a, Circle) and isinstance(b, Polygon):
        return _polygon_circle_distance(b.points, a.center, a.radius)
    if isinstance(a, Polygon) and isinstance(b, Polygon):
        return _polygon_polygon_distance(a.points, b.points)
    return float("inf")


def _anchor(geom) -> Point:
    if isinstance(geom, Segment):
        return ((geom.a[0] + geom.b[0]) / 2.0, (geom.a[1] + geom.b[1]) / 2.0)
    if isinstance(geom, Circle):
        return geom.center
    return geom.center()


# --------------------------------------------------------------------------
# 检查入口
# --------------------------------------------------------------------------


def check_spacing(path: str | Path, min_spacing: float = DEFAULT_MIN_SPACING) -> list[Finding]:
    """扫描 ``path`` 的异网元素，返回 Finding 列表（按几何发现顺序）。"""
    threshold = max(0.0, float(min_spacing))
    elements = _load_elements(path)
    findings: list[Finding] = []
    for i, a in enumerate(elements):
        for b in elements[i + 1:]:
            if a.net == b.net:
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
            anchor = _anchor(a)
            detail = {
                "kind_a": a.kind,
                "primitive_id_a": a.primitive_id,
                "net_a": a.net,
                "kind_b": b.kind,
                "primitive_id_b": b.primitive_id,
                "net_b": b.net,
                "clearance": round(d, 3),
                "threshold": threshold,
            }
            if kind == "FOREIGN_NET_SHORT":
                message = (f"异网元素 {a.kind} {a.net!r} 与 {b.kind} {b.net!r} "
                           f"接触/重叠（间距 {d:.3g} mil）")
            else:
                message = (f"异网间距 {d:.3f} mil 小于阈值 {threshold:g} mil："
                           f"{a.net!r} 的 {a.kind} 与 {b.net!r} 的 {b.kind}")
            findings.append(Finding(kind, message, net=a.net,
                                    x=anchor[0], y=anchor[1], detail=detail))
    return findings


def summarize_elements(elements: Iterable) -> dict[str, int]:
    """返回 {kind: count}，供 CLI 输出/测试盘点。"""
    counts: dict[str, int] = {}
    for e in elements:
        counts[e.kind] = counts.get(e.kind, 0) + 1
    return counts


def load_elements(path: str | Path) -> list:
    """公开入口：返回一份 .epcb2 里参与几何计算的元素列表（无同网配对语义）。"""
    return _load_elements(path)
