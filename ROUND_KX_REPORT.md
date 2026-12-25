# Round KX Report

- Baseline: bc32736
- Code commit: 7132292

## Pinned values

    assert kicad.Pad(id="141", shape="rect", at=kicad.Point(59.5, 51.0), size=(8.1, 6.8), net="SDA", net_number=107).size == (8.1, 6.8)
    assert kicad.KiCadLayer(174, "In137.Cu", "signal").name == "In137.Cu"
    assert kicad.Via(center=kicad.Point(56.0, -63.0), diameter_mm=6.9, net="SCL", net_number=106).net_number == 106

## Verification

KX first dispatch (pack2, 2026-12-25T17:59:04+00:00) died silently:
no rc, no process, no diff. Coordinator redispatched the unfinished
part only (2026-12-25T18:11:24+00:00) rc=0, head=7132292.
Coordinator independently verified diff vs bc32736 is exactly the 3 KX
lines verbatim vs ROUND_KW_REPORT.md proposal, tests/test_kicad.py
11 passed, full suite 188 passed in 82.03s. Report completed by
coordinator from verified commit (same as Round KG-KW precedent).

## KY proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="142", shape="rect", at=kicad.Point(60.0, 51.5), size=(8.2, 6.9), net="SDA", net_number=108).size == (8.2, 6.9)
    assert kicad.KiCadLayer(175, "In138.Cu", "signal").name == "In138.Cu"
    assert kicad.Via(center=kicad.Point(56.5, -63.5), diameter_mm=6.95, net="SCL", net_number=107).net_number == 107
