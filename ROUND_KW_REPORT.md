# Round KW Report

- Baseline: 8893d2a
- Code commit: 9ced050

## Pinned values

    assert kicad.Pad(id="140", shape="rect", at=kicad.Point(59.0, 50.5), size=(8.0, 6.7), net="SDA", net_number=106).size == (8.0, 6.7)
    assert kicad.KiCadLayer(173, "In136.Cu", "signal").name == "In136.Cu"
    assert kicad.Via(center=kicad.Point(55.5, -62.5), diameter_mm=6.85, net="SCL", net_number=105).net_number == 105

## Verification

KW dispatch (pack2, 2026-12-25T17:42:43+00:00) rc=0, head=9ced050.
Coordinator independently verified diff vs 8893d2a is exactly the 3 KW
lines verbatim vs ROUND_KV_REPORT.md proposal, tests/test_kicad.py
11 passed, full suite 188 passed in 81.76s. Report completed by
coordinator from verified commit (same as Round KG-KV precedent).

## KX proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="141", shape="rect", at=kicad.Point(59.5, 51.0), size=(8.1, 6.8), net="SDA", net_number=107).size == (8.1, 6.8)
    assert kicad.KiCadLayer(174, "In137.Cu", "signal").name == "In137.Cu"
    assert kicad.Via(center=kicad.Point(56.0, -63.0), diameter_mm=6.9, net="SCL", net_number=106).net_number == 106
