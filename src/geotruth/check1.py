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
1. NET_FLAG_UNATTACHED —— 网络标号的连接点（符号 PIN 模板经实例变换，
   Round TN；实测标号符号模板在 (0,0)，无模板时回退实例原点）不落在
   任何导线段上。这正是 Demo 历史上的真实缺陷
   形态：标号引脚与器件引脚仅坐标重合、无导线穿过时不构成连接。
2. PIN_UNCONNECTED —— 器件引脚绝对坐标不落在任何导线段上。
3. SAME_NET_DISCONNECTED_ISLANDS —— 同名网络标号落在 ≥2 个互不相连的
   导线连通分量上（同名异岛）。
4. WIRE_ENDPOINT_NEAR_MISS —— 导线端点与某引脚/标号点距离在 (0, 10]
   画布单位内却未接上（疑似差一点没连上）。容差取 10：Demo 中合法线桩
   自由端距最近引脚为 30，不会误报。
5. FLOATING_WIRE —— 整个导线连通分量上既无引脚也无标号（悬空导线）。
6. DIFFERENT_NETS_SAME_ISLAND —— ≥2 个具名异名标号同落一个导线
   分量（异名同岛，原理图级短路；$ 自动网名不参与，Round TL）。
   网名分组 casefold + 首尾空白归一（Round TL）。

v1 不覆盖（数据或方法尚不支持，不假装）：
- 导线段本身不带网名 ATTR（实测 WIRE 无 Name/Global Net Name 属性），
  故"同名导线分岛"只能经同名标号间接判定，无法对无标号网络（如 Demo 的
  $1N1 中间网）做同名一致性核对；无标号网络的连通性只能靠引脚附着间接
  覆盖（检查 2）。
- 引脚编号/名称与网络的对应关系属检查②（三方映射），本检查只判几何附着，
  不判"连对没连对"。
- isMirror 变换按"先镜像后旋转"的通行约定实现，当前 fixture 无镜像实例，
  该分支未经实测语料验证。
- 导线交叉（十字交叉、无端点落在对方段上）按接触判连通：fixture 无
  junction 连接点记录类型可区分"交叉不连接"与"交叉带连接点"，改判
  会对以交叉段表达的连接点制造假分岛，故维持接触口径并在此披露
  （Round TJ pin 住）。退化零长 LINE 不构成连接（与 check2 同口径，
  Round TJ）：排除出几何并计数披露。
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
    # 叉积是面积量：容差须随段长缩放（垂距 <= EPS），绝对 EPS
    # 在长段上把精确共线点因浮点舍入误判未附着（Round TJ 合成
    # 证明：1e9 量级长对角线随机共线点约 35% 被拒）。短段以
    # max(1, len) 保底，垂距口径与包围盒 EPS 一致。
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    if abs(_cross(a, b, p)) > EPS * max(1.0, length):
        return False
    return (
        min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS
    )


def segments_touch(a: Point, b: Point, c: Point, d: Point) -> bool:
    """两线段相交或接触（含端点落在对方上、共线重叠）。

    内部交叉用叉积精确符号判定：此前以绝对 EPS 作符号阈值，
    小正叉积被当负侧，长段/短段口径不一致（Round TJ）。端点
    共线（含共线重叠、T 形）已由 point_on_segment 先行判定，
    此处只剩严格异侧的内部交叉。
    """
    if point_on_segment(a, c, d) or point_on_segment(b, c, d):
        return True
    if point_on_segment(c, a, b) or point_on_segment(d, a, b):
        return True
    d1 = _cross(c, d, a)
    d2 = _cross(c, d, b)
    d3 = _cross(a, b, c)
    d4 = _cross(a, b, d)
    return ((d1 > 0) != (d2 > 0) and d1 != 0 and d2 != 0
            and (d3 > 0) != (d4 > 0) and d3 != 0 and d4 != 0)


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
    NaN/inf 直接进几何产生 NaN 坐标。超大 int（``10**400``）的
    ``math.isfinite``/``float`` 均抛 ``OverflowError``（Round RL，
    与 check4 Round RF 同款）：先转换再判有限，按畸形计数回退，
    不让未捕获溢出中断整批。
    """
    if value is None:
        return 0.0
    result: float | None = None
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            result = float(value)
        except OverflowError:
            result = None
    if result is None or not math.isfinite(result):
        if stats is not None:
            stats["malformed_rotation_inputs"] = \
                stats.get("malformed_rotation_inputs", 0) + 1
        return 0.0
    return result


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
    scope: int = 0  # DOCHEAD 文档作用域（Round TP）
    # finding detail 显示名（Round UV）：KiCad 实例
    # part_id 为逐实例唯一模板键，显示 lib_id。
    part_label: str | None = None


@dataclass
class _Segment:
    wire_id: str
    a: Point
    b: Point
    scope: int = 0  # DOCHEAD 文档作用域（Round TP）


def _attr_parent_id(value: object,
                    stats: dict[str, int] | None = None) -> str:
    """ATTR body ``parentId`` 严格判定（Round QO）。

    返回值是 ``attrs`` 的元件 head id 键，与 COMPONENT head id
    （``_component_head_id``）join。此前 ``str(pid)`` 静默强制：
    真值畸形 ``123`` 变 ``"123"``，可命中合法字符串 head id
    ``"123"`` 的元件、伪造源文件未写为字符串的 ATTR→元件 join；
    ``["c1"]`` 变 ``"['c1']"`` 等永不命中的形态静默丢标签；
    假值畸形 ``0``/``False``/``[]`` 经既有真值门与缺失/``None``
    同被跳过、无披露。现与 QN/QM 同口径：只认字符串原样返回
    （不 strip，``" c1 "`` 与今日一致）；合法空串 ``""`` 为空
    父键、门控关闭、不计数；缺失/``None`` 视为未设、返回 ``""``
    不计数；在场但非字符串（含 ``0``/``False``/``[]``）逐 ATTR
    记录计数 ``malformed_check1_attr_parent_id_inputs`` 并回退
    ``""``，不猜父键、不按强制结果成链。回退 ``""`` 关闭同记录
    写入，畸形记录不覆盖既有合法标签。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check1_attr_parent_id_inputs"] = \
            stats.get("malformed_check1_attr_parent_id_inputs", 0) + 1
    return ""


