"""从原理图源文件提取器件放置（直解路 v0）。

COMPONENT 记录给出 partId / x / y / rotation（画布绝对坐标与姿态）。
引脚绝对坐标需结合符号模板与姿态变换，或走 CLI 的 SCH_SourcePin.getGeometry
（已实测可直接给出绝对坐标、所在边、本体包围盒）——双路交叉印证是本项目的核心方法。

变换输入严格化（与 check1/check2 同口径）：rotation 只认有限 JSON
数字（非 bool），isMirror 只认 JSON 布尔 true；partId 只认 JSON 字符串
原样（Round QP）；坐标 x/y 只认有限数字与数字字符串（Round QX）；
None/缺失视为未设不计数（坐标除外，见 placements）；畸形值不猜值/
不猜几何，计数披露（stats）并回退既有默认（角 0.0、非镜像、
partId 空串、坐标畸形整条跳过）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from .parse import iter_records

_COORDINATE_BOUND = 1e9


@dataclass
class Placement:
    part_id: str
    x: float
    y: float
    rotation: float
    mirror: bool


def _transform_angle(value: object,
                     stats: dict[str, int] | None = None) -> float:
    """变换角只认有限 JSON 数字（int/float，非 bool）。

    ``None`` 视为未设，不计数；畸形值计数披露并回退默认 0.0。
    此前无 try 的 ``float()`` 对 ``"abc"``/``None`` 直接抛错，
    对 ``"90"``/``True`` 静默接受，NaN/inf 直接进几何；超大
    int（10**400）的 ``math.isfinite``/``float`` 均抛
    OverflowError（Round RO），先转换捕获再判有限，同
    check1 RL/check4 RF 口径按畸形计数回退。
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
            or abs(result) > _COORDINATE_BOUND:
        # 超大有限角（1e308，Round RR）与 check3 角度站点同
        # 阈值钳制：下游双角相加溢出 inf 抛 ValueError。
        if stats is not None:
            stats["malformed_rotation_inputs"] = \
                stats.get("malformed_rotation_inputs", 0) + 1
        return 0.0
    return result


def _transform_mirror(value: object,
                      stats: dict[str, int] | None = None) -> bool:
    """镜像只认 JSON 布尔 ``true``。

    ``None`` 视为未设，不计数；畸形值计数披露并按非镜像处理。
    此前 ``bool("false")`` 为 True，会把非镜像器件误翻转。
    """
    if value is True:
        return True
    if value is False or value is None:
        return False
    if stats is not None:
        stats["malformed_mirror_inputs"] = \
            stats.get("malformed_mirror_inputs", 0) + 1
    return False


def _placement_part_id(value: object,
                       stats: dict[str, int] | None = None) -> str:
    """COMPONENT body ``partId`` 严格判定（Round QP）。

    返回值存入 ``Placement.part_id``（公共放置表，cli.scan 与测试消费）。
    此前 ``str(b.get("partId", ""))`` 静默强制：真值畸形 ``123`` 变
    ``"123"``、``True`` 变 ``"True"``、``[1]`` 变 ``"[1]"``；``None``
    经 ``get`` 返回 ``None`` 再被 ``str`` 变成 ``"None"``，可与合法字符串
    ``partId="None"`` 混淆；假值畸形 ``0``/``False``/``[]`` 也静默变
    字符串、无披露。现与 check1/check2 同口径：只认字符串原样返回
    （不 strip）；合法空串 ``""`` 为空 part_id、不计数；缺失/``None``
    视为未设、返回 ``""`` 不计数；在场非字符串（含 ``0``/``False``/
    ``[]``/``{}``）逐放置记录计数一次
    ``malformed_placement_part_id_inputs`` 并回退 ``""``，不猜 partId。
    """
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if stats is not None:
        stats["malformed_placement_part_id_inputs"] = \
            stats.get("malformed_placement_part_id_inputs", 0) + 1
    return ""


