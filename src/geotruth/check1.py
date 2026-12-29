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
import re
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


def _point_segment_distance(p: Point, a: Point,
                            b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx
                           + (p[1] - a[1]) * dy)
                     / length_sq))
    return math.hypot(p[0] - (a[0] + t * dx),
                      p[1] - (a[1] + t * dy))


def _kicad_virtual_real_connect(virt, real) -> bool:
    """虚拟段端点与真实段并岛判定（Round VF）。

    VE 交叉残留：此前虚拟-真实并岛用
    point_on_segment（EPS=1e-6），而引脚/标
    号附着虚拟端点用 0.01mm 容差——entry
    wire 点垂偏桩段 0.005mm 时附着成立、
    并岛不成立，check1/check2 岛口径漂移。
    现端点到真实段距离 <=0.01mm 即并岛，
    与附着口径统一；段身仍不作几何。
    """
    return (_point_segment_distance(virt[0], real[0], real[1])
            <= 0.01
            or _point_segment_distance(
                virt[1], real[0], real[1]) <= 0.01)


def _segments_bbox_disjoint(a, b, c, d, pad: float) -> bool:
    """包围盒预筛（Round VF）：扩 pad 后仍不交
    者必不连通，跳过逐对几何判定。"""
    return (max(a[0], b[0]) < min(c[0], d[0]) - pad
            or max(c[0], d[0]) < min(a[0], b[0]) - pad
            or max(a[1], b[1]) < min(c[1], d[1]) - pad
            or max(c[1], d[1]) < min(a[1], b[1]) - pad)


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


def _kicad_label_kind(name: str) -> tuple[str, str]:
    """KiCad 标号分类（Round UZ）：bus/member/net。

    ``DATA[0..7]`` 范围与 ``{SDA SCL}`` 组语法是
    多网总线（bus）；``DATA[0]`` 是成员单网
    （member）；其余单网（net）。overbar 形态
    ``~{DATA[0]}``/``~{RESET}`` 此前因含 ``{``
    被误计总线标号、单网整段丢失——现剥 ``~{}``
    后按内层分类，网名保留 overbar 原样（与无
    overbar 同名是不同网，不归一）。成员括号内
    空白归一（``DATA[ 0 ]`` -> ``DATA[0]``），
    使两端成员标号可同名匹配；括号内含逗号/
    范围者为多成员集合按 bus 计，不冒充单网。
    严格正则（UY 交叉残留）：成员须
    ``<名>[<字母数字下划线>]``、范围须
    ``<名>[<整数>..<整数>]``、组须 ``{...}``
    整串；含括号但不合严格形态者（``[0]`` 无
    名、``DATA[]``、``DATA[0]尾``、``DATA[0..]``
    等）按 bus 计披露不猜单网。本函数为
    check1/check2 公共口径（check2 import）。
    返回 (kind, canonical_name)。
    """
    text = name.strip()
    core = text
    overbar = core.startswith("~{") and core.endswith("}")
    if overbar:
        core = core[2:-1].strip()
    if re.fullmatch(r"\{[^{}]+\}", core):
        return "bus", text
    member_match = re.fullmatch(
        r"([^\s{}\[\]]+)\[\s*([A-Za-z0-9_]+)\s*\]", core)
    if member_match:
        canonical = (f"{member_match.group(1)}"
                     f"[{member_match.group(2)}]")
        if overbar:
            canonical = "~{" + canonical + "}"
        return "member", canonical
    if re.fullmatch(
            r"[^\s{}\[\]]+\[\s*-?\d+\s*\.\.\s*-?\d+\s*\]",
            core):
        return "bus", text
    if any(ch in core for ch in "{}[]"):
        return "bus", text
    if overbar:
        # overbar net 空白归一（Round VA，UZ 交
        # 叉残留）：~{ RESET } 此前网名保留内层
        # 空白、与 ~{RESET} 判异网；成员分支已
        # 归一，net 分支同口径。
        return "net", "~{" + core + "}"
    return "net", text


def _kicad_unit_style(node, bump):
    """KiCad 实例 unit/style 选择（Round VH）。

    convert yes/no 映射 body style 2/1（Round
    UW）。VH 逐声明校验计数：重复声明逐个
    计数（首合法胜）、额外 token 逐个计数、
    unit<1 或 style 不在 (1,2) 计畸形、convert
    与 body_style 异值冲突计 1（body_style 胜）。
    非法值空选裁决（Round VI，VH 交叉残
    留）：此前非法 unit/style 计数后回退默认
    (1,1) 继续选脚，畸形实例静默映射到合法
    unit/style 引脚产生假连接/假网名点。现某
    维度只有非法声明（缺值/非数字/unit<1/
    style 不在 (1,2)）且无合法声明补位时该
    维度返回 None，选脚整组为空并计选脚落
    空，不猜默认；非法后有合法声明者首合法
    胜照常选（重复计数不变）。check1/check2
    公共口径，返回 (unit|None, style|None)。
    """
    unit = style = 1
    unit_seen = False
    unit_invalid = False
    style_invalid = False
    style_seen: dict[str, int] = {}
    for token in ("unit", "convert", "body_style"):
        children = [child for child in node[1:]
                    if isinstance(child, list) and child
                    and child[0] == token]
        for index, child in enumerate(children):
            if index:
                bump("kicad_sch_malformed_unit_inputs")
            if len(child) < 2:
                bump("kicad_sch_malformed_unit_inputs")
                if token == "unit":
                    unit_invalid = True
                else:
                    style_invalid = True
                continue
            if len(child) > 2:
                for _extra in child[2:]:
                    bump("kicad_sch_malformed_unit_inputs")
            if token != "unit" and child[1] in ("yes", "no"):
                value = 2 if child[1] == "yes" else 1
            else:
                try:
                    if isinstance(child[1], bool):
                        raise ValueError
                    value = int(child[1])
                except (TypeError, ValueError):
                    bump("kicad_sch_malformed_unit_inputs")
                    if token == "unit":
                        unit_invalid = True
                    else:
                        style_invalid = True
                    continue
            if token == "unit":
                if value < 1:
                    bump("kicad_sch_malformed_unit_inputs")
                    unit_invalid = True
                    continue
                if not unit_seen:
                    unit = value
                    unit_seen = True
            else:
                if value not in (1, 2):
                    bump("kicad_sch_malformed_unit_inputs")
                    style_invalid = True
                    continue
                if token not in style_seen:
                    style_seen[token] = value
    if "convert" in style_seen and "body_style" in style_seen \
            and style_seen["convert"] != style_seen["body_style"]:
        bump("kicad_sch_malformed_unit_inputs")
    if style_seen:
        style = style_seen.get("body_style",
                               style_seen.get("convert", 1))
    if unit_invalid and not unit_seen:
        unit = None
    if style_invalid and not style_seen:
        style = None
    return unit, style


_KICAD_KNOWN_PROPERTIES = {
    "Reference", "Value", "Footprint", "Datasheet",
    "Description", "ki_keywords", "ki_fp_filters",
    "ki_locked", "ki_description"}