def _attr_key(value: object,
              stats: dict[str, int] | None = None) -> str:
    """ATTR body ``key`` 严格判定（Round QO）。

    返回值是 ``attrs[parentId]`` 的键，随后由实例化处按
    ``"Designator"`` / ``"Global Net Name"`` 读取。此前
    ``str(b["key"])`` 静默强制：真值畸形 ``123`` 变 ``"123"``，
    能命中同名字面键或永不命中并静默丢标签；假值畸形
    ``0``/``False``/``[]`` 经既有真值门与缺失/``None`` 同跳过。
    现与 QN 同口径：只认字符串原样返回（不 strip）；合法空串
    ``""`` 门控关闭、不计数；缺失/``None`` 未设返回 ``""``
    不计数；在场非字符串（含 ``0``/``False``/``[]``）逐 ATTR
    记录计数 ``malformed_check1_attr_key_inputs`` 并回退 ``""``。
    ``parentId`` 先读、``key`` 独立读取（parent 缺失/畸形时
    畸形 key 仍计数，同 QN 的 check3 ATTR 读序）；回退 ``""``
    使同记录不写入、不覆盖既有合法标签。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check1_attr_key_inputs"] = \
            stats.get("malformed_check1_attr_key_inputs", 0) + 1
    return ""


def _pin_part_id(value: object,
                 stats: dict[str, int] | None = None) -> str:
    """PIN body ``partId`` 严格判定（Round QO）。

    返回值是 ``pin_templates`` 的键，与 COMPONENT ``part_id``
    （``_component_part_id``）join。此前 ``str(b["partId"])``
    静默强制：真值畸形 ``123`` 变 ``"123"``，可命中合法字符串
    ``partId="123"`` 的元件、把引脚模板伪造挂到别的器件上；
    假值畸形经既有真值门跳过无披露。现只认字符串原样返回
    （不 strip）；合法空串 ``""`` 门控关闭、不计数；缺失/
    ``None`` 未设返回 ``""`` 不计数；在场非字符串（含
    ``0``/``False``/``[]``）逐 PIN 记录计数
    ``malformed_check1_pin_part_id_inputs`` 并回退 ``""``，不猜
    partId、不建模板。本字段仅在既有 x/y 存在门通过后读取
    （x 或 y 缺失的 PIN 不读 partId、不计数）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check1_pin_part_id_inputs"] = \
            stats.get("malformed_check1_pin_part_id_inputs", 0) + 1
    return ""


def _component_head_id(value: object,
                       stats: dict[str, int] | None = None) -> str:
    """COMPONENT head ``id`` 严格判定（Round QO）。

    返回值是 ``attrs`` 查表键，与 ATTR ``parentId`` join。此前
    ``str(rec.head.get("id", ""))`` 静默强制：真值畸形 ``123``
    变 ``"123"``，可命中合法字符串 ``parentId="123"`` 的 ATTR、
    伪造标签；缺失/``None`` 此处 ``None`` 曾变 ``"None"``，
    可命中 ``parentId`` 字符串 ``"None"``。现只认字符串原样
    返回；缺失/``None`` 未设返回 ``""`` 不计数；在场非字符串
    （含 ``0``/``False``/``[]``）逐 COMPONENT 记录计数
    ``malformed_check1_component_head_id_inputs`` 并回退 ``""``。
    仅在既有 x/y 与合法非空 partId 门通过后读取（被跳过的
    COMPONENT 不读 head id、不计数）。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check1_component_head_id_inputs"] = \
            stats.get("malformed_check1_component_head_id_inputs", 0) + 1
    return ""


def _component_part_id(value: object,
                       stats: dict[str, int] | None = None) -> str:
    """COMPONENT body ``partId`` 严格判定（Round QO）。

    返回值存入实例 ``part_id``，与 PIN ``partId`` 模板 join。
    此前读取两次且均 ``str()`` 强制（门控处真值、实例化处
    ``str(b["partId"])``）：真值畸形可命中合法字符串 partId
    的 PIN 模板、伪造引脚几何，假值畸形经门控跳过无披露。
    现只认字符串原样返回（不 strip）；合法空串 ``""`` 门控
    关闭、不计数；缺失/``None`` 未设返回 ``""`` 不计数；在场
    非字符串（含 ``0``/``False``/``[]``）逐 COMPONENT 记录
    计数一次 ``malformed_check1_component_part_id_inputs`` 并
    回退 ``""``（同一严格值存入实例，不在实例化处重复读/计）。
    仅在既有 x/y 存在门通过后读取。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check1_component_part_id_inputs"] = \
            stats.get("malformed_check1_component_part_id_inputs", 0) + 1
    return ""


