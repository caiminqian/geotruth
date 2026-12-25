# Round LP Report

- Baseline: 4a920e0
- Code commit: f21cf73

## Pinned values

    assert kicad.Pad(id="159", shape="rect", at=kicad.Point(68.5, 60.0), size=(9.9, 8.6), net="SDA", net_number=125).size == (9.9, 8.6)
    assert kicad.KiCadLayer(192, "In155.Cu", "signal").name == "In155.Cu"
    assert kicad.Via(center=kicad.Point(65.0, -72.0), diameter_mm=7.8, net="SCL", net_number=124).net_number == 124

## Verification

LP process completed rc=0 (wrapper log 2026-12-25T23:28:18Z,
head=f21cf73). Coordinator independently checked git diff
4a920e0..HEAD is exactly the 3 LP lines verbatim vs
ROUND_LO_REPORT.md proposal, reran tests/test_kicad.py:
11 passed. This report was written by the coordinator.

## LQ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="160", shape="rect", at=kicad.Point(69.0, 60.5), size=(10.0, 8.7), net="SDA", net_number=126).size == (10.0, 8.7)
    assert kicad.KiCadLayer(193, "In156.Cu", "signal").name == "In156.Cu"
    assert kicad.Via(center=kicad.Point(65.5, -72.5), diameter_mm=7.85, net="SCL", net_number=125).net_number == 125
