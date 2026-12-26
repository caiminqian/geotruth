"""检查①：网络名与几何连通一致性（v1，直解路）。

证据基础（tests/fixtures/demo/P1.esch2 实测，客户端 4.1.126 格式）：
- 导线几何在 LINE 记录里：`lineGroup` = 所属 WIRE 的 head id，
  startX/startY/endX/endY 为画布绝对坐标；WIRE 记录本身只是分组壳。
- 引脚模板在 PIN 记录里：`partId` + 相对坐标 (x, y)。实测模板坐标即连接点，
  经器件实例的 (x, y, rotation, isMirror) 变换得绝对坐标——已用 Demo 闭环
  的已知几何核对：R1 引脚 → (280,300)/(320,300)，D1（旋转 180）→
  (480,300)/(520,300)，与导线端点逐点吻合。
- 网络标号（电源/地标号）是 COMPONENT 实例：其 ATTR（parentId = 实例 id）
  含 key="Global Net Name"，value 即网名（VCC/GND）；普通器件由 ATTR
  "Designator" 给出位号（R1/D1）。两者皆无的实例（如标题栏图框）跳过。

v1 覆盖（源数据可诚实支撑的部分）：
1. NET_FLAG_UNATTACHED —— 网络标号的连接点（= 实例原点，实测标号符号的
   PIN 模板均在 (0,0)）不落在任何导线段上。这正是 Demo 历史上的真实缺陷
   形态：标号引脚与器件引脚仅坐标重合、无导线穿过时不构成连接。
2. PIN_UNCONNECTED —— 器件引脚绝对坐标不落在任何导线段上。
3. SAME_NET_DISCONNECTED_ISLANDS —— 同名网络标号落在 ≥2 个互不相连的
   导线连通分量上（同名异岛）。
4. WIRE_ENDPOINT_NEAR_MISS —— 导线端点与某引脚/标号点距离在 (0, 10]
   画布单位内却未接上（疑似差一点没连上）。容差取 10：Demo 中合法线桩
   自由端距最近引脚为 30，不会误报。
5. FLOATING_WIRE —— 整个导线连通分量上既无引脚也无标号（悬空导线）。

v1 不覆盖（数据或方法尚不支持，不假装）：
- 导线段本身不带网名 ATTR（实测 WIRE 无 Name/Global Net Name 属性），
  故"同名导线分岛"只能经同名标号间接判定，无法对无标号网络（如 Demo 的
  $1N1 中间网）做同名一致性核对；无标号网络的连通性只能靠引脚附着间接
  覆盖（检查 2）。
- 引脚编号/名称与网络的对应关系属检查②（三方映射），本检查只判几何附着，
  不判"连对没连对"。
- isMirror 变换按"先镜像后旋转"的通行约定实现，当前 fixture 无镜像实例，
  该分支未经实测语料验证。
- 无 Designator 且无 Global Net Name 的器件实例会被当作"其他图元"跳过，
  其引脚不检（图框即属此类；真实器件若缺位号属性也会被漏检，属已知缺口）。
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .parse import iter_records

EPS = 1e-6
NEAR_MISS_TOL = 10.0  # 画布单位，依据见模块 docstring 检查 4

Point = tuple[float, float]


@dataclass
class Finding:
    kind: str
    message: str
    net: str | None = None
    x: float | None = None
    y: float | None = None
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ---------- 几何原语 ----------

def _cross(o: Point, a: Point, b: Point) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def point_on_segment(p: Point, a: Point, b: Point) -> bool:
    if abs(_cross(a, b, p)) > EPS:
        return False
    return (
        min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS
    )


def segments_touch(a: Point, b: Point, c: Point, d: Point) -> bool:
    """两线段相交或接触（含端点落在对方上、共线重叠）。"""
    if point_on_segment(a, c, d) or point_on_segment(b, c, d):
        return True
    if point_on_segment(c, a, b) or point_on_segment(d, a, b):
        return True
    d1 = _cross(c, d, a)
    d2 = _cross(c, d, b)
    d3 = _cross(a, b, c)
    d4 = _cross(a, b, d)
    return ((d1 > EPS) != (d2 > EPS)) and ((d3 > EPS) != (d4 > EPS))


def _dist(p: Point, q: Point) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _transform(tx: float, ty: float, rotation: float, mirror: bool,
               cx: float, cy: float) -> Point:
    """符号模板相对坐标 → 画布绝对坐标（先镜像、后旋转、再平移）。"""
    if mirror:
        tx = -tx
    rad = math.radians(rotation)
    cosr, sinr = math.cos(rad), math.sin(rad)
    return (cx + tx * cosr - ty * sinr, cy + tx * sinr + ty * cosr)


def _transform_angle(value: object,
                     stats: dict[str, int] | None = None) -> float:
    """变换角只认有限 JSON 数字（int/float，非 bool），与 check2 同口径。

    ``None`` 视为未设，不计数；字符串数字、bool、NaN/inf 等畸形值
    不猜角度：计数披露并回退既有默认 0.0。此前无 try 的 ``float()``
    对 ``"abc"``/``None`` 直接抛错，对 ``"90"``/``True`` 静默接受，
    NaN/inf 直接进几何产生 NaN 坐标。
    """
    if value is None:
        return 0.0
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        if stats is not None:
            stats["malformed_rotation_inputs"] += 1
        return 0.0
    return float(value)


def _transform_mirror(value: object,
                      stats: dict[str, int] | None = None) -> bool:
    """镜像只认 JSON 布尔 ``true``，与 check2 同口径。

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