def _line_group(value: object,
                stats: dict[str, int] | None = None) -> str:
    """LINE body ``lineGroup`` 严格判定（Round QO）。

    返回值是线段 ``wire_id``（仅用于 FLOATING_WIRE/近失 detail
    标示，不参与连通性 join）。此前 ``str(b.get("lineGroup",""))``
    静默强制：``123`` 变 ``"123"``、``None`` 变 ``"None"``，
    标签失真无披露。现只认字符串原样返回；缺失/``None`` 未设
    返回 ``""`` 不计数；在场非字符串（含 ``0``/``False``/``[]``）
    逐 LINE 记录计数 ``malformed_check1_line_group_inputs`` 并
    回退 ``""``（与未设同形，不猜组名）。每条 LINE 均读取，
    线段几何仍按原样加入。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_check1_line_group_inputs"] = \
            stats.get("malformed_check1_line_group_inputs", 0) + 1
    return ""


_COORDINATE_BOUND = 1e9


def _line_endpoint_coordinate(value: object) -> float | None:
    """LINE 端点 / PIN / COMPONENT 坐标严格判定（Round QT/QW，与 check2 Round QS 同口径）。

    合法：有限 JSON 数字（int/float，排除 bool）与可 ``float()``
    解析为有限数的字符串（数字字符串为既有合法接受行为，保持不变）。
    缺失/``None``/bool/list/dict/非数字串/NaN/inf/溢出大整数返回
    ``None``，由 LINE 分支整条跳过并计数一次
    ``malformed_check1_line_endpoint_inputs``；PIN/COMPONENT 坐标
    （Round QW）复用同一判定，整条记录跳过并逐记录计数
    ``malformed_check1_pin_coordinate_inputs`` /
    ``malformed_check1_component_coordinate_inputs``（空 body 墓碑
    跳过不计数）。
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:
            return None
    elif isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
    else:
        return None
    if not math.isfinite(number) or abs(number) > _COORDINATE_BOUND:
        # Round RP 入口钳制：超大有限坐标（1e308 量级）进几何后
        # _transform 相加溢出 inf 进 JSON（非法）、叉积 inf-inf=nan
        # 使 point_on_segment 误判附着。阈值 1e9（画布单位）远超
        # 物理板面量级，超界与畸形同口径整条跳过计数披露。
        return None
    return number


