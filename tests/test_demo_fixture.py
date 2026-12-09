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
    assert inv.get("DOCHEAD", 0) >= 1
    assert inv.get("WIRE", 0) == 3  # 主连线 + VCC/GND 两条短线桩


def test_demo_placements():
    by_part = {p.part_id: p for p in placements(FIXTURE)}
    r1 = by_part["0603WAF1002T5E.1"]
    assert (r1.x, r1.y, r1.rotation) == (300.0, 300.0, 0.0)
    d1 = by_part["KT-0603R.1"]
    # LED 首放方向反、旋转 180 重放后的姿态必须保持（阳极朝向 R1）
    assert (d1.x, d1.y, d1.rotation) == (500.0, 300.0, 180.0)
