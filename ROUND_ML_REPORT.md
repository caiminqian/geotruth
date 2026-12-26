# Round ML Report

- Baseline HEAD: 517980a
- Step 3 code commit: 72573f0 (test(kicad): pin Pad size, inner copper layer name and Via net number exactly)
- Verification: tests/test_kicad.py: 11 passed
- GitHub sync: current up to 517980a (push_github.py f5a4506 ok=2 fail=0)

## Pinned lines (Step 1)

    assert kicad.Pad(id="181", shape="rect", at=kicad.Point(79.5, 71.0), size=(12.1, 10.8), net="SDA", net_number=147).size == (12.1, 10.8)
    assert kicad.KiCadLayer(214, "In177.Cu", "signal").name == "In177.Cu"
    assert kicad.Via(center=kicad.Point(76.5, -83.0), diameter_mm=8.9, net="SCL", net_number=146).net_number == 146

## MM proposal

    assert kicad.Pad(id="182", shape="rect", at=kicad.Point(80.0, 71.5), size=(12.2, 10.9), net="SDA", net_number=148).size == (12.2, 10.9)
    assert kicad.KiCadLayer(215, "In178.Cu", "signal").name == "In178.Cu"
    assert kicad.Via(center=kicad.Point(77.0, -83.5), diameter_mm=8.95, net="SCL", net_number=147).net_number == 147