def _designator(value: object,
                stats: dict[str, int] | None = None) -> str | None:
    """ATTR ``Designator`` 标签值严格判定（Round QO）。

    在实例化时逐实例读取合并后的 ``attrs`` 值。此前
    ``str(a["Designator"]) if a.get("Designator") else None``：
    真值畸形 ``123`` 变 ``"123"``、``["R1"]`` 变 ``"['R1']"``，
    伪造位号并进入 finding message/detail；假值畸形经既有
    真值门落 None、无披露。现只认字符串原样返回（不 strip；
    合法空串沿既有真值门落 ``None`` 不计数）；缺失/``None``
    未设落 ``None`` 不计数；在场非字符串（含 ``0``/``False``/
    ``[]``）逐实例读取计数 ``malformed_check1_designator_inputs``
    并回退 ``None``，不猜位号。回退 ``None`` 与未设同义：
    该实例不再作为器件引脚报 PIN_UNCONNECTED（拆除伪造标签
    的已披露代价）。重复 ATTR 后写覆盖语义不变。
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value or None
    if stats is not None:
        stats["malformed_check1_designator_inputs"] = \
            stats.get("malformed_check1_designator_inputs", 0) + 1
    return None


def _global_net_name(value: object,
                     stats: dict[str, int] | None = None) -> str | None:
    """ATTR ``Global Net Name`` 标签值严格判定（Round QO）。

    在实例化时逐实例读取合并后的 ``attrs`` 值；非空返回值使
    实例成为网络标号。此前 ``str(...) if a.get(...) else None``：
    真值畸形 ``123`` 变 ``"123"``、``["GND"]`` 变 ``"['GND']"``，
    伪造网络标号与 NET_FLAG_UNATTACHED/SAME_NET_DISCONNECTED_
    ISLANDS 发现；假值畸形经既有真值门落 None、无披露。现只
    认字符串，首尾空白归一后返回（Round TL；合法空串沿既有
    真值门落 ``None`` 不计数，纯空白计 malformed）；缺失/
    ``None`` 未设落 ``None`` 不计数；
    在场非字符串（含 ``0``/``False``/``[]``）逐实例读取计数
    ``malformed_check1_global_net_name_inputs`` 并回退
    ``None``，不猜网络名。回退 ``None`` 与未设同义：畸形记录
    不再成为网络标号，既不伪造也不保留标号。重复 ATTR 后写
    覆盖语义不变。
    """
    if value is None:
        return None
    if isinstance(value, str):
        # 首尾空白归一（Round TL）：此前 "GND " 与 "GND" 是两个
        # 网络，同名异岛漏报；纯空白名是真值标号、附着后零
        # finding 静默。现 strip 后返回，纯空白计 malformed
        # 披露并回退 None；合法空串仍不计数（未设口径不变）。
        stripped = value.strip()
        if stripped:
            return stripped
        if value and stats is not None:
            stats["malformed_check1_global_net_name_inputs"] = \
                stats.get("malformed_check1_global_net_name_inputs", 0) + 1
        return None
    if stats is not None:
        stats["malformed_check1_global_net_name_inputs"] = \
            stats.get("malformed_check1_global_net_name_inputs", 0) + 1
    return None


def _load(path: str | Path,
          stats: dict[str, int] | None = None
          ) -> tuple[list[_Instance], list[_Segment],
                     dict[str, list[Point]]]:
    # 文档作用域隔离（Round TP）：多页原理图同文件时，
    # ATTR/实例/导线只在同一 DOCHEAD 文档内相连；此前
    # 全局几何使跨页同坐标误判连接、跨页同名全局网
    # 误报同名异岛、异页异名同坐标误报异名同岛。
    # 全局网名跨页按名连接（不要求几何相连），同页内
    # 同名异岛口径不变。PIN 模板仍按 partId 全局查
    # （符号文档与原理图页本就不同文档）。
    attrs: dict[tuple[int, str], dict[str, object]] = {}
    current_scope = 0
    pin_templates: dict[str, list[Point]] = {}
    raw_components: list[tuple[int, str, str, float, float, dict]] = []
    segments: list[_Segment] = []
    attr_overwrites: list[tuple[int, str, str, object, object]] = []
    for rec in iter_records(path, stats):
        b = rec.body
        if rec.type == "DOCHEAD":
            current_scope += 1
        elif rec.type == "ATTR":
            pid = _attr_parent_id(b.get("parentId"), stats)
            key = _attr_key(b.get("key"), stats)
            if pid and key and b.get("value") is not None:
                existing = attrs.setdefault((current_scope, pid), {})
                if key in existing:
                    attr_overwrites.append(
                        (current_scope, pid, key,
                         existing[key], b["value"]))
                existing[key] = b["value"]
        elif rec.type == "PIN":
            if not b:
                # 空 body 是删除墓碑：跳过不计数（Round QW）。
                continue
            # x/y 严格有限判定先于 partId 读取（Round QW，镜像
            # QT/QV）：缺失/None/bool/容器/非数字串/NaN/inf/溢出
            # 大整数整条跳过并逐记录计数一次。
            x = _line_endpoint_coordinate(b.get("x"))
            y = _line_endpoint_coordinate(b.get("y"))
            if x is None or y is None:
                if stats is not None:
                    stats["malformed_check1_pin_coordinate_inputs"] = \
                        stats.get(
                            "malformed_check1_pin_coordinate_inputs", 0) + 1
                continue
            part_id = _pin_part_id(b.get("partId"), stats)
            if part_id:
                pin_templates.setdefault(part_id, []).append((x, y))
        elif rec.type == "COMPONENT":
            # ATTR 与 COMPONENT 在文件中的先后不保证，实例化推迟到读完后
            if not b:
                # 空 body 是删除墓碑：跳过不计数（Round QW）。
                continue
            # x/y 严格有限判定先于 partId/head id 读取（Round QW，
            # 镜像 QT/QV）：畸形整条跳过并逐记录计数一次。
            x = _line_endpoint_coordinate(b.get("x"))
            y = _line_endpoint_coordinate(b.get("y"))
            if x is None or y is None:
                if stats is not None:
                    stats["malformed_check1_component_coordinate_inputs"] = \
                        stats.get(
                            "malformed_check1_component_coordinate_inputs",
                            0) + 1
                continue
            part_id = _component_part_id(b.get("partId"), stats)
            if part_id:
                head_id = _component_head_id(
                    rec.head.get("id"), stats)
                raw_components.append(
                    (current_scope, head_id, part_id, x, y, b))
        elif rec.type == "LINE":
            wire_id = _line_group(b.get("lineGroup"), stats)
            start_x = _line_endpoint_coordinate(b.get("startX"))
            start_y = _line_endpoint_coordinate(b.get("startY"))
            end_x = _line_endpoint_coordinate(b.get("endX"))
            end_y = _line_endpoint_coordinate(b.get("endY"))
            if (start_x is None or start_y is None
                    or end_x is None or end_y is None):
                if stats is not None:
                    stats["malformed_check1_line_endpoint_inputs"] = \
                        stats.get(
                            "malformed_check1_line_endpoint_inputs", 0) + 1
                continue
            if start_x == end_x and start_y == end_y:
                # 退化零长线段不构成连接（Round TJ，与 check2
                # start != end 同口径）：此前一个零长段落在引脚/
                # 标号重合点上即可同时压掉 NET_FLAG_UNATTACHED
                # 与 PIN_UNCONNECTED，把"仅坐标重合不构成连接"
                # 的核心判据绕过。排除出几何并计数披露。
                if stats is not None:
                    stats["malformed_check1_degenerate_line_inputs"] = \
                        stats.get(
                            "malformed_check1_degenerate_line_inputs",
                            0) + 1
                continue
            segments.append(_Segment(
                wire_id=wire_id,
                a=(start_x, start_y),
                b=(end_x, end_y),
                scope=current_scope,
            ))
    if stats is not None:
        # 重复 COMPONENT head id（Round TN）：同 id 两实例
        # 共用同一组 ATTR 标签（位号/网名同挂两处），此前
        # 静默——子图复用/记录复制时标签归属歧义无从归因。
        # 逐额外实例计数披露，几何判定口径不变。
        seen_head_ids: set[tuple[int, str]] = set()
        for scope, inst_id, _part_id, _x, _y, _b in raw_components:
            if not inst_id:
                continue
            if (scope, inst_id) in seen_head_ids:
                stats["duplicate_check1_component_head_id_inputs"] = \
                    stats.get(
                        "duplicate_check1_component_head_id_inputs",
                        0) + 1
            seen_head_ids.add((scope, inst_id))
        # 实例标签 ATTR 异值覆盖（Round TN）：同一实例
        # Designator/Global Net Name 两条 ATTR 异值此前
        # 后写静默胜出，位号/网名取舍无披露。只计落在
        # 真实 COMPONENT head id 上的标签键异值覆盖
        # （符号模板父 id 的同名 ATTR 是模板定义、非实例
        # 标签，不计）；同值重写不计。
        component_ids = {
            (scope, inst_id)
            for scope, inst_id, _p, _x, _y, _b in raw_components
            if inst_id}
        for scope, pid, key, old, new in attr_overwrites:
            if (scope, pid) in component_ids and key in (
                    "Designator", "Global Net Name") and old != new:
                stats["duplicate_check1_attr_inputs"] = \
                    stats.get("duplicate_check1_attr_inputs", 0) + 1
    instances: list[_Instance] = []
    for scope, inst_id, part_id, x, y, b in raw_components:
        a = attrs.get((scope, inst_id), {})
        instances.append(_Instance(
            inst_id=inst_id,
            part_id=part_id,
            x=x, y=y,
            rotation=_transform_angle(b.get("rotation", 0.0), stats),
            mirror=_transform_mirror(b.get("isMirror", False), stats),
            designator=_designator(a.get("Designator"), stats),
            net_name=_global_net_name(
                a.get("Global Net Name"), stats),
            scope=scope,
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


# ---------- KiCad .kicad_sch 直解（Round UV） ----------

def _load_kicad_sch(path: str | Path,
                    stats: dict[str, int] | None = None
                    ) -> tuple[list[_Instance], list[_Segment],
                               dict[str, list[Point]], frozenset]:
    """直解 KiCad 6/7 ``.kicad_sch`` 进 check1 语义模型。

    覆盖：``lib_symbols`` 引脚模板（子符号 ``_unit_style``
    后缀按实例 unit/convert 选）、``symbol`` 实例
    （lib_id/at/mirror/unit、Reference/Value 属性）、
    ``wire`` 折线、``label``/``global_label``/
    ``hierarchical_label``、电源符号（Reference 以
    ``#PWR``/``#FLG`` 开头或 lib_id ``power:`` 前缀，
    Value 为网名）、``no_connect`` 标记。坐标 mm；
    符号引脚坐标 Y 向上、原理图 Y 向下，变换为
    镜像（符号空间）-> Y 翻转 -> 逆时针视觉旋转
    -> 平移，逐实例预变换为绝对点存模板（实例
    原点归零，核心变换恒等）。

    不覆盖且计数披露不静默：``bus`` 段（多网总线
    不猜单网几何）计 ``kicad_sch_bus_segments``；
    层次 ``sheet`` 实例（子页引脚不在本文件）计
    ``kicad_sch_sheet_instances``。lib_symbols 缺失
    或 lib_id 对不上时实例无模板，核心按
    ``check1_instances_without_pin_template`` 计数。
    根节点非 ``kicad_sch``/括号不平衡抛 ValueError，
    cli 同畸形 .kicad_pcb 口径 rc=1。
    """
    from .kicad import _children, _first_child, \
        _parse_s_expressions, _tokenize_s_expression
    text = Path(path).read_text(encoding="utf-8")
    roots = _parse_s_expressions(_tokenize_s_expression(text))
    if not roots or not isinstance(roots[0], list) \
            or not roots[0] or roots[0][0] != "kicad_sch":
        raise ValueError(f"not a KiCad schematic: {path}")
    root = roots[0]

    def bump(key: str) -> None:
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1

    def num(value: object) -> float | None:
        return _line_endpoint_coordinate(value)

    def at_point(node: list | None) -> tuple[Point, float] | None:
        if node is None or len(node) < 3:
            return None
        x, y = num(node[1]), num(node[2])
        if x is None or y is None:
            return None
        angle = num(node[3]) if len(node) > 3 else 0.0
        return (x, y), (angle if angle is not None else 0.0)

    # lib_symbols: name -> [(unit, style, x, y)]
    lib_pins: dict[str, list[tuple[int, int, float, float]]] = {}
    for lib in _children(root, "lib_symbols"):
        for symbol in _children(lib, "symbol"):
            if len(symbol) < 2 or not isinstance(symbol[1], str):
                continue
            name = symbol[1]
            pins: list[tuple[int, int, float, float]] = []

            def collect(node: list, unit: int, style: int) -> None:
                for pin in _children(node, "pin"):
                    got = at_point(_first_child(pin, "at"))
                    if got is not None:
                        (px, py), _ang = got
                        pins.append((unit, style, px, py))
                for sub in _children(node, "symbol"):
                    sub_unit, sub_style = unit, style
                    if len(sub) >= 2 and isinstance(sub[1], str):
                        parts = sub[1].rsplit("_", 2)
                        if len(parts) == 3 and parts[1].isdigit() \
                                and parts[2].isdigit():
                            sub_unit = int(parts[1])
                            sub_style = int(parts[2])
                    collect(sub, sub_unit, sub_style)

            collect(symbol, 0, 0)
            lib_pins[name] = pins

    instances: list[_Instance] = []
    segments: list[_Segment] = []
    pin_templates: dict[str, list[Point]] = {}
    no_connect: set[Point] = set()

    def add_instance(inst_id: str, part_id: str,
                     designator: str | None,
                     net_name: str | None,
                     points: list[Point],
                     origin: Point) -> None:
        # 模板点已是绝对坐标：实例原点归零使核心
        # _transform 恒等；无模板时原点为标号点。
        key = f"{part_id}#{len(instances)}"
        if points:
            pin_templates[key] = points
            instances.append(_Instance(
                inst_id=inst_id, part_id=key, x=0.0, y=0.0,
                rotation=0.0, mirror=False,
                designator=designator, net_name=net_name,
                part_label=part_id))
        else:
            instances.append(_Instance(
                inst_id=inst_id, part_id=key,
                x=origin[0], y=origin[1],
                rotation=0.0, mirror=False,
                designator=designator, net_name=net_name,
                part_label=part_id))

    for node in root[1:]:
        if not isinstance(node, list) or not node:
            continue
        kind = node[0]
        if kind == "wire" or kind == "bus":
            # 畸形 xy 计数并断开折线（Round UW，UV
            # 交叉残留）：此前静默删点、跨畸形点
            # 直连成幻影段（连接关系伪造）。现逐
            # 畸形点计 kicad_sch_malformed_wire_
            # points，折线在该处断开不跨连。
            pts_node = _first_child(node, "pts")
            prev = None
            if pts_node is None:
                bump("kicad_sch_malformed_wire_points")
            else:
                for xy in _children(pts_node, "xy"):
                    got = at_point(xy)
                    if got is None:
                        bump("kicad_sch_malformed_wire_points")
                        prev = None
                        continue
                    point = got[0]
                    if prev is not None:
                        if kind == "bus":
                            bump("kicad_sch_bus_segments")
                        elif prev == point:
                            bump("malformed_check1_degenerate_line_inputs")
                        else:
                            segments.append(_Segment(
                                wire_id="", a=prev, b=point))
                    prev = point
        elif kind in ("label", "global_label",
                      "hierarchical_label"):
            if len(node) < 2 or not isinstance(node[1], str):
                continue
            name = node[1].strip()
            got = at_point(_first_child(node, "at"))
            if not name or got is None:
                continue
            # label inst_id 取 uuid（Round UW，UV 交
            # 叉残留）：此前恒空串，finding detail
            # component_id 无从定位标号实例。
            uuid_node = _first_child(node, "uuid")
            label_id = uuid_node[1] if uuid_node is not None \
                and len(uuid_node) >= 2 \
                and isinstance(uuid_node[1], str) else ""
            add_instance(label_id, kind, None, name, [], got[0])
        elif kind == "no_connect":
            got = at_point(_first_child(node, "at"))
            if got is not None:
                no_connect.add((round(got[0][0], 6),
                                round(got[0][1], 6)))
        elif kind == "sheet":
            bump("kicad_sch_sheet_instances")
        elif kind == "symbol":
            lib_node = _first_child(node, "lib_id")
            lib_id = lib_node[1] if lib_node is not None \
                and len(lib_node) >= 2 \
                and isinstance(lib_node[1], str) else ""
            got = at_point(_first_child(node, "at"))
            if got is None:
                continue
            (cx, cy), angle = got
            mirror_node = _first_child(node, "mirror")
            # mirror 多 token（Round UW，UV 交叉残
            # 留）：规范单 token x/y；多 token 逐个
            # 应用翻转（x y 同场等价双翻），未知
            # token 计数不猜、额外 token 计数披露。
            mirror_tokens = []
            if mirror_node is not None:
                for token in mirror_node[1:]:
                    if token in ("x", "y"):
                        mirror_tokens.append(token)
                    else:
                        bump("kicad_sch_malformed_mirror_inputs")
                if len(mirror_tokens) > 1:
                    bump("kicad_sch_malformed_mirror_inputs")
            mirror = mirror_tokens[0] if mirror_tokens else None
            unit = 1
            style = 1
            for token in ("unit", "convert", "body_style"):
                child = _first_child(node, token)
                if child is not None and len(child) >= 2:
                    # convert yes/no 映射（Round UW，
                    # UV 交叉残留）：KiCad convert
                    # yes 为备选 body style 2、no
                    # 为 1；此前 int() 失败静默按
                    # style 1 选引脚，备选符号引脚
                    # 整组错位。数字形态照旧。
                    if token != "unit" and child[1] in (
                            "yes", "no"):
                        value = 2 if child[1] == "yes" else 1
                    else:
                        try:
                            value = int(child[1])
                        except (TypeError, ValueError):
                            continue
                    if token == "unit":
                        unit = value
                    else:
                        style = value
            props: dict[str, str] = {}
            for prop in _children(node, "property"):
                if len(prop) >= 3 and isinstance(prop[1], str) \
                        and isinstance(prop[2], str):
                    # 重复 property 计数（Round UW，
                    # UV 交叉残留）：首声明胜不变，
                    # 后续同名逐条计数披露，不静默
                    # 吞掉异值位号/型号。
                    if prop[1] in props:
                        bump("kicad_sch_duplicate_properties")
                    else:
                        props[prop[1]] = prop[2]
            reference = props.get("Reference", "").strip()
            value = props.get("Value", "").strip()
            uuid_node = _first_child(node, "uuid")
            inst_id = uuid_node[1] if uuid_node is not None \
                and len(uuid_node) >= 2 \
                and isinstance(uuid_node[1], str) else reference
            rad = math.radians(angle)
            cosr, sinr = math.cos(rad), math.sin(rad)
            points = []
            for pin_unit, pin_style, px, py in \
                    lib_pins.get(lib_id, []):
                if pin_unit not in (0, unit) \
                        or pin_style not in (0, style):
                    continue
                for token in mirror_tokens:
                    if token == "x":
                        py = -py
                    else:
                        px = -px
                points.append((
                    cx + px * cosr - py * sinr,
                    cy - px * sinr - py * cosr))
            is_power = reference.startswith(("#PWR", "#FLG")) \
                or lib_id.startswith("power:")
            if is_power:
                if value:
                    add_instance(inst_id, lib_id, None, value,
                                 points, (cx, cy))
                else:
                    # 电源符号空 Value 计数（Round UW，
                    # UV 交叉残留）：网名缺失此前整
                    # 符号静默消失，导线网名无从归因。
                    bump("kicad_sch_power_without_net_name")
            elif reference and not reference.startswith("#"):
                add_instance(inst_id, lib_id, reference, None,
                             points, (cx, cy))
            elif points:
                # 无位号非电源符号（图框等）：同 LCEDA
                # 口径跳过不检，不猜位号。
                continue
    return instances, segments, pin_templates, frozenset(no_connect)


# ---------- 检查主体 ----------

def check_connectivity(path: str | Path,
                       stats: dict[str, int] | None = None
                       ) -> list[Finding]:
    if Path(path).suffix.lower() == ".kicad_sch":
        # KiCad 原理图路由（Round UV）：.kicad_sch
        # 此前落入 .esch2 记录解析，整页静默零
        # finding（只带 malformed_record_lines）。
        # 现直解 lib_symbols 引脚模板/实例/wire/
        # label 进同一判定核心；坐标 mm，near-miss
        # 容差取一格栅 1.27mm（LCEDA 画布 10 单位
        # 口径不迁移）。bus/层次 sheet 不猜几何，
        # 计数披露（见 _load_kicad_sch）。
        instances, segments, pin_templates, no_connect = \
            _load_kicad_sch(path, stats)
        return _check_model(
            instances, segments, pin_templates, stats,
            near_miss_tol=1.27, no_connect=no_connect)
    instances, segments, pin_templates = _load(path, stats)
    return _check_model(instances, segments, pin_templates, stats)


def _check_model(instances: list[_Instance],
                 segments: list[_Segment],
                 pin_templates: dict[str, list[Point]],
                 stats: dict[str, int] | None = None,
                 near_miss_tol: float = NEAR_MISS_TOL,
                 no_connect: frozenset = frozenset()
                 ) -> list[Finding]:
    findings: list[Finding] = []

    # 导线连通分量（线段两两接触即同分量）
    dsu = _DSU(len(segments))
    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            si, sj = segments[i], segments[j]
            if si.scope == sj.scope and segments_touch(
                    si.a, si.b, sj.a, sj.b):
                dsu.union(i, j)

    def attached_seg_idx(p: Point, scope: int) -> list[int]:
        return [i for i, s in enumerate(segments)
                if s.scope == scope
                and point_on_segment(p, s.a, s.b)]

    # 收集全部连接点（引脚 + 标号），供 near-miss 与悬空判定
    pin_points: list[tuple[Point, _Instance]] = []
    seen_pin_points: set[tuple[int, str, Point]] = set()
    for inst in instances:
        # 同时带 Designator 与 Global Net Name 的实例此前只当
        # 标号、引脚整组漏检（Round TJ）；现两者都检：标号点
        # 仍是原点，引脚按模板变换逐点判附着。重复引脚模板/
        # 重复实例产生的同实例同坐标点只报一次，不重复 finding。
        if not inst.designator:
            continue
        if not pin_templates.get(inst.part_id):
            # 有位号无引脚模板（Round TN）：符号模板缺失/
            # partId 对不上时引脚整组静默跳过、零 finding
            # 假绿。逐实例计数披露覆盖缺口，不猜引脚几何。
            if stats is not None:
                stats["check1_instances_without_pin_template"] = \
                    stats.get(
                        "check1_instances_without_pin_template",
                        0) + 1
            continue
        for tp in pin_templates.get(inst.part_id, []):
            point = _transform(tp[0], tp[1], inst.rotation, inst.mirror,
                               inst.x, inst.y)
            key = (inst.scope, inst.inst_id, point)
            if key in seen_pin_points:
                continue
            seen_pin_points.add(key)
            # KiCad no_connect 标记（Round UV）：引脚
            # 显式声明不连接，不报 PIN_UNCONNECTED，
            # 亦不作 near-miss/悬空附着点。LCEDA 路
            # no_connect 恒空，口径不变。
            # no_connect 容差匹配（Round UW，UV 交
            # 叉残留）：标记坐标与引脚点浮点尾差
            # （旋转变换）此前精确相等漏抑制、误
            # 报 PIN_UNCONNECTED。0.01mm 容差内
            # 抑制，格栅级偏移（1.27mm）不误伤。
            if any(abs(point[0] - nc[0]) <= 0.01
                   and abs(point[1] - nc[1]) <= 0.01
                   for nc in no_connect):
                continue
            pin_points.append((point, inst))
    # 标号连接点取引脚模板（Round TN）：此前恒取实例原点，
    # 端口/标号符号引脚不在原点（模板偏移）时导线穿引脚点
    # 假报 NET_FLAG_UNATTACHED+FLOATING_WIRE，导线只穿原点
    # 反而假绿。现纯标号实例（无位号）模板在场时逐模板点
    # 变换为连接点（实测标号模板 (0,0) 口径不变），无模板
    # 回退原点；同时带位号的器件实例模板是器件引脚而非
    # 标号引脚，标号点仍取原点（Round TJ 语义不变）。
    # 层次页端口（Round TR）：带位号的层次符号（sheet
    # symbol）引脚在导线上、原点不在导线上时此前假报
    # NET_FLAG_UNATTACHED；多引脚纯端口一脚附着另一脚
    # 未附着同样假报。现标号按实例成组判附着：候选点为
    # 原点+模板引脚点，任一附着即附着；原点附着时只取
    # 原点分量（TJ 器件引脚异网不被标号命名），原点未
    # 附着才取模板点分量。
    flag_points: list[tuple[Point, _Instance]] = []
    flag_groups: list[tuple[_Instance, list[Point]]] = []
    for inst in instances:
        if not inst.net_name:
            continue
        # 纯标号连接点只取引脚模板（TN：导线只穿原点
        # 假绿口径不变），无模板回退原点；带位号实例
        # 原点为标号点、模板引脚点为附着后备（TR）。
        template_points: list[Point] = []
        for tp in pin_templates.get(inst.part_id, []):
            point = _transform(
                tp[0], tp[1], inst.rotation, inst.mirror,
                inst.x, inst.y)
            if point not in template_points:
                template_points.append(point)
        if inst.designator:
            points = [(inst.x, inst.y)] + [
                point for point in template_points
                if point != (inst.x, inst.y)]
        else:
            points = template_points or [(inst.x, inst.y)]
        flag_groups.append((inst, points))
        flag_points.extend((point, inst) for point in points)
    # 已附着标号组的候选点不作 near-miss 目标（Round
    # TR）：层次符号引脚已附着时原点距导线端点近
    # 此前假报 WIRE_ENDPOINT_NEAR_MISS。悬空判定
    # 仍用全部候选点。
    all_points = (
        [(p, inst.scope, False) for p, inst in pin_points]
        + [(point, inst.scope, any(
            attached_seg_idx(candidate, inst.scope)
            for candidate in points))
           for inst, points in flag_groups
           for point in points])

    # 1. 网络标号附着 + 3. 同名异岛 + 异名同岛
    # 网名分组 casefold 归一（Round TL，与 check2 位号/型号
    # casefold 口径一致）：此前 GND/gnd 分落两岛零 finding，
    # 同名异岛漏报；显示名取首见原样。重复标号（同名同点）
    # 未附着此前重复 finding，现只报一次（与 TJ 引脚去重
    # 同口径）。
    roots_by_net: dict[tuple[str, int], set[int]] = {}
    display_by_net: dict[str, str] = {}
    nets_by_root: dict[int, dict[str, str]] = {}
    seen_flag_points: set[tuple[int, str, Point]] = set()
    for inst, points in flag_groups:
        name = inst.net_name or ""
        key = name.casefold()
        display_by_net.setdefault(key, name)
        # 成组附着（Round TR）：首点（带位号为原点、
        # 纯标号为首模板点）附着只取其分量；首点未
        # 附着才取其余候选点的附着分量；全未附着只
        # 报一条（报首点）。
        if inst.designator:
            idxs = attached_seg_idx(points[0], inst.scope)
            if not idxs:
                for point in points[1:]:
                    idxs.extend(
                        attached_seg_idx(point, inst.scope))
        else:
            idxs = []
            for point in points:
                idxs.extend(attached_seg_idx(point, inst.scope))
        p = points[0]
        if not idxs:
            if (inst.scope, key, p) in seen_flag_points:
                continue
            seen_flag_points.add((inst.scope, key, p))
            findings.append(Finding(
                kind="NET_FLAG_UNATTACHED",
                message=(f"网络标号 {name} 在 ({p[0]:g},{p[1]:g}) "
                         f"未落在任何导线段上——仅与引脚坐标重合不构成连接"),
                net=name, x=p[0], y=p[1],
                detail={"component_id": inst.inst_id},
            ))
        else:
            roots = {dsu.find(i) for i in idxs}
            # 同名异岛只在同页内判（Round TP）：全局网
            # 跨页按名连接，异页分量不构成异岛。
            roots_by_net.setdefault(
                (key, inst.scope), set()).update(roots)
            for root in roots:
                nets_by_root.setdefault(root, {}).setdefault(key, name)
    for (key, _scope), roots in sorted(roots_by_net.items()):
        if len(roots) >= 2:
            net = display_by_net[key]
            findings.append(Finding(
                kind="SAME_NET_DISCONNECTED_ISLANDS",
                message=(f"网络 {net} 的标号落在 {len(roots)} 个互不相连的"
                         f"导线分量上（同名异岛）"),
                net=net,
                detail={"components": sorted(roots)},
            ))
    # 异名同岛（Round TL）：VCC 与 GND 标号同落一根导线此前
    # 零 finding，原理图级短路完全漏检。$ 自动网名不参与
    # 冲突判定（与 TK 自动网名降级同口径：自动编号可与具名
    # 网并存），两侧具名异名才报。
    for root, nets in sorted(nets_by_root.items()):
        named = {k: v for k, v in nets.items() if not v.startswith("$")}
        if len(named) >= 2:
            names = sorted(named.values())
            findings.append(Finding(
                kind="DIFFERENT_NETS_SAME_ISLAND",
                message=(f"网络 {'、'.join(names)} 的标号落在同一导线"
                         f"分量上（异名同岛，疑似短路）"),
                net=names[0],
                detail={"nets": names, "component": root},
            ))

    # 2. 器件引脚附着
    for p, inst in pin_points:
        if not attached_seg_idx(p, inst.scope):
            findings.append(Finding(
                kind="PIN_UNCONNECTED",
                message=(f"器件 {inst.designator} 有引脚在 ({p[0]:g},{p[1]:g}) "
                         f"未落在任何导线段上"),
                x=p[0], y=p[1],
                detail={"designator": inst.designator,
                        "part_id": inst.part_label or inst.part_id,
                        "component_id": inst.inst_id},
            ))

    # 4. 导线端点 near-miss
    seen_endpoints: set[tuple[int, Point]] = set()
    for s in segments:
        for ep in (s.a, s.b):
            if (s.scope, ep) in seen_endpoints:
                continue
            seen_endpoints.add((s.scope, ep))
            best: tuple[float, Point] | None = None
            for p, point_scope, flag_attached in all_points:
                if point_scope != s.scope or flag_attached:
                    continue
                d = _dist(ep, p)
                if EPS < d <= near_miss_tol and not point_on_segment(p, s.a, s.b):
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
    for p, point_scope, _flag_attached in all_points:
        attached_roots.update(
            dsu.find(i) for i in attached_seg_idx(p, point_scope))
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