def _placement_coordinate(value: object) -> float | None:
    """COMPONENT 坐标严格判定（Round QX，与 check1 QT/QW 同口径）。

    合法：有限 JSON 数字（int/float，排除 bool）与可 ``float()``
    解析为有限数的字符串（数字字符串为既有合法接受行为，保持不变）。
    缺失/``None``/bool/list/dict/非数字串/NaN/inf/溢出大整数返回
    ``None``，由 placements 整条跳过并逐记录计数一次
    ``malformed_placement_coordinate_inputs``（空 body 墓碑跳过不计数）。
    此前无守卫 ``float(b["x"])`` 对 ``None``/list 抛 ``TypeError``、
    非数字串 ``ValueError``、``10**400`` ``OverflowError``，
    bool/NaN/inf 静默进放置几何，缺失 x/y 静默跳过无披露。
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
        # 超大有限坐标（1e308，Round RR）与 check1/2/3 入口
        # 同阈值钳制，整条跳过计数，不进放置几何。
        return None
    return number


def placements(path: str | Path,
               stats: dict[str, int] | None = None) -> list[Placement]:
    out: list[Placement] = []
    seen: set[tuple[str, float, float, float, bool, str, str]] = set()
    labels_by_base: dict[
        tuple[str, float, float, float, bool],
        set[tuple[str, str]]] = {}
    # 位号/封装标签（Round TN）：同 partId/坐标/姿态但位号或
    # 封装不同是叠放的两个器件/封装变体，此前重复计数误报。
    # ATTR 与 COMPONENT 先后不保证，先扫一遍标签（只认
    # 字符串 parentId/key/value，不猜），去重键纳入两标签；
    # Placement 字段口径不变。标签扫描不带 stats，避免
    # 畸形记录行双计。
    labels: dict[str, dict[str, str]] = {}
    for rec in iter_records(path):
        if rec.type != "ATTR":
            continue
        pid = rec.body.get("parentId")
        key = rec.body.get("key")
        value = rec.body.get("value")
        if isinstance(pid, str) and pid and key in (
                "Designator", "Footprint") \
                and isinstance(value, str):
            labels.setdefault(pid, {})[key] = value
    for rec in iter_records(path, stats):
        if rec.type != "COMPONENT":
            continue
        b = rec.body
        if not b:
            # 空 body 为删除墓碑：跳过不计数（既有行为保持）。
            continue
        # 坐标门先于 partId/rotation/mirror 读取：畸形记录不消费
        # 这些字段，整条跳过并逐记录计数一次。
        x = _placement_coordinate(b.get("x"))
        y = _placement_coordinate(b.get("y"))
        if x is None or y is None:
            if stats is not None:
                stats["malformed_placement_coordinate_inputs"] = \
                    stats.get("malformed_placement_coordinate_inputs", 0) + 1
            continue
        # 角度归一到 [0, 360)（Round TK）：450/-90 与 90/270
        # 同姿态，此前原样进放置表，下游按值比较/分组会把
        # 同姿态拆成两类；镜像组合口径不变（先镜像后旋转
        # 由消费方变换，extract 只给规范姿态）。
        # -1e-16 % 360.0 == 360.0（浮点舍入，Round TL TK
        # 交叉残留）：归一结果 >=360 置 0，守 [0, 360)。
        rotation = _transform_angle(b.get("rotation", 0.0), stats) \
            % 360.0
        if rotation >= 360.0:
            rotation = 0.0
        placement = Placement(
            part_id=_placement_part_id(b.get("partId", ""), stats),
            x=x,
            y=y,
            rotation=rotation,
            mirror=_transform_mirror(b.get("isMirror", False), stats),
        )
        # yAxisDirection 非 "up"（Round TN）：语料恒 "up"、
        # 此前无人读取；"down" 等变体若翻转 Y 轴，放置
        # 坐标/姿态语义随之改变，静默按 up 处理会错账。
        # 无语料证据不猜变换，逐放置计数披露。
        y_axis = b.get("yAxisDirection")
        if y_axis is not None and y_axis != "up" \
                and stats is not None:
            stats["unhandled_y_axis_direction_inputs"] = \
                stats.get("unhandled_y_axis_direction_inputs", 0) + 1
        # 完全重复放置行（同 partId/坐标/姿态）此前静默双记，
        # scan 放置表计数翻倍无披露（Round TK）。同 partId
        # 不同坐标是多实例常态不计数；全等行保留原样
        # （不猜是重复记录还是叠放器件），只计数披露。
        # 位号/封装标签不同者是不同器件/变体，不计重复
        # （Round TN）。
        head_id = rec.head.get("id")
        label = labels.get(head_id, {}) if isinstance(
            head_id, str) else {}
        key = (placement.part_id, placement.x, placement.y,
               placement.rotation, placement.mirror,
               label.get("Designator", ""),
               label.get("Footprint", ""))
        if key in seen and stats is not None:
            stats["duplicate_placement_inputs"] = \
                stats.get("duplicate_placement_inputs", 0) + 1
        seen.add(key)
        # 标签异值披露（Round TO，TN 交叉残留）：同
        # partId/坐标/姿态但位号/封装标签不同此前只
        # 免于重复计数、无披露；每新增一种异值标签
        # 组合计数一次，放置行原样保留。
        base_key = key[:5]
        label_key = key[5:]
        known_labels = labels_by_base.setdefault(base_key, set())
        if known_labels and label_key not in known_labels \
                and stats is not None:
            stats["placement_label_conflicts"] = \
                stats.get("placement_label_conflicts", 0) + 1
        known_labels.add(label_key)
        out.append(placement)
    return out
