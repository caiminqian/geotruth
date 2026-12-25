# Round KZ Report

- Baseline: 5d0ee0e
- Code commit: c6c405a

## Pinned values

    assert kicad.Pad(id="143", shape="rect", at=kicad.Point(60.5, 52.0), size=(8.3, 7.0), net="SDA", net_number=109).size == (8.3, 7.0)
    assert kicad.KiCadLayer(176, "In139.Cu", "signal").name == "In139.Cu"
    assert kicad.Via(center=kicad.Point(57.0, -64.0), diameter_mm=7.0, net="SCL", net_number=108).net_number == 108

## Verification

KZ dispatch (pack2, 2026-12-25T18:56:21+00:00) rc=0, head=c6c405a
(earlier same-round starts 18:28/18:41 UTC died before commit).
Coordinator independently verified diff vs 5d0ee0e is exactly the 3 KZ
lines verbatim vs ROUND_KY_REPORT.md proposal, tests/test_kicad.py
11 passed, full suite 188 passed in 85.07s. Report completed by
coordinator from verified commit (same as Round KG-KY precedent).

## LA proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="144", shape="rect", at=kicad.Point(61.0, 52.5), size=(8.4, 7.1), net="SDA", net_number=110).size == (8.4, 7.1)
    assert kicad.KiCadLayer(177, "In140.Cu", "signal").name == "In140.Cu"
    assert kicad.Via(center=kicad.Point(57.5, -64.5), diameter_mm=7.05, net="SCL", net_number=109).net_number == 109
