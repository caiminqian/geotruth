# Round KL Report

- Baseline: 5c69b92
- Code commit: 6d0e268

## Pinned values

    assert kicad.Pad(id="129", shape="rect", at=kicad.Point(53.5, 45.0), size=(6.9, 5.6), net="SDA", net_number=95).size == (6.9, 5.6)
    assert kicad.KiCadLayer(162, "In125.Cu", "signal").name == "In125.Cu"
    assert kicad.Via(center=kicad.Point(50.0, -57.0), diameter_mm=6.3, net="SCL", net_number=94).net_number == 94

## Verification

Coordinator independent run: full suite 188 passed; diff 5c69b92..6d0e268 is exactly the 3 KL assert lines, verbatim vs ROUND_KK_REPORT.md proposal. KL main step rc=0 (head=6d0e268); report completed by coordinator from verified commit (same as Round KG/KH/KI/KJ/KK precedent).

## KM proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="130", shape="rect", at=kicad.Point(54.0, 45.5), size=(7.0, 5.7), net="SDA", net_number=96).size == (7.0, 5.7)
    assert kicad.KiCadLayer(163, "In126.Cu", "signal").name == "In126.Cu"
    assert kicad.Via(center=kicad.Point(50.5, -57.5), diameter_mm=6.35, net="SCL", net_number=95).net_number == 95
