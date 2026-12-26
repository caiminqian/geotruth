# Round LX Report

- Baseline: 5640e48
- Code commit: 04818e3

## Pinned values

    assert kicad.Pad(id=\"167\", shape=\"rect\", at=kicad.Point(72.5, 64.0), size=(10.7, 9.4), net=\"SDA\", net_number=133).size == (10.7, 9.4)
    assert kicad.KiCadLayer(200, \"In163.Cu\", \"signal\").name == \"In163.Cu\"
    assert kicad.Via(center=kicad.Point(69.0, -76.0), diameter_mm=8.2, net=\"SCL\", net_number=132).net_number == 132

## Verification

Coordinator independently verified the LX diff is exactly the
3 lines proposed in ROUND_LW_REPORT.md and reran
tests/test_kicad.py: 11 passed. Synced to GitHub
(ok=1 fail=0). Note: the LX process exited after the code
commit without a wrapper rc line; only the unfinished
report step was dispatched here.

## LY proposal (copy verbatim, do not apply)

    assert kicad.Pad(id=\"168\", shape=\"rect\", at=kicad.Point(73.0, 64.5), size=(10.8, 9.5), net=\"SDA\", net_number=134).size == (10.8, 9.5)
    assert kicad.KiCadLayer(201, \"In164.Cu\", \"signal\").name == \"In164.Cu\"
    assert kicad.Via(center=kicad.Point(69.5, -76.5), diameter_mm=8.25, net=\"SCL\", net_number=133).net_number == 133
