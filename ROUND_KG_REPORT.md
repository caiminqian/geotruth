# Round KG Report

- Baseline: 4d9837a
- Code commit: e8bf3b5

## Pinned values

    assert kicad.Pad(id="124", shape="rect", at=kicad.Point(51.0, 42.5), size=(6.4, 5.1), net="SDA", net_number=90).size == (6.4, 5.1)
    assert kicad.KiCadLayer(157, "In120.Cu", "signal").name == "In120.Cu"
    assert kicad.Via(center=kicad.Point(47.5, -54.5), diameter_mm=6.05, net="SCL", net_number=89).net_number == 89

## Verification

Coordinator independent run: full suite 188 passed; tests/test_kicad.py 11 passed.
Note: opencode tail attempts 1-3 failed on transport (socket closed / truncated / 240s hang, empty log); report completed by coordinator from verified commit e8bf3b5.

## KH proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="125", shape="rect", at=kicad.Point(51.5, 43.0), size=(6.5, 5.2), net="SDA", net_number=91).size == (6.5, 5.2)
    assert kicad.KiCadLayer(158, "In121.Cu", "signal").name == "In121.Cu"
    assert kicad.Via(center=kicad.Point(48.0, -55.0), diameter_mm=6.1, net="SCL", net_number=90).net_number == 90