def _kicad_symbol_properties(node, bump):
    """KiCad symbol 实例 property 仲裁（Round VJ）。

    电源/普通符号 Reference/Value 重复畸形：
    此前 property 缺值/值非标量/名非标量/
    名带空白/名大小写异写/额外标量 token 全
    静默跳过，位号或电源网名整段消失、符号
    无声丢弃零信号；首声明空值还阻断后续合
    法同名（电源 Value "" 后 "GND" 网名丢、
    Reference "" 后 "R1" 位号丢）；旧式
    (fields (field ...)) 整段静默。现共享口
    径：畸形声明逐项计
    kicad_sch_malformed_properties（缺名/缺
    值/名值非标量/额外标量 token 逐个/名空
    白或大小写异写/fields 每 field 一项），
    名去首尾空白、已知五名大小写异写归一绑
    定（自定义名原样保留不猜），重复同名计
    kicad_sch_duplicate_properties 且首非空
    胜、首空后续非空补位，畸形重复两键可同
    计（非互斥，同 junction 口径）。最终
    Reference 声明在场但为空计畸形一项（位
    号缺失披露；Value 空为常见未填不计，电
    源空 Value 已有 power_without_net_name
    分账）。check1/check2/scan 同账（scan 经
    _load_kicad_sch 计数、放置表同 helper 取
    值不重复计）。
    """
    from .kicad import _children
    props: dict[str, str] = {}
    for fields in _children(node, "fields"):
        for _field in _children(fields, "field"):
            bump("kicad_sch_malformed_properties")
    for prop in _children(node, "property"):
        raw_name = prop[1] if len(prop) >= 2 else None
        raw_value = prop[2] if len(prop) >= 3 else None
        name = None
        if isinstance(raw_name, str):
            stripped = raw_name.strip()
            if stripped in _KICAD_KNOWN_PROPERTIES:
                name = stripped
            else:
                for known in _KICAD_KNOWN_PROPERTIES:
                    if stripped.casefold() == known.casefold():
                        name = known
                        break
                else:
                    name = stripped or None
            if name is not None and raw_name != name:
                bump("kicad_sch_malformed_properties")
        if name is None or not isinstance(raw_value, str):
            bump("kicad_sch_malformed_properties")
            if name is not None and name in props:
                bump("kicad_sch_duplicate_properties")
            continue
        for extra in prop[3:]:
            if not isinstance(extra, list):
                bump("kicad_sch_malformed_properties")
            elif not extra or str(extra[0]) not in (
                    "id", "at", "effects", "hide",
                    "show_name", "do_not_autoplace"):
                # 未知附属节点计数（Round VK）：
                # property 合法附属 id/at/effects/
                # hide（新版 property 直挂
                # (hide yes)，旧版 hide 在 effects
                # 内；VL 注释误写 KiCad 7，VM
                # 交叉残留更正），其余列表节点
                # 此前静默忽略，Footprint/Datasheet
                # 声明形态无从归因。逐个计畸形，
                # 值绑定口径不变。
                bump("kicad_sch_malformed_properties")
        if name in props:
            bump("kicad_sch_duplicate_properties")
            if not props[name].strip() and raw_value.strip():
                props[name] = raw_value
        else:
            props[name] = raw_value
    if "Reference" in props \
            and not props["Reference"].strip():
        bump("kicad_sch_malformed_properties")
    return props


def _kicad_property_fallback(props, lib_props, name):
    """实例 property 缺失/空时回退 lib 默认（VL）。

    KiCad lib_symbols 符号带 Value/Footprint/
    Datasheet/Description 模板默认，实例放置时
    通常复制；手改/旧文件实例省略或留空时此前
    整段忽略 lib 默认——电源 Value 省略则网名
    不传播（power_without_net_name + 同名异岛
    误报）、普通器件型号/封装仲裁整段跳过静
    默假绿、Description 解析入表无任何出口。
    现实例非空胜、空/缺失回退 lib 默认（去首
    尾空白）；Reference 是位号前缀模板不回退
    （回退会造重复位号），调用方不得用于
    Reference。check1/check2/scan 同口径。
    """
    value = props.get(name, "").strip()
    if value:
        return value
    return (lib_props or {}).get(name, "").strip()


# KiCad 符号标志节点默认值（Round VP）：
# (in_bom yes) (on_board yes) (exclude_from_sim
# no) (dnp no) 是 symbol 实例/lib 直挂标志，
# 不是 property。此前整段忽略：on_board no
# （不上板）器件仍报 FOOTPRINT_MISSING/封装
# 对账误报，in_bom/exclude_from_sim/dnp 无任
# 何出口，畸形值（maybe/缺值/额外 token/重
# 复冲突）全静默。现共享仲裁：合法 yes/no
# 绑定（大小写异写绑定但计数，同 property
# 名口径），畸形逐项计
# kicad_sch_malformed_symbol_flags，重复首
# 合法胜（非法首值不阻断后续合法次值绑定，
# VQ 交叉残留表述对齐）；同值重复不计、仅
# 冲突重复计数（VQ，VP 交叉残留，同位号/
# 型号冲突口径）；实例缺失回退 lib、再缺失
# 取默认。
# 披露只带非默认值（动态键，零案例不变）；
# on_board no 时 check2 封装三项对账不报
# （不上板无封装依据），引脚/焊盘对账照常
# （PCB 侧同位号在场本身即不一致信号）。
_KICAD_SYMBOL_FLAG_DEFAULTS = {
    "in_bom": True, "on_board": True,
    "exclude_from_sim": False, "dnp": False}


def _kicad_symbol_flags(node, bump):
    """symbol 标志节点仲裁（Round VP，见上）。"""
    from .kicad import _children
    flags: dict[str, bool] = {}
    for name in _KICAD_SYMBOL_FLAG_DEFAULTS:
        for flag in _children(node, name):
            raw = flag[1] if len(flag) >= 2 else None
            value = None
            if isinstance(raw, str) \
                    and raw.casefold() in ("yes", "no"):
                value = raw.casefold() == "yes"
                if raw not in ("yes", "no"):
                    bump("kicad_sch_malformed_symbol_flags")
            else:
                bump("kicad_sch_malformed_symbol_flags")
            for _extra in flag[2:]:
                bump("kicad_sch_malformed_symbol_flags")
            if name in flags:
                # 同值重复不计、仅冲突计（Round
                # VQ，VP 交叉残留）；畸形重复值已
                # 在上方逐项计数，不叠加重复计数。
                if value is not None \
                        and value != flags[name]:
                    bump(
                        "kicad_sch_malformed_symbol_flags")
            elif value is not None:
                flags[name] = value
    return flags


def _kicad_flag_fallback(inst_flags, lib_flags, name):
    """实例标志缺失回退 lib、再缺失取默认（VP）。"""
    if name in (inst_flags or {}):
        return inst_flags[name]
    if name in (lib_flags or {}):
        return lib_flags[name]
    return _KICAD_SYMBOL_FLAG_DEFAULTS[name]


def _kicad_lib_pin_alternates(pin, bump):
    """lib pin alternate 功能名（Round VM）。

    KiCad 多功能引脚在 lib pin 内声明
    ``(alternate "ADC1" input line)``，实例以
    ``(pin "1" (alternate "ADC1"))`` 选定当前
    功能。此前两处整段忽略：check2 恒报基础
    名，参照期望 ADC1 时误报 PIN_FUNCTION_
    MISMATCH，畸形 alternate 亦零信号。现解析
    合法 alternate 名（名称/电气类型/图形样式
    三 token 均为非空字符串）；缺 token、额外
    token、非标量、空名、与基础名重名或重复
    alternate 名逐项计
    kicad_sch_malformed_pin_alternates 并跳过
    该声明，不猜功能。check1/check2 同账。
    """
    from .kicad import _children, _first_child
    name_node = _first_child(pin, "name")
    base = name_node[1].strip() if name_node is not None \
        and len(name_node) >= 2 \
        and isinstance(name_node[1], str) else ""
    alternates: list[str] = []
    for alt in _children(pin, "alternate"):
        if len(alt) != 4 or not all(
                isinstance(token, str) and token.strip()
                for token in alt[1:]):
            bump("kicad_sch_malformed_pin_alternates")
            continue
        name = alt[1].strip()
        if name == base or name in alternates:
            bump("kicad_sch_malformed_pin_alternates")
            continue
        alternates.append(name)
    return tuple(alternates)


