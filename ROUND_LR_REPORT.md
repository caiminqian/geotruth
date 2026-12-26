# Round LR Report

- Baseline: 1ce7e24
- Code commit: 5c89b7d

## Pinned values

    assert kicad.Pad(id="161", shape="rect", at=kicad.Point(69.5, 61.0), size=(10.1, 8.8), net="SDA", net_number=127).size == (10.1, 8.8)
    assert kicad.KiCadLayer(194, "In157.Cu", "signal").name == "In157.Cu"
    assert kicad.Via(center=kicad.Point(66.0, -73.0), diameter_mm=7.9, net="SCL", net_number=126).net_number == 126

## Verification

LR process completed rc=0 (wrapper log 2026-12-25T23:58:02Z,
head=5c89b7d). Coordinator independently checked git diff
1ce7e24..HEAD is exactly the 3 LR lines verbatim vs
ROUND_LQ_REPORT.md proposal, reran tests/test_kicad.py:
11 passed. This report was written by the coordinator.

## LS proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="162", shape="rect", at=kicad.Point(70.0, 61.5), size=(10.2, 8.9), net="SDA", net_number=128).size == (10.2, 8.9)
    assert kicad.KiCadLayer(195, "In158.Cu", "signal").name == "In158.Cu"
    assert kicad.Via(center=kicad.Point(66.5, -73.5), diameter_mm=7.95, net="SCL", net_number=127).net_number == 127
