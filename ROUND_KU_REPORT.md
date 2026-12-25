# Round KU Report

- Baseline: 918f1c1
- Code commit: 7edd1fe

## Pinned values

    assert kicad.Pad(id="138", shape="rect", at=kicad.Point(58.0, 49.5), size=(7.8, 6.5), net="SDA", net_number=104).size == (7.8, 6.5)
    assert kicad.KiCadLayer(171, "In134.Cu", "signal").name == "In134.Cu"
    assert kicad.Via(center=kicad.Point(54.5, -61.5), diameter_mm=6.75, net="SCL", net_number=103).net_number == 103

## Verification

KU first dispatch (pack2, 2026-12-25T17:13:46+00:00) died with no edit and no commit; re-dispatch of unfinished part (17:26:33+00:00) rc=0, head=7edd1fe. Coordinator independently verified diff vs 918f1c1 is exactly the 3 KU lines verbatim vs ROUND_KT_REPORT.md proposal, full suite 188 passed in 81.19s. Report completed by coordinator from verified commit (same as Round KG-KT precedent).

## KV proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="139", shape="rect", at=kicad.Point(58.5, 50.0), size=(7.9, 6.6), net="SDA", net_number=105).size == (7.9, 6.6)
    assert kicad.KiCadLayer(172, "In135.Cu", "signal").name == "In135.Cu"
    assert kicad.Via(center=kicad.Point(55.0, -62.0), diameter_mm=6.8, net="SCL", net_number=104).net_number == 104