# ---------- 语义模型 ----------

@dataclass
class _Instance:
    inst_id: str
    part_id: str
    x: float
    y: float
    rotation: float
    mirror: bool
    designator: str | None
    net_name: str | None  # 非空 ⇒ 网络标号实例


@dataclass
class _Segment:
    wire_id: str
    a: Point
    b: Point


def _load(path: str | Path,
          stats: dict[str, int] | None = None
          ) -> tuple[list[_Instance], list[_Segment],
                     dict[str, list[Point]]]:
    attrs: dict[str, dict[str, object]] = {}
    pin_templates: dict[str, list[Point]] = {}
    raw_components: list[tuple[str, dict]] = []
    segments: list[_Segment] = []
    for rec in iter_records(path):
        b = rec.body
        if rec.type == "ATTR":
            pid = b.get("parentId")
            if pid and b.get("key") and b.get("value") is not None:
                attrs.setdefault(str(pid), {})[str(b["key"])] = b["value"]
        elif rec.type == "PIN":
            if "x" in b and "y" in b and b.get("partId"):
                pin_templates.setdefault(str(b["partId"]), []).append(
                    (float(b["x"]), float(b["y"])))
        elif rec.type == "COMPONENT":
            # ATTR 与 COMPONENT 在文件中的先后不保证，实例化推迟到读完后
            if "x" in b and "y" in b and b.get("partId"):
                raw_components.append((str(rec.head.get("id", "")), b))
        elif rec.type == "LINE":
            segments.append(_Segment(
                wire_id=str(b.get("lineGroup", "")),
                a=(float(b["startX"]), float(b["startY"])),
                b=(float(b["endX"]), float(b["endY"])),
            ))
    instances: list[_Instance] = []
    for inst_id, b in raw_components:
        a = attrs.get(inst_id, {})
        instances.append(_Instance(
            inst_id=inst_id,
            part_id=str(b["partId"]),
            x=float(b["x"]), y=float(b["y"]),
            rotation=_transform_angle(b.get("rotation", 0.0), stats),
            mirror=_transform_mirror(b.get("isMirror", False), stats),
            designator=(str(a["Designator"])
                        if a.get("Designator") else None),
            net_name=(str(a["Global Net Name"])
                      if a.get("Global Net Name") else None),
        ))
    return instances, segments, pin_templates


class _DSU:
    def __init__(self, n: int) -> None:
        self.p = list(range(n))

    def find(self, i: int) -> int:
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def union(self, i: int, j: int) -> None:
        ri, rj = self.find(i), self.find(j)
        if ri != rj:
            self.p[rj] = ri


# ---------- 检查主体 ----------

