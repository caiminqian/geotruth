# Round KY Report

- Baseline: e39ec67
- Code commit: cc36799

## Pinned values

    assert kicad.Pad(id="142", shape="rect", at=kicad.Point(60.0, 51.5), size=(8.2, 6.9), net="SDA", net_number=108).size == (8.2, 6.9)
    assert kicad.KiCadLayer(175, "In138.Cu", "signal").name == "In138.Cu"
    assert kicad.Via(center=kicad.Point(56.5, -63.5), diameter_mm=6.95, net="SCL", net_number=107).net_number == 107

## Verification

KY dispatch (pack2, 2026-12-25T18:15:14+00:00) rc=0, head=cc36799.
Coordinator independently verified diff vs e39ec67 is exactly the 3 KY
lines verbatim vs ROUND_KX_REPORT.md proposal, tests/test_kicad.py
11 passed, full suite 188 passed in 84.67s. Report completed by
coordinator from verified commit (same as Round KG-KX precedent).

## KZ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="143", shape="rect", at=kicad.Point(60.5, 52.0), size=(8.3, 7.0), net="SDA", net_number=109).size == (8.3, 7.0)
    assert kicad.KiCadLayer(176, "In139.Cu", "signal").name == "In139.Cu"
    assert kicad.Via(center=kicad.Point(57.0, -64.0), diameter_mm=7.0, net="SCL", net_number=108).net_number == 108
