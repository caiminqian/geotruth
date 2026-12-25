# Round KT Report

- Baseline: e50d08f
- Code commit: a1384c4

## Pinned values

    assert kicad.Pad(id="137", shape="rect", at=kicad.Point(57.5, 49.0), size=(7.7, 6.4), net="SDA", net_number=103).size == (7.7, 6.4)
    assert kicad.KiCadLayer(170, "In133.Cu", "signal").name == "In133.Cu"
    assert kicad.Via(center=kicad.Point(54.0, -61.0), diameter_mm=6.7, net="SCL", net_number=102).net_number == 102

## Verification

KT dispatch (pack2, 2026-12-25T16:59:49+00:00) rc=0, head=a1384c4, tests/test_kicad.py 11 passed. Coordinator independently verified diff vs e50d08f is exactly the 3 KT lines verbatim vs ROUND_KS_REPORT.md proposal, full suite 188 passed in 92.98s. Report completed by coordinator from verified commit (same as Round KG-KS precedent).

## KU proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="138", shape="rect", at=kicad.Point(58.0, 49.5), size=(7.8, 6.5), net="SDA", net_number=104).size == (7.8, 6.5)
    assert kicad.KiCadLayer(171, "In134.Cu", "signal").name == "In134.Cu"
    assert kicad.Via(center=kicad.Point(54.5, -61.5), diameter_mm=6.75, net="SCL", net_number=103).net_number == 103