def check_connectivity(path: str | Path,
                       stats: dict[str, int] | None = None
                       ) -> list[Finding]:
    instances, segments, pin_templates = _load(path, stats)
    findings: list[Finding] = []

    # 导线连通分量（线段两两接触即同分量）
    dsu = _DSU(len(segments))
    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            si, sj = segments[i], segments[j]
            if segments_touch(si.a, si.b, sj.a, sj.b):
                dsu.union(i, j)

    def attached_seg_idx(p: Point) -> list[int]:
        return [i for i, s in enumerate(segments)
                if point_on_segment(p, s.a, s.b)]

    # 收集全部连接点（引脚 + 标号），供 near-miss 与悬空判定
    pin_points: list[tuple[Point, _Instance]] = []
    for inst in instances:
        if inst.net_name or not inst.designator:
            continue
        for tp in pin_templates.get(inst.part_id, []):
            pin_points.append(
                (_transform(tp[0], tp[1], inst.rotation, inst.mirror,
                            inst.x, inst.y), inst))
    flag_points: list[tuple[Point, _Instance]] = [
        ((inst.x, inst.y), inst) for inst in instances if inst.net_name
    ]
    all_points = [p for p, _ in pin_points] + [p for p, _ in flag_points]

    # 1. 网络标号附着 + 3. 同名异岛
    roots_by_net: dict[str, set[int]] = {}
    for p, inst in flag_points:
        idxs = attached_seg_idx(p)
        if not idxs:
            findings.append(Finding(
                kind="NET_FLAG_UNATTACHED",
                message=(f"网络标号 {inst.net_name} 在 ({p[0]:g},{p[1]:g}) "
                         f"未落在任何导线段上——仅与引脚坐标重合不构成连接"),
                net=inst.net_name, x=p[0], y=p[1],
                detail={"component_id": inst.inst_id},
            ))
        else:
            roots_by_net.setdefault(inst.net_name or "", set()).update(
                dsu.find(i) for i in idxs)
    for net, roots in sorted(roots_by_net.items()):
        if len(roots) >= 2:
            findings.append(Finding(
                kind="SAME_NET_DISCONNECTED_ISLANDS",
                message=(f"网络 {net} 的标号落在 {len(roots)} 个互不相连的"
                         f"导线分量上（同名异岛）"),
                net=net,
                detail={"components": sorted(roots)},
            ))

    # 2. 器件引脚附着
    for p, inst in pin_points:
        if not attached_seg_idx(p):
            findings.append(Finding(
                kind="PIN_UNCONNECTED",
                message=(f"器件 {inst.designator} 有引脚在 ({p[0]:g},{p[1]:g}) "
                         f"未落在任何导线段上"),
                x=p[0], y=p[1],
                detail={"designator": inst.designator,
                        "part_id": inst.part_id,
                        "component_id": inst.inst_id},
            ))

    # 4. 导线端点 near-miss
    seen_endpoints: set[Point] = set()
    for s in segments:
        for ep in (s.a, s.b):
            if ep in seen_endpoints:
                continue
            seen_endpoints.add(ep)
            best: tuple[float, Point] | None = None
            for p in all_points:
                d = _dist(ep, p)
                if EPS < d <= NEAR_MISS_TOL and not point_on_segment(p, s.a, s.b):
                    if best is None or d < best[0]:
                        best = (d, p)
            if best is not None:
                d, p = best
                findings.append(Finding(
                    kind="WIRE_ENDPOINT_NEAR_MISS",
                    message=(f"导线端点 ({ep[0]:g},{ep[1]:g}) 距连接点 "
                             f"({p[0]:g},{p[1]:g}) 仅 {d:.1f} 单位却未接上"
                             f"（疑似差一点没连上）"),
                    x=ep[0], y=ep[1],
                    detail={"wire_id": s.wire_id,
                            "target": [p[0], p[1]],
                            "distance": round(d, 3)},
                ))

    # 5. 悬空导线分量
    attached_roots: set[int] = set()
    for p in all_points:
        attached_roots.update(dsu.find(i) for i in attached_seg_idx(p))
    wires_by_root: dict[int, set[str]] = {}
    for i, s in enumerate(segments):
        wires_by_root.setdefault(dsu.find(i), set()).add(s.wire_id)
    for root, wire_ids in sorted(wires_by_root.items()):
        if root not in attached_roots:
            findings.append(Finding(
                kind="FLOATING_WIRE",
                message="导线分量上既无器件引脚也无网络标号（悬空导线）",
                detail={"wire_ids": sorted(wire_ids)},
            ))

    return findings