def _kicad_pin_alternate_selections(node, bump):
    """实例 pin alternate 选择（Round VM）。

    返回 {引脚号: 候选功能名序列表}。合法形
    态为 ``(pin "1" (uuid ...) (alternate
    "ADC1"))``；无 alternate 的 pin 节点是普
    通实例引脚声明本身不计数，但其内未知子
    节点/裸 token 照常逐项计数（VN，VM 交叉
    残留口径明示：未知子节点计数与有无
    alternate 无关，同图元未知子节点口径）。
    引脚号缺失/非标量/空、alternate 缺名/多
    token/非标量/空名逐项计
    kicad_sch_malformed_pin_alternates 并跳过
    该候选。同一引脚多候选按声明序保留，语
    义仲裁见 _kicad_resolve_pin_alternates：
    首个在所选 unit/style lib alternate 表内
    的候选胜（首选未知不阻断次选合法，VN
    统一表述与行为），胜者前未知候选与胜者
    后多余候选逐项计数。
    """
    from .kicad import _children
    selections: dict[str, tuple[str, ...]] = {}
    for pin in _children(node, "pin"):
        number = pin[1].strip() if len(pin) >= 2 \
            and isinstance(pin[1], str) else ""
        alternates = []
        for child in pin[2:]:
            if isinstance(child, list) and child \
                    and child[0] == "alternate":
                alternates.append(child)
            elif isinstance(child, list) and child \
                    and child[0] == "uuid":
                continue
            else:
                bump("kicad_sch_malformed_pin_alternates")
        if not alternates:
            continue
        if not number:
            bump("kicad_sch_malformed_pin_alternates")
            continue
        for extra in alternates[1:]:
            bump("kicad_sch_malformed_pin_alternates")
        alt = alternates[0]
        if len(alt) != 2 or not isinstance(alt[1], str) \
                or not alt[1].strip():
            bump("kicad_sch_malformed_pin_alternates")
            continue
        selections[number] = selections.get(
            number, ()) + (alt[1].strip(),)
    return selections


def _kicad_resolve_pin_alternates(selections,
                                  selected_alternates,
                                  bump):
    """alternate 候选语义仲裁（Round VN）。

    每引脚候选按声明序逐个试：首个在所选
    unit/style lib alternate 表内的候选胜并
    替代基础名；胜者前未知候选逐项计
    kicad_sch_malformed_pin_alternates（首选
    未知不阻断次选合法，同首畸形不阻断后续
    合法口径），胜者后多余候选逐项计数；无
    候选在表内则全计、基础名不变。返回
    {引脚号: 胜者功能名}。check1/check2 同账。
    """
    winners: dict[str, str] = {}
    for number, candidates in selections.items():
        table = selected_alternates.get(number, ())
        for index, name in enumerate(candidates):
            if name in table:
                winners[number] = name
                for _extra in candidates[index + 1:]:
                    bump(
                        "kicad_sch_malformed_pin_alternates")
                break
            bump("kicad_sch_malformed_pin_alternates")
    return winners


def _kicad_symbol_placement(node, bump):
    """KiCad symbol 实例放置声明（Round VI）。

    mirror/旋转与多 unit/style 选脚组合仲裁：
    合法形态变换口径不变（镜像符号空间 ->
    Y 翻转 -> 逆时针视觉旋转）。真洞：重复
    ``at``/``lib_id``/``mirror`` 节点只取首个
    静默（第二 mirror 的翻转整段消失、引脚
    落点与声明不符零信号）；空 ``(mirror)``
    静默；``at`` 角度畸形（bogus/nan/溢出）
    在 check1/check2 静默回退 0 度选脚落点
    全错（scan 却已计数，三路分裂）；``at``
    多余 token 静默忽略；``at`` 缺失/坐标畸
    形整符号静默消失（scan 计数、check 不
    计）。现共享本函数逐项计数：重复/畸形
    声明计 ``kicad_sch_malformed_symbol_
    declarations``（首声明胜）、空 mirror/未
    知 token/多 token 计 malformed_mirror_
    inputs、角度畸形/多余 token 计 malformed_
    symbol_angles（回退 0 不变）、坐标畸形
    计 malformed_symbol_positions 并跳过实
    例。check1/check2/scan 同账（scan 不再
    自行重复计角度/坐标）。返回 (lib_id, cx,
    cy, angle, mirror_tokens) 或 None。
    """
    def children(name):
        return [child for child in node[1:]
                if isinstance(child, list) and child
                and child[0] == name]

    lib_id = ""
    lib_nodes = children("lib_id")
    for index, lib_node in enumerate(lib_nodes):
        if index:
            bump("kicad_sch_malformed_symbol_declarations")
            continue
        if len(lib_node) >= 2 and isinstance(
                lib_node[1], str):
            lib_id = lib_node[1]
            for _extra in lib_node[2:]:
                bump(
                    "kicad_sch_malformed_symbol_declarations")
        else:
            bump("kicad_sch_malformed_symbol_declarations")
    at_nodes = children("at")
    for _extra_node in at_nodes[1:]:
        bump("kicad_sch_malformed_symbol_declarations")
    at_node = at_nodes[0] if at_nodes else None
    if at_node is None or len(at_node) < 3:
        bump("kicad_sch_malformed_symbol_positions")
        return None
    cx = _line_endpoint_coordinate(at_node[1])
    cy = _line_endpoint_coordinate(at_node[2])
    if cx is None or cy is None:
        bump("kicad_sch_malformed_symbol_positions")
        return None
    angle = 0.0
    if len(at_node) > 3:
        parsed = _line_endpoint_coordinate(at_node[3])
        if parsed is None:
            bump("kicad_sch_malformed_symbol_angles")
        else:
            angle = parsed
        for _extra in at_node[4:]:
            bump("kicad_sch_malformed_symbol_angles")
    mirror_tokens = []
    mirror_nodes = children("mirror")
    for _extra_node in mirror_nodes[1:]:
        bump("kicad_sch_malformed_symbol_declarations")
    if mirror_nodes:
        mirror_node = mirror_nodes[0]
        if len(mirror_node) < 2:
            bump("kicad_sch_malformed_mirror_inputs")
        for token in mirror_node[1:]:
            if token in ("x", "y"):
                mirror_tokens.append(token)
            else:
                bump("kicad_sch_malformed_mirror_inputs")
        if len(mirror_tokens) > 1:
            bump("kicad_sch_malformed_mirror_inputs")
    return lib_id, cx, cy, angle, mirror_tokens


def _segments_connect(a: Point, b: Point, c: Point, d: Point,
                      junction_points=None) -> bool:
    """线段连通判定（Round VA）。

    ``junction_points is None``（LCEDA 路，无
    junction 记录可区分）维持 segments_touch
    接触口径。KiCad 路传 junction 点集：内部
    交叉（四端点皆不在对方段上）只有交叉点
    落 junction 才连通——此前 KiCad 交叉无连
    接点亦判同岛，异名交叉误报 DIFFERENT_
    NETS_SAME_ISLAND、同名交叉假连通掩盖异
    岛。端点落对方段（T 形/共线）恒连通。
    """
    if not segments_touch(a, b, c, d):
        return False
    if junction_points is None:
        return True
    if point_on_segment(a, c, d) \
            or point_on_segment(b, c, d) \
            or point_on_segment(c, a, b) \
            or point_on_segment(d, a, b):
        return True
    # 严格内部交叉：求交叉点须有 junction。
    denom = (b[0] - a[0]) * (d[1] - c[1]) \
        - (b[1] - a[1]) * (d[0] - c[0])
    if denom == 0:
        return True
    t = ((c[0] - a[0]) * (d[1] - c[1])
         - (c[1] - a[1]) * (d[0] - c[0])) / denom
    cross_point = (a[0] + t * (b[0] - a[0]),
                   a[1] + t * (b[1] - a[1]))
    return any(abs(cross_point[0] - jp[0]) <= 0.01
               and abs(cross_point[1] - jp[1]) <= 0.01
               for jp in junction_points)


