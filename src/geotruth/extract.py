"""从原理图源文件提取器件放置（直解路 v0）。

COMPONENT 记录给出 partId / x / y / rotation（画布绝对坐标与姿态）。
引脚绝对坐标需结合符号模板与姿态变换，或走 CLI 的 SCH_SourcePin.getGeometry
（已实测可直接给出绝对坐标、所在边、本体包围盒）——双路交叉印证是本项目的核心方法。
"""

from __future__ import annotations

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


def placements(path: str | Path) -> list[Placement]:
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
                rotation=float(b.get("rotation", 0)),
                mirror=bool(b.get("isMirror", False)),
            )
        )
    return out
