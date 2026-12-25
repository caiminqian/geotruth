# Round LQ Report

- Baseline: 5a90a70
- Code commit: 5333b88

## Pinned values

    assert kicad.Pad(id="160", shape="rect", at=kicad.Point(69.0, 60.5), size=(10.0, 8.7), net="SDA", net_number=126).size == (10.0, 8.7)
    assert kicad.KiCadLayer(193, "In156.Cu", "signal").name == "In156.Cu"
    assert kicad.Via(center=kicad.Point(65.5, -72.5), diameter_mm=7.85, net="SCL", net_number=125).net_number == 125

## Verification

LQ process completed rc=0 (wrapper log 2026-12-25T23:42:42Z,
head=5333b88). Coordinator independently checked git diff
5a90a70..HEAD is exactly the 3 LQ lines verbatim vs
ROUND_LP_REPORT.md proposal, reran tests/test_kicad.py:
11 passed. This report was written by the coordinator.

## LR proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="161", shape="rect", at=kicad.Point(69.5, 61.0), size=(10.1, 8.8), net="SDA", net_number=127).size == (10.1, 8.8)
    assert kicad.KiCadLayer(194, "In157.Cu", "signal").name == "In157.Cu"
    assert kicad.Via(center=kicad.Point(66.0, -73.0), diameter_mm=7.9, net="SCL", net_number=126).net_number == 126
