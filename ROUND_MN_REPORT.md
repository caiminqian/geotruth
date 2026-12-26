# Round MN Report

- Baseline: ab5b3c4
- Code commit: 347256072aeecf3feb925afb8a3df51919bd6d2d
- Verification: tests/test_kicad.py: 11 passed
- GitHub sync: current up to ab5b3c4 (push_github.py 9f8652b ok=2 fail=0)

## Pinned lines

    assert kicad.Pad(id="183", shape="rect", at=kicad.Point(80.5, 72.0), size=(12.3, 11.0), net="SDA", net_number=149).size == (12.3, 11.0)
    assert kicad.KiCadLayer(216, "In179.Cu", "signal").name == "In179.Cu"
    assert kicad.Via(center=kicad.Point(77.5, -84.0), diameter_mm=9.0, net="SCL", net_number=148).net_number == 148

## MO proposal

    assert kicad.Pad(id="184", shape="rect", at=kicad.Point(81.0, 72.5), size=(12.4, 11.1), net="SDA", net_number=150).size == (12.4, 11.1)
    assert kicad.KiCadLayer(217, "In180.Cu", "signal").name == "In180.Cu"
    assert kicad.Via(center=kicad.Point(78.0, -84.5), diameter_mm=9.05, net="SCL", net_number=149).net_number == 149