def _kicad_bus_virtual_segments(
        wire_segments: list[tuple[Point, Point]],
        bus_segments: list[tuple[Point, Point]],
        bus_entries: list[tuple[Point, Point]],
        label_points: list[tuple[Point, str]],
        junction_points=None,
        bus_direct_label_points=(),
        stats=None
        ) -> list[tuple[Point, Point]]:
    """同名标号经 bus_entry+bus 的虚拟连接（UZ）。

    合成证明：两 wire 桩各带成员标号 ``DATA[0]``、
    经 bus_entry 接同一 bus，此前 bus 段不入几何、
    两桩判同名异岛（SAME_NET_DISCONNECTED_
    ISLANDS 假报）。bus 是多网集合不能整段作导
    体（异成员 DATA[0]/DATA[1] 同 bus 会误判短
    路），故只在同 bus 连通分量上、两 bus_entry
    的 wire 侧分量带同名标号时，于两 entry 的
    wire 点间加虚拟段；一侧无标号时成员身份不
    明，不猜连接。bus_entry 的 bus 点不落任何
    bus 段者不参与（畸形计数在调用方）。
    wire 侧直连标号（Round VA）：全局/成员标
    号恰落 entry 的 wire 点、无 wire 桩时，此
    前标号不属任何 wire 分量、虚拟连接不建；
    现标号名直接归该 entry 参与同名配对。交
    叉连通按 junction 口径（_segments_connect）。
    bus 侧直连标号（Round VB）：成员/全局标
    号恰落 entry 的 bus 点时，此前只计 bus_
    labels、该 entry 成员身份不明不传播（对
    侧桩同名亦不连、引脚网名 None）；现与
    wire 侧直连同口径归该 entry 配对。标号
    落 bus 段中段（非 entry bus 点）仍只计
    bus_labels 不传播——那是给整条 bus 命名，
    不标识单个 entry 的成员。bus 类标号
    （范围/组）不入直连集（调用方过滤）。
    双侧直连冲突（Round VC）：同一 entry 的
    wire 侧名集（桩标号+wire 直连）与 bus 侧
    直连名合计出现两个以上不同网名时，此前
    名集取并集参与配对——bus 侧异名被静默
    吞（wire/对侧同名时零信号），且一 entry
    可同时匹配两个成员、桥接异成员。现逐冲
    突 entry 计 ``kicad_sch_bus_entry_label_
    conflicts`` 并整 entry 不参与虚拟配对
    （成员身份不明不猜，同 check2 标号冲突
    口径）；sheet pin bus 侧直连同账（VB 已
    入直连集，本轮冲突口径一并覆盖）。
    同 wire 分量多 entry 仲裁（Round VD）：
    同一 wire 分量带两个异名标号、其上挂多
    个 entry 时，此前逐 entry 重复计冲突
    （一分量两 entry 计 2、两分量四 entry
    计 4），披露数随 entry 数膨胀而非冲突
    分量数。现按 (wire 分量集, 名集) 去重
    计数：同分量同名集只计 1，同分量异直
    连名（名集不同）逐个计，无 wire 分量
    的直连冲突逐 entry 计；不配对口径不变。
    sheet pin wire 侧直连冲突同账（pin 名
    入 label_points 与标号同路，VD pin）。
    单侧多异名口径明示（Round VD，VC 交叉
    残留）：冲突判定看 entry 名集总量，wire
    侧单侧两异名（无 bus 侧直连）同计冲突
    不配对——成员身份同样不明，不因异名同
    侧而放行。孤立 entry 限定（同残留）：
    bus 点不落任何 bus 分量（bus_roots 空）
    的 entry 本就不参与配对，其名集冲突不
    计 kicad_sch_bus_entry_label_conflicts
    （畸形 entry 计数在调用方），避免孤立
    entry 污染冲突披露。
    同 bus 分量多 entry 仲裁（Round VE）：
    sheet pin 双侧直连同标号口径（wire 侧
    入 label_points、bus 侧入直连集，同名
    传播、异名冲突计 1 不配对，pin 锁定）；
    同 bus 上三 entry 成员 DATA[0]/DATA[1]/
    DATA[0] 时此前外侧两同名 entry 的虚拟
    段为直线几何段、恰穿过中间 entry 的
    wire 点与桩端，把异成员 DATA[1] 并入
    同岛（check1 误报异名同岛、check2 三
    桩网名全 None）。虚拟段现只按端点并
    岛（check1/check2 调用方口径：端点落
    真实段才 union、段身不作几何、引脚/
    标号只认端点附着），中间异成员不被
    穿线合并。重复同一 entry 声明的直连
    冲突按 (wire 点, bus 点, 名集) 去重计
    1（异点直连冲突逐 entry 计不变），重
    复虚拟对去重。
    """
    if not bus_segments or not bus_entries \
            or not (label_points
                    or bus_direct_label_points):
        return []

    def component_roots(segments):
        parent = list(range(len(segments)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i, (a, b) in enumerate(segments):
            for j in range(i + 1, len(segments)):
                c, d = segments[j]
                if _segments_connect(
                        a, b, c, d, junction_points):
                    ri, rj = find(i), find(j)
                    if ri != rj:
                        parent[rj] = ri
        def roots_at(point, tol=0.0):
            # entry 端点分量归属容差（Round VF，
            # VE 交叉残留）：wire 点垂偏桩段
            # 0.005mm 时此前 wire_roots 空、
            # entry 整条不参与虚拟配对，与
            # 0.01mm 附着口径漂移。entry 端点
            # 按距段 <=0.01mm 归分量，标号归
            # 分量仍精确落段不变。
            return {
                find(i)
                for i, (a, b) in enumerate(segments)
                if point_on_segment(point, a, b)
                or (tol and _point_segment_distance(
                    point, a, b) <= tol)}
        return roots_at

    wire_roots_of = component_roots(wire_segments)
    bus_roots_of = component_roots(bus_segments)

    def roots_of(segments, point, tol=0.0):
        return (wire_roots_of(point, tol)
                if segments is wire_segments
                else bus_roots_of(point, tol))

    # wire 分量 -> 标号名集；entry -> (wire 分量集,
    # bus 分量集)。
    names_by_wire_root: dict[int, set[str]] = {}
    for point, name in label_points:
        for root in roots_of(wire_segments, point):
            names_by_wire_root.setdefault(
                root, set()).add(name.casefold())
    entries = []
    seen_conflicts: set = set()
    seen_direct_conflicts: list = []
    for wire_point, bus_point in bus_entries:
        wire_roots = roots_of(wire_segments, wire_point,
                              tol=0.01)
        bus_roots = roots_of(bus_segments, bus_point,
                             tol=0.01)
        # 直连标号名（Round VA）：标号点与 entry
        # wire 点重合（0.01mm 容差同 no_connect
        # 口径）即归该 entry，无 wire 桩亦参与。
        direct_names = {
            name.casefold() for point, name in label_points
            if abs(point[0] - wire_point[0]) <= 0.01
            and abs(point[1] - wire_point[1]) <= 0.01}
        # bus 侧直连（Round VB）：标号恰落 bus
        # 点同归该 entry（容差同 wire 侧）。
        direct_names |= {
            name.casefold()
            for point, name in bus_direct_label_points
            if abs(point[0] - bus_point[0]) <= 0.01
            and abs(point[1] - bus_point[1]) <= 0.01}
        # 双侧冲突（Round VC）：wire 侧名集与
        # bus 侧直连名合计异名 >1 时成员身份不
        # 明，计数披露且整 entry 不配对（此前并
        # 集配对静默吞 bus 侧异名、可桥接两成
        # 员）。同名双侧直连不冲突照常配对。
        entry_names = set(direct_names)
        for root in wire_roots:
            entry_names |= names_by_wire_root.get(
                root, set())
        if len(entry_names) > 1:
            # 孤立 entry 不计冲突（Round VD，VC
            # 交叉残留）：bus_roots 空本就不配
            # 对，名集冲突不入披露。同分量去重
            # （Round VD，见 docstring）：同
            # wire 分量集同名集的冲突只计 1。
            if not bus_roots:
                continue
            # 无 wire 分量直连冲突去重（Round
            # VE）：重复同一 entry 声明此前逐
            # 条重复计数；按两端点+名集去重，
            # 异点直连冲突逐 entry 计不变。去
            # 重键容差归一（Round VF，VE 交叉
            # 残留）：重复 entry 端点偏 0.005mm
            # 时精确键不重合重复计数，现两端
            # 点各在 0.01mm 容差内且名集相同
            # 即同一冲突（不用 round 量化，避
            # 舍入界分裂）。欧氏距离（Round
            # VG，VF 交叉残留）：此前逐轴切比
            # 雪夫盒判定，对角偏移 (0.008,0.008)
            # 欧氏 0.0113mm 误判同一冲突漏计，
            # 与附着/并岛欧氏
            # 0.01mm 口径不一致；现 hypot。
            if wire_roots:
                conflict_key = (frozenset(wire_roots),
                                frozenset(entry_names))
                duplicate = conflict_key in seen_conflicts
                if not duplicate:
                    seen_conflicts.add(conflict_key)
            else:
                duplicate = any(
                    names == frozenset(entry_names)
                    and math.hypot(
                        wp[0] - wire_point[0],
                        wp[1] - wire_point[1]) <= 0.01
                    and math.hypot(
                        bp[0] - bus_point[0],
                        bp[1] - bus_point[1]) <= 0.01
                    for wp, bp, names in seen_direct_conflicts)
                if not duplicate:
                    seen_direct_conflicts.append(
                        (wire_point, bus_point,
                         frozenset(entry_names)))
            if not duplicate and stats is not None:
                key = "kicad_sch_bus_entry_label_conflicts"
                stats[key] = stats.get(key, 0) + 1
            continue
        if bus_roots and (wire_roots or direct_names):
            entries.append((wire_point, wire_roots,
                            bus_roots, direct_names))
    virtual: list[tuple[Point, Point]] = []
    for i, (point_i, wire_i, bus_i, direct_i) \
            in enumerate(entries):
        names_i = set(direct_i)
        for root in wire_i:
            names_i |= names_by_wire_root.get(root, set())
        if not names_i:
            continue
        for point_j, wire_j, bus_j, direct_j \
                in entries[i + 1:]:
            if not (bus_i & bus_j) or (wire_i & wire_j):
                continue
            names_j = set(direct_j)
            for root in wire_j:
                names_j |= names_by_wire_root.get(
                    root, set())
            if names_i & names_j:
                virtual.append((point_i, point_j))
    # 重复 entry 声明产生的重复虚拟对去重
    # （Round VE），并岛口径不变。无序去重
    # （Round VF，VE 交叉残留）：entry 声明
    # 序交错时同一对以 (a,b)/(b,a) 两序出
    # 现此前各留一条，现按无序端点对去重、
    # 保留首序。容差去重+自环跳过（Round
    # VG，VF 交叉残留）：重复 entry 端点偏
    # 0.005mm 时精确键不重合、同一虚拟连接
    # 留两条；两 entry 同 wire 点的自环虚拟
    # 段此前保留、后续自比较。现端点欧氏
    # 0.01mm 内（任一序）即同一对，自环
    # （两端容差内重合）跳过。非传递/顺序
    # 依赖披露（Round VH，VG 交叉残留）：容
    # 差"近"关系非传递，链式偏移（0/0.008/
    # 0.016mm）下贪心首胜保留的虚拟对集合与
    # 条数随 entry 声明序而异（pin 锁定）；
    # 并岛判定只认保留段端
    # 点，容差边缘的附着结果可随声明序一格
    # 漂移，不作传递闭包归一（避免链式并岛
    # 把 0.016mm 外的点误并）。
    def _near(p, q):
        return math.hypot(p[0] - q[0],
                          p[1] - q[1]) <= 0.01

    unique_virtual = []
    for a, b in virtual:
        if _near(a, b):
            continue
        if any((_near(a, c) and _near(b, d))
               or (_near(a, d) and _near(b, c))
               for c, d in unique_virtual):
            continue
        unique_virtual.append((a, b))
    return unique_virtual


def _kicad_bus_prescan(root, at_point):
    """bus/wire 几何 + entry 两端点预扫（Round VE）。

    此前 check1/check2 各抄一份预扫（UZ bus
    几何 + VD entry 端点），口径靠人工同步、
    易漂移。现抽共享辅助：返回 (bus_geometry,
    wire_geometry, entry_wire_pts, entry_bus_
    pts)，计数仍在各自主循环。合法 entry =
    at/size 可解析、size 非零、bus 点落 bus
    段（与主循环畸形判定同口径）；直连标号
    恰落 entry wire 点且 bus 穿过该点时按
    wire 侧直连、兼落 bus 点同时入 bus 侧
    候选（VD 口径，调用方判定）。
    """
    from .kicad import _children, _first_child
    bus_geometry: list[tuple[Point, Point]] = []
    wire_geometry: list[tuple[Point, Point]] = []
    for node in root[1:]:
        if not isinstance(node, list) or not node \
                or node[0] not in ("wire", "bus"):
            continue
        pts_node = _first_child(node, "pts")
        if pts_node is None:
            continue
        prev = None
        for xy in _children(pts_node, "xy"):
            got = at_point(xy)
            if got is None:
                prev = None
                continue
            if prev is not None and prev != got[0]:
                target = bus_geometry \
                    if node[0] == "bus" else wire_geometry
                target.append((prev, got[0]))
            prev = got[0]
    entry_wire_pts: list[Point] = []
    entry_bus_pts: list[Point] = []
    for node in root[1:]:
        if not isinstance(node, list) or not node \
                or node[0] != "bus_entry":
            continue
        entry_at = at_point(_first_child(node, "at"))
        size_node = _first_child(node, "size")
        size = at_point(size_node) \
            if size_node is not None else None
        if entry_at is None or size is None \
                or size[0] == (0.0, 0.0):
            continue
        bus_pt = (entry_at[0][0] + size[0][0],
                  entry_at[0][1] + size[0][1])
        if any(point_on_segment(bus_pt, a, b)
               for a, b in bus_geometry):
            entry_wire_pts.append(entry_at[0])
            entry_bus_pts.append(bus_pt)
    return (bus_geometry, wire_geometry,
            entry_wire_pts, entry_bus_pts)


def _kicad_on_bus_not_wire(point, bus_geometry,
                           wire_geometry) -> bool:
    """标号落 bus 段且不落 wire 段（Round VE 共享）。"""
    return any(point_on_segment(point, a, b)
               for a, b in bus_geometry) and not any(
                   point_on_segment(point, a, b)
                   for a, b in wire_geometry)


def _kicad_at_entry_point(point, points) -> bool:
    """点恰落 entry 端点集（0.01mm 容差，Round VE 共享）。"""
    return any(abs(point[0] - p[0]) <= 0.01
               and abs(point[1] - p[1]) <= 0.01
               for p in points)


def _kicad_net_point_route(point, label_kind, bus_geometry,
                           wire_geometry, entry_wire_pts,
                           entry_bus_pts) -> str:
    """网名点路由（Round VF，check1/check2 共享）。

    返回 wire/bus/both：恰落 entry wire 点者按
    wire 侧直连（bus 穿点不 divert，兼落 bus
    点时 both）；bus 类名或落 bus 不落 wire
    者只作 bus 侧候选；其余按 wire 侧网名点。
    标号/sheet pin 既有分支同口径，电源符号
    网名点此前 check1 不入 label_points、
    check2 无条件入 net_points——电源落桩/
    entry 端点时 check1 虚拟连接不建误报同
    名异岛、check2 却正确传播，电源落 bus
    端点时两边又都不配对。现电源点同标号
    路由，两边同账。
    """
    if label_kind != "bus" and _kicad_at_entry_point(
            point, entry_wire_pts):
        if _kicad_at_entry_point(point, entry_bus_pts):
            return "both"
        return "wire"
    if label_kind == "bus" or _kicad_on_bus_not_wire(
            point, bus_geometry, wire_geometry):
        return "bus"
    return "wire"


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
    # bus 虚拟段（Round VE）：只按端点并岛，
    # 段身不作几何（直线穿中间 entry 桩曾把
    # 异成员并岛，见 _kicad_bus_virtual_
    # segments docstring）。
    virtual: bool = False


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
    层次 ``sheet`` 实例计
    ``kicad_sch_sheet_instances``，其 ``pin`` 子节点
    （层次端口，Round UY）按标号点入判定——此前
    整 sheet 只计数、pin 网名不传播且未连不报；
    总线标号（``DATA[0..7]``/``{A B}`` 组语法，
    Round UY）计 ``kicad_sch_bus_labels`` 不冒充
    单网传播（此前落 wire 时整串当网名、落 bus
    时误报 NET_FLAG_UNATTACHED），成员标号
    ``DATA[0]`` 仍按单网。成员/单网标号落 bus
    段（不落 wire）同计 bus_labels 不误报未连
    （Round UZ）；overbar ``~{DATA[0]}`` 按成员
    单网（此前误计总线）。``bus_entry`` 计
    ``kicad_sch_bus_entries``，畸形（无 at/size、
    零尺寸、bus 点不落 bus 段）计
    ``kicad_sch_malformed_bus_entries``；两桩同
    名标号经同一 bus 连通分量以虚拟段相连（异
    成员不连、一侧无标号不猜，Round UZ）。
    ``junction`` 连接点（Round VA）计
    ``kicad_sch_junctions``，内部交叉无
    junction 不连通（此前交叉一律同岛）；畸形
    （无 at/坐标畸形/不落 wire·bus 段）计
    ``kicad_sch_malformed_junctions``。entry
    wire 点直连引脚/标号（无 wire 桩）按附着
    判、直连标号名参与虚拟配对（Round VA）。
    lib_symbols 缺失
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

    # lib_symbols: name -> [(unit, style, x, y,
    # number, alternates)]（VM alternate 校验）
    lib_pins: dict[str, list[tuple]] = {}
    # 空 lib 与选脚落空分开计数（Round VI，VH
    # 交叉残留）：lib 符号无任何 pin 节点（合
    # 法空符号）与有 pin 但 unit/style 组合选
    # 空此前同计 without_selected_pins，语义
    # 混同。逐 lib 记 pin 节点数分账。
    lib_pin_nodes: dict[str, int] = {}
    # lib 模板 property 默认（Round VL）：此前只
    # 收集引脚，lib Value/Footprint/Datasheet/
    # Description 整段忽略且畸形/重复无信号。
    # 同实例仲裁口径解析（首声明胜），供实例
    # 空/缺失回退；重复 lib 首胜不重复计。
    lib_properties: dict[str, dict[str, str]] = {}
    # lib 标志默认（Round VP）：同 lib_properties
    # 首声明胜，实例标志缺失时回退。
    lib_flags: dict[str, dict[str, bool]] = {}
    for lib in _children(root, "lib_symbols"):
        for symbol in _children(lib, "symbol"):
            if len(symbol) < 2 or not isinstance(symbol[1], str):
                continue
            name = symbol[1]
            if name in lib_pins:
                # 重复 lib 符号（Round VH）：此前后
                # 声明静默覆盖先声明、引脚整组换
                # 位零信号。现首声明胜、重复逐个
                # 计数（同 property 口径）。
                bump("kicad_sch_duplicate_lib_symbols")
                continue
            pins: list[tuple] = []

            def collect(node: list, unit: int, style: int) -> None:
                for pin in _children(node, "pin"):
                    lib_pin_nodes[name] = \
                        lib_pin_nodes.get(name, 0) + 1
                    alternates = _kicad_lib_pin_alternates(
                        pin, bump)
                    number_node = _first_child(pin, "number")
                    number = number_node[1].strip() \
                        if number_node is not None \
                        and len(number_node) >= 2 \
                        and isinstance(number_node[1], str) \
                        else ""
                    got = at_point(_first_child(pin, "at"))
                    if got is None:
                        # 畸形 lib pin（Round VH）：此
                        # 前 at 畸形/缺失引脚静默丢
                        # 弃，选脚落空时电源还回退
                        # 原点冒充网名点。逐个计数。
                        bump("kicad_sch_malformed_lib_pins")
                    else:
                        (px, py), _ang = got
                        pins.append((unit, style, px, py,
                                     number, alternates))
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
            lib_properties[name] = \
                _kicad_symbol_properties(symbol, bump)
            lib_flags[name] = \
                _kicad_symbol_flags(symbol, bump)

    instances: list[_Instance] = []
    segments: list[_Segment] = []
    pin_templates: dict[str, list[Point]] = {}
    no_connect: set[Point] = set()
    # bus 几何 + entry 端点预扫（Round UZ/VD，
    # VE 抽共享辅助 _kicad_bus_prescan 与
    # check2 同账防漂移）：标号落 bus/wire 判
    # 定与虚拟连接须与节点序无关，计数仍在
    # 主循环。
    (bus_geometry, wire_geometry,
     entry_wire_pts, entry_bus_pts) = \
        _kicad_bus_prescan(root, at_point)
    bus_entries: list[tuple[Point, Point]] = []
    label_points: list[tuple[Point, str]] = []
    # bus 侧直连标号（Round VB）：成员/单网
    # 标号落 bus 段者收集，恰落 entry bus 点
    # 时归该 entry 配对（中段落点不匹配）。
    bus_direct_label_points: list[tuple[Point, str]] = []
    junction_points: list[Point] = []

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
                    # xy 多余 token 计数（Round UX，
                    # UW 交叉残留）：(xy x y extra)
                    # 此前静默忽略多余 token。逐多
                    # 余 token 计 malformed wire
                    # points，点几何照常（不猜 token
                    # 语义、不跨点伪造连接）。
                    if len(xy) > 3:
                        for _extra in xy[3:]:
                            bump(
                                "kicad_sch_malformed_wire_points")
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
            label_kind, name = _kicad_label_kind(name)
            if label_kind != "bus" and _kicad_at_entry_point(
                    got[0], entry_wire_pts):
                # wire 点直连（Round VD）：bus 穿
                # 过 wire 点亦按 wire 侧直连，不
                # divert 丢名；兼落 bus 点时同入
                # bus 侧候选并计 bus_labels。
                if _kicad_at_entry_point(got[0], entry_bus_pts):
                    bump("kicad_sch_bus_labels")
                    bus_direct_label_points.append(
                        (got[0], name))
            elif label_kind == "bus" \
                    or _kicad_on_bus_not_wire(
                        got[0], bus_geometry,
                        wire_geometry):
                # 总线标号（Round UY）：范围/组语法
                # 是多网集合不猜单网，计数披露不入
                # 判定（同 bus 段口径）。成员/单网
                # 标号落 bus 段不落 wire（Round
                # UZ）同计：此前按标号实例入判定
                # 误报 NET_FLAG_UNATTACHED。
                bump("kicad_sch_bus_labels")
                if label_kind != "bus":
                    # bus 侧直连候选（Round VB）：
                    # 恰落 entry bus 点才配对。
                    bus_direct_label_points.append(
                        (got[0], name))
                continue
            label_points.append((got[0], name))
            # label inst_id 取 uuid（Round UW，UV 交
            # 叉残留）：此前恒空串，finding detail
            # component_id 无从定位标号实例。
            uuid_node = _first_child(node, "uuid")
            label_id = uuid_node[1] if uuid_node is not None \
                and len(uuid_node) >= 2 \
                and isinstance(uuid_node[1], str) else ""
            add_instance(label_id, kind, None, name, [], got[0])
        elif kind == "junction":
            bump("kicad_sch_junctions")
            got = at_point(_first_child(node, "at"))
            if got is None or not (
                    any(point_on_segment(got[0], a, b)
                        for a, b in wire_geometry)
                    or any(point_on_segment(got[0], a, b)
                           for a, b in bus_geometry)):
                bump("kicad_sch_malformed_junctions")
            else:
                junction_points.append(got[0])
        elif kind == "no_connect":
            got = at_point(_first_child(node, "at"))
            if got is not None:
                no_connect.add((round(got[0][0], 6),
                                round(got[0][1], 6)))
        elif kind == "bus_entry":
            bump("kicad_sch_bus_entries")
            # bus_entry 几何（Round UZ）：at 为 wire
            # 侧点、at+size 为 bus 侧点。畸形（无
            # at/size、坐标畸形、零尺寸、bus 点不
            # 落 bus 段）逐个计数不参与虚拟连接，
            # 此前整段只计数、几何全丢。
            entry_at = at_point(_first_child(node, "at"))
            size_node = _first_child(node, "size")
            size = at_point(size_node) \
                if size_node is not None else None
            if entry_at is None or size is None \
                    or size[0] == (0.0, 0.0):
                bump("kicad_sch_malformed_bus_entries")
            else:
                wire_point = entry_at[0]
                bus_point = (wire_point[0] + size[0][0],
                             wire_point[1] + size[0][1])
                if not any(point_on_segment(bus_point, a, b)
                           for a, b in bus_geometry):
                    bump("kicad_sch_malformed_bus_entries")
                else:
                    bus_entries.append((wire_point, bus_point))
        elif kind == "sheet":
            bump("kicad_sch_sheet_instances")
            # 层次 sheet pin（Round UY）：pin 名/at
            # 是本页侧端口连接点，按标号实例入判
            # 定（网名沿 wire 传播、未落 wire 报
            # NET_FLAG_UNATTACHED）；总线 pin 同总
            # 线标号口径计数不猜单网；畸形 pin
            # （无名/无 at）逐个计数不静默。
            for pin in _children(node, "pin"):
                pin_name = pin[1].strip() \
                    if len(pin) >= 2 \
                    and isinstance(pin[1], str) else ""
                got = at_point(_first_child(pin, "at"))
                if not pin_name or got is None:
                    bump("kicad_sch_malformed_sheet_pins")
                    continue
                pin_kind, pin_name = _kicad_label_kind(
                    pin_name)
                if pin_kind != "bus" and _kicad_at_entry_point(
                        got[0], entry_wire_pts):
                    # sheet pin wire 点直连（Round
                    # VD，同标号口径）：bus 穿过
                    # wire 点不 divert 丢名。
                    if _kicad_at_entry_point(
                            got[0], entry_bus_pts):
                        bump("kicad_sch_bus_labels")
                        bus_direct_label_points.append(
                            (got[0], pin_name))
                elif pin_kind == "bus" \
                        or _kicad_on_bus_not_wire(
                        got[0], bus_geometry,
                        wire_geometry):
                    bump("kicad_sch_bus_labels")
                    if pin_kind != "bus":
                        bus_direct_label_points.append(
                            (got[0], pin_name))
                    continue
                label_points.append((got[0], pin_name))
                uuid_node = _first_child(pin, "uuid")
                pin_id = uuid_node[1] \
                    if uuid_node is not None \
                    and len(uuid_node) >= 2 \
                    and isinstance(uuid_node[1], str) else ""
                add_instance(pin_id, "sheet_pin", None,
                             pin_name, [], got[0])
        elif kind == "symbol":
            # 放置声明共享口径（Round VI）：重复
            # at/lib_id/mirror、空 mirror、角度畸
            # 形/多余 token、坐标畸形逐项计数，
            # 见 _kicad_symbol_placement。
            placement = _kicad_symbol_placement(node, bump)
            if placement is None:
                continue
            lib_id, cx, cy, angle, mirror_tokens = placement
            unit, style = _kicad_unit_style(node, bump)
            if lib_id not in lib_pins:
                # lib_id 未注册回退披露（VM，VL 交叉
                # 残留）：实例引用 lib_symbols 未声明
                # 的符号时此前原点回退/无引脚静默，
                # 与空 lib/选脚落空无从区分。逐实例
                # 计 kicad_sch_unregistered_lib_ids，
                # 回退几何口径不变。空/缺失 lib_id
                # 同计（VN，VM 交叉残留：此前
                # lib_id 为空时守卫短路、回退零信
                # 号，与未注册无从区分）。
                bump("kicad_sch_unregistered_lib_ids")
            selections = _kicad_pin_alternate_selections(
                node, bump)
            # property 重复畸形仲裁共享口径
            # （Round VJ）：见
            # _kicad_symbol_properties。
            props = _kicad_symbol_properties(node, bump)
            # 标志畸形计数同账（Round VP）：check1
            # 连通判定不因标志改变（on_board no
            # 电源/器件网名照常传播），只计数披露
            # 与 check2/scan 同键。返回值显式丢弃
            # （VQ，VP 交叉残留）。
            _ = _kicad_symbol_flags(node, bump)
            reference = props.get("Reference", "").strip()
            # Value 回退 lib 默认（Round VL）：电源
            # 实例省略 Value 时 lib Value 即网名，
            # 此前不传播误报异岛。
            value = _kicad_property_fallback(
                props, lib_properties.get(lib_id), "Value")
            uuid_node = _first_child(node, "uuid")
            inst_id = uuid_node[1] if uuid_node is not None \
                and len(uuid_node) >= 2 \
                and isinstance(uuid_node[1], str) else reference
            rad = math.radians(angle)
            cosr, sinr = math.cos(rad), math.sin(rad)
            points = []
            selected_alternates: dict[str, tuple] = {}
            for pin_unit, pin_style, px, py, \
                    pin_number, pin_alternates in \
                    lib_pins.get(lib_id, []):
                if unit is None or style is None \
                        or pin_unit not in (0, unit) \
                        or pin_style not in (0, style):
                    continue
                if pin_number:
                    selected_alternates[pin_number] = \
                        selected_alternates.get(
                            pin_number, ()) + pin_alternates
                for token in mirror_tokens:
                    if token == "x":
                        py = -py
                    else:
                        px = -px
                points.append((
                    cx + px * cosr - py * sinr,
                    cy - px * sinr - py * cosr))
            _kicad_resolve_pin_alternates(
                selections, selected_alternates, bump)
            if lib_id in lib_pins and not points:
                # 选脚落空（Round VH）/空 lib 分账
                # （Round VI，VH 交叉残留）：lib 无
                # pin 节点计 empty_lib_symbols，有
                # pin 但组合选空/引脚全畸形/非法
                # unit/style 空选计 without_
                # selected_pins；两者均不回退原
                # 点（普通符号同电源口径，此前普
                # 通符号原点冒充引脚假附着）。
                # lib 缺失时原点回退口径不变。
                if lib_pin_nodes.get(lib_id, 0) == 0:
                    bump("kicad_sch_empty_lib_symbols")
                else:
                    bump(
                        "kicad_sch_symbol_without_selected_pins")
            is_power = reference.startswith(("#PWR", "#FLG")) \
                or lib_id.startswith("power:")
            if is_power:
                if value:
                    # 电源网名点同标号路由（Round
                    # VF）：落桩/entry wire 点入
                    # label_points 参与虚拟配对
                    # （此前只作实例网名、check1
                    # 虚拟连接不建误报同名异岛，
                    # check2 却已传播）；落 bus
                    # 端点/段者计 bus_labels 入
                    # bus 侧直连候选、不作实例
                    # （同 bus 侧标号口径，不报
                    # NET_FLAG_UNATTACHED）。
                    power_kind, power_name = \
                        _kicad_label_kind(value)
                    wire_points = []
                    bus_points = []
                    # 多引脚电源（Round VG）：同坐标
                    # 叠脚是同一网名点，逐脚路由会
                    # 把 bus_labels/label_points 重复
                    # 计数；按坐标去重保序。bus 侧
                    # 引脚附着时悬空 wire 脚不再单独
                    # 成实例——此前实例只含悬空点，
                    # 误报 NET_FLAG_UNATTACHED，而
                    # wire 脚附着+悬空脚按成组附着
                    # 不报，两路不对称。现 bus 附着
                    # 在场时实例只保留真附着 wire
                    # 点（落 wire 段/entry wire 点），
                    # 全悬空则同单脚 bus 口径不建
                    # 实例（bus_labels 已披露）。
                    for point in dict.fromkeys(
                            points or ([] if lib_id in lib_pins
                                       else [(cx, cy)])):
                        route = _kicad_net_point_route(
                            point, power_kind,
                            bus_geometry, wire_geometry,
                            entry_wire_pts, entry_bus_pts)
                        if route in ("wire", "both"):
                            label_points.append(
                                (point, power_name))
                            wire_points.append(point)
                        if route in ("bus", "both"):
                            bus_points.append(point)
                            bump("kicad_sch_bus_labels")
                            if power_kind != "bus":
                                bus_direct_label_points \
                                    .append(
                                        (point, power_name))
                    if bus_points:
                        wire_points = [
                            point for point in wire_points
                            if any(point_on_segment(
                                point, a, b)
                                for a, b in wire_geometry)
                            or _kicad_at_entry_point(
                                point, entry_wire_pts)]
                    if wire_points:
                        add_instance(
                            inst_id, lib_id, None,
                            power_name, wire_points,
                            (cx, cy))
                else:
                    # 电源符号空 Value 计数（Round UW，
                    # UV 交叉残留）：网名缺失此前整
                    # 符号静默消失，导线网名无从归因。
                    bump("kicad_sch_power_without_net_name")
            elif reference and not reference.startswith("#"):
                if not (lib_id in lib_pins and not points):
                    add_instance(
                        inst_id, lib_id, reference, None,
                        points, (cx, cy))
            elif points:
                # 无位号非电源符号（图框等）：同 LCEDA
                # 口径跳过不检，不猜位号。
                continue
    # 同名标号经 bus 虚拟连接（Round UZ，见
    # _kicad_bus_virtual_segments）：虚拟段入
    # segments 使同名异岛判定与异名同岛判定同
    # 口径；异成员/无标号侧不连。虚拟段只按
    # 端点并岛不作几何（Round VE）。
    for a, b in _kicad_bus_virtual_segments(
            [(seg.a, seg.b) for seg in segments],
            bus_geometry, bus_entries, label_points,
            junction_points, bus_direct_label_points,
            stats):
        segments.append(_Segment(
            wire_id="", a=a, b=b, virtual=True))
    # entry wire 点集（Round VA）：直连引脚/标号
    # 附着判定用；junction 点集供交叉连通判定。
    # 带 scope（Round VB，VA 交叉残留）：KiCad
    # 单页 scope 恒 0，附着判定按 scope 过滤，
    # 异页同坐标 entry 不串页附着。
    entry_wire_points = frozenset(
        (0, wire_point)
        for wire_point, _bus_point in bus_entries)
    return (instances, segments, pin_templates,
            frozenset(no_connect),
            (tuple(junction_points), entry_wire_points))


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
        (instances, segments, pin_templates, no_connect,
         (junction_points, entry_wire_points)) = \
            _load_kicad_sch(path, stats)
        return _check_model(
            instances, segments, pin_templates, stats,
            near_miss_tol=1.27, no_connect=no_connect,
            junction_points=junction_points,
            attached_points=entry_wire_points)
    instances, segments, pin_templates = _load(path, stats)
    return _check_model(instances, segments, pin_templates, stats)


def _check_model(instances: list[_Instance],
                 segments: list[_Segment],
                 pin_templates: dict[str, list[Point]],
                 stats: dict[str, int] | None = None,
                 near_miss_tol: float = NEAR_MISS_TOL,
                 no_connect: frozenset = frozenset(),
                 junction_points=None,
                 # attached_points 元素为 (scope, 点)
                 # 二元组（Round VC，VB 交叉残留注
                 # 解）：scope 为页/文档作用域 id
                 # （KiCad 单页恒 0、LCEDA 多页按
                 # DOCHEAD 分页），附着判定只认同
                 # scope 的 entry wire 点，异页同坐
                 # 标不串页附着。
                 attached_points: frozenset[
                     tuple[int, Point]] = frozenset()
                 ) -> list[Finding]:
    findings: list[Finding] = []

    # 导线连通分量（线段接触即同分量；KiCad 路
    # 内部交叉须 junction，Round VA）。
    dsu = _DSU(len(segments))
    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            si, sj = segments[i], segments[j]
            if si.scope != sj.scope:
                continue
            if si.virtual or sj.virtual:
                # 虚拟段只按端点并岛（Round VE）：
                # 此前直线段身参与几何接触，穿过
                # 中间 entry 桩把异成员并岛。端
                # 点落真实段才 union；两虚拟段
                # 共端点（0.01mm 容差）才 union。
                # 包围盒预筛（Round VF）：扩
                # 0.01mm 仍不交者跳过几何判定。
                # 虚拟-真实容差统一（同 VF）：
                # 端点到真实段距离 <=0.01mm 并
                # 岛，同附着口径（此前 EPS 精确
                # 落段，垂偏 0.005mm 漂移）。
                if _segments_bbox_disjoint(
                        si.a, si.b, sj.a, sj.b, 0.01):
                    continue
                if si.virtual and sj.virtual:
                    connect = any(
                        abs(p[0] - q[0]) <= 0.01
                        and abs(p[1] - q[1]) <= 0.01
                        for p in (si.a, si.b)
                        for q in (sj.a, sj.b))
                else:
                    virt, real = (si, sj) if si.virtual \
                        else (sj, si)
                    connect = _kicad_virtual_real_connect(
                        (virt.a, virt.b),
                        (real.a, real.b))
            else:
                connect = _segments_connect(
                    si.a, si.b, sj.a, sj.b, junction_points)
            if connect:
                dsu.union(i, j)

    def matched_attached_point(
            p: Point, scope: int) -> Point | None:
        # bus_entry wire 点直连（Round VA）：引脚/
        # 标号恰落 entry 点、无 wire 桩亦附着，
        # 0.01mm 容差同 no_connect 口径。按
        # scope 过滤（Round VB，VA 交叉残留）：
        # 此前不分 scope，异页同坐标 entry 可串
        # 页附着。返回匹配到的 entry 点坐标供
        # direct_root 作键（同 VB）。
        for point_scope, q in attached_points:
            if point_scope == scope \
                    and abs(p[0] - q[0]) <= 0.01 \
                    and abs(p[1] - q[1]) <= 0.01:
                return q
        return None

    def attached_seg_idx(p: Point, scope: int) -> list[int]:
        # 虚拟段附着只认端点（Round VE）：段身
        # 上引脚/标号此前假附着并入虚拟分量。
        out = []
        for i, s in enumerate(segments):
            if s.scope != scope:
                continue
            if s.virtual:
                if any(abs(p[0] - q[0]) <= 0.01
                       and abs(p[1] - q[1]) <= 0.01
                       for q in (s.a, s.b)):
                    out.append(i)
            elif point_on_segment(p, s.a, s.b):
                out.append(i)
        return out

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
            or matched_attached_point(
                candidate, inst.scope) is not None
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
    direct_roots: dict[tuple[int, Point], int] = {}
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
        # 直连 entry 附着（Round VA）：无段附着但
        # 候选点落 entry wire 点时附着成立，岛根
        # 用负合成根（同点同根、异点异根，同名
        # 异 bus 仍判异岛；同 bus 同名已由虚拟段
        # 给真实分量不走此路）。
        direct_root = None
        if not idxs:
            for point in points:
                entry_point = matched_attached_point(
                    point, inst.scope)
                if entry_point is not None:
                    # 键取匹配到的 entry 点坐标+
                    # scope（Round VB，VA 交叉残
                    # 留）：此前取标号点 round(2)，
                    # 同 entry 两标号坐标跨 0.005
                    # 舍入界（如 59.996/60.006）分
                    # 裂两根误报同名异岛。
                    key_point = (inst.scope, entry_point)
                    if key_point not in direct_roots:
                        direct_roots[key_point] = \
                            -1 - len(direct_roots)
                    direct_root = direct_roots[key_point]
                    break
        if not idxs and direct_root is None:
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
            if direct_root is not None:
                roots.add(direct_root)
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

    # 2. 器件引脚附着（直连 entry 点亦附着，
    # Round VA；成员身份不明不猜网名不变）。
    for p, inst in pin_points:
        if not attached_seg_idx(p, inst.scope) \
                and matched_attached_point(
                    p, inst.scope) is None:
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
        if s.virtual:
            # 虚拟段端点非真实导线端点（Round
            # VE），不作 near-miss 目标。
            continue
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
