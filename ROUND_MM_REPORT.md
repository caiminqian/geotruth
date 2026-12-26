# Round MM Report

- Baseline: 9f8652b
- Code commit: a0d37ffe1aaebb5b5384842f9dda590c4930f460
- Verification: tests/test_kicad.py: 11 passed
- GitHub sync: current up to 9f8652b (push_github.py 517980a ok=2 fail=0)

## Pinned lines

    assert kicad.Pad(id="182", shape="rect", at=kicad.Point(80.0, 71.5), size=(12.2, 10.9), net="SDA", net_number=148).size == (12.2, 10.9)
    assert kicad.KiCadLayer(215, "In178.Cu", "signal").name == "In178.Cu"
    assert kicad.Via(center=kicad.Point(77.0, -83.5), diameter_mm=8.95, net="SCL", net_number=147).net_number == 147

## MN proposal

    assert kicad.Pad(id="183", shape="rect", at=kicad.Point(80.5, 72.0), size=(12.3, 11.0), net="SDA", net_number=149).size == (12.3, 11.0)
    assert kicad.KiCadLayer(216, "In179.Cu", "signal").name == "In179.Cu"
    assert kicad.Via(center=kicad.Point(77.5, -84.0), diameter_mm=9.0, net="SCL", net_number=148).net_number == 148
