# Round KM Report

- Baseline: f73e3c8
- Code commit: ddca419

## Pinned values

    assert kicad.Pad(id="130", shape="rect", at=kicad.Point(54.0, 45.5), size=(7.0, 5.7), net="SDA", net_number=96).size == (7.0, 5.7)
    assert kicad.KiCadLayer(163, "In126.Cu", "signal").name == "In126.Cu"
    assert kicad.Via(center=kicad.Point(50.5, -57.5), diameter_mm=6.35, net="SCL", net_number=95).net_number == 95

## Verification

KM main step died after edit, before test/commit (no rc line in wrapper log); coordinator verified diff f73e3c8..working tree is exactly the 3 KM assert lines verbatim vs ROUND_KL_REPORT.md proposal and ran full suite independently: 188 passed. KM tail (pack2) re-ran tests/test_kicad.py and committed ddca419, rc=0; report completed by coordinator from verified commit (same as Round KG/KH/KI/KJ/KK/KL precedent).

## KN proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="131", shape="rect", at=kicad.Point(54.5, 46.0), size=(7.1, 5.8), net="SDA", net_number=97).size == (7.1, 5.8)
    assert kicad.KiCadLayer(164, "In127.Cu", "signal").name == "In127.Cu"
    assert kicad.Via(center=kicad.Point(51.0, -58.0), diameter_mm=6.4, net="SCL", net_number=96).net_number == 96
