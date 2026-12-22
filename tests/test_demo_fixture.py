"""T2 好样本基线测试：CLI Demo 板原理图源文件（VCC→R1→LED→GND，已由网表验证）。

运行：python -m pytest tests/ -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from geotruth.extract import placements
from geotruth.parse import inventory

FIXTURE = Path(__file__).parent / "fixtures" / "demo" / "P1.esch2"


def test_fixture_parses():
    inv = inventory(FIXTURE)
    assert inv["DOCHEAD"] == 14, inv
    assert inv["WIRE"] == 3, inv  # 主连线 + VCC/GND 两条短线桩
    assert inv == {
        "DOCHEAD": 14,
        "META": 13,
        "TABLE": 1,
        "ATTR": 233,
        "CANVAS": 7,
        "PART": 5,
        "ELE_PLACEHOLDER": 35,
        "OBJ": 1,
        "PIN": 6,
        "RECT": 1,
        "POLY": 24,
        "LAYER": 109,
        "ACTIVE_LAYER": 2,
        "FILL": 12,
        "PAD": 4,
        "PREFERENCE": 1,
        "LAYER_PHYS": 8,
        "BLOB": 1,
        "COMPONENT": 6,
        "WIRE": 3,
        "LINE": 3,
    }, inv


def test_demo_placements():
    by_part = {p.part_id: p for p in placements(FIXTURE)}
    r1 = by_part["0603WAF1002T5E.1"]
    assert (r1.x, r1.y, r1.rotation) == (300.0, 300.0, 0.0)
    d1 = by_part["KT-0603R.1"]
    # LED 首放方向反、旋转 180 重放后的姿态必须保持（阳极朝向 R1）
    assert (d1.x, d1.y, d1.rotation) == (500.0, 300.0, 180.0)
    got = [
        (p.part_id, p.x, p.y, p.rotation, p.mirror)
        for p in placements(FIXTURE)
    ]
    assert got == [
        ("pid8a0e77bacb214e", 0.0, 0.0, 0.0, False),
        ("0603WAF1002T5E.1", 300.0, 300.0, 0.0, False),
        ("KT-0603R.1", 500.0, 300.0, 180.0, False),
        ("pid8a0e77bacb214e", 280.0, 300.0, 0.0, False),
        ("pid8a0e77bacb214e", 520.0, 300.0, 0.0, False),
    ], got
    per_part = {}
    for part_id, x, y, rotation, mirror in got:
        per_part.setdefault(part_id, []).append((x, y, rotation, mirror))
    assert per_part == {
        "pid8a0e77bacb214e": [
            (0.0, 0.0, 0.0, False),
            (280.0, 300.0, 0.0, False),
            (520.0, 300.0, 0.0, False),
        ],
        "0603WAF1002T5E.1": [(300.0, 300.0, 0.0, False)],
        "KT-0603R.1": [(500.0, 300.0, 180.0, False)],
    }, per_part
