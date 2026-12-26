"""从原理图源文件提取器件放置（直解路 v0）。

COMPONENT 记录给出 partId / x / y / rotation（画布绝对坐标与姿态）。
引脚绝对坐标需结合符号模板与姿态变换，或走 CLI 的 SCH_SourcePin.getGeometry
（已实测可直接给出绝对坐标、所在边、本体包围盒）——双路交叉印证是本项目的核心方法。

变换输入严格化（与 check1/check2 同口径）：rotation 只认有限 JSON
数字（非 bool），isMirror 只认 JSON 布尔 true；None 视为未设不计数；
畸形值不猜几何，计数披露（stats）并回退既有默认（角 0.0、非镜像）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from .parse import iter_records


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
    对 ``"90"``/``True`` 静默接受，NaN/inf 直接进几何。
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
    """镜像只认 JSON 布尔 ``true``。

    ``None`` 视为未设，不计数；畸形值计数披露并按非镜像处理。
    此前 ``bool("false")`` 为 True，会把非镜像器件误翻转。
    """
    if value is True:
        return True
    if value is False or value is None:
        return False
    if stats is not None:
        stats["malformed_mirror_inputs"] += 1
    return False


def placements(path: str | Path,
               stats: dict[str, int] | None = None) -> list[Placement]:
    out: list[Placement] = []
    for rec in iter_records(path):
        if rec.type != "COMPONENT":
            continue
        b = rec.body
        if "x" not in b or "y" not in b:
            continue
        out.append(
            Placement(
                part_id=str(b.get("partId", "")),
                x=float(b["x"]),
                y=float(b["y"]),
                rotation=_transform_angle(b.get("rotation", 0.0), stats),
                mirror=_transform_mirror(b.get("isMirror", False), stats),
            )
        )
    return out
