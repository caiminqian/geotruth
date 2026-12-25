# Round KS Report

- Baseline: 2888bd8
- Code commit: 70c3bab

## Pinned values

    assert kicad.Pad(id="136", shape="rect", at=kicad.Point(57.0, 48.5), size=(7.6, 6.3), net="SDA", net_number=102).size == (7.6, 6.3)
    assert kicad.KiCadLayer(169, "In132.Cu", "signal").name == "In132.Cu"
    assert kicad.Via(center=kicad.Point(53.5, -60.5), diameter_mm=6.65, net="SCL", net_number=101).net_number == 101

## Verification

KS first dispatch (pack2, 2026-12-25T16:44:18+00:00) died with no rc line and no file change (log stopped after Read tests/test_kicad.py). Coordinator redispatch of the unfinished step only (16:56:21+00:00) rc=0, head=70c3bab, tests/test_kicad.py 11 passed. Coordinator independently verified diff vs 2888bd8 is exactly the 3 KS lines verbatim vs ROUND_KR_REPORT.md proposal, full suite 188 passed in 89.25s. Report completed by coordinator from verified commit (same as Round KG-KR precedent).

## KT proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="137", shape="rect", at=kicad.Point(57.5, 49.0), size=(7.7, 6.4), net="SDA", net_number=103).size == (7.7, 6.4)
    assert kicad.KiCadLayer(170, "In133.Cu", "signal").name == "In133.Cu"
    assert kicad.Via(center=kicad.Point(54.0, -61.0), diameter_mm=6.7, net="SCL", net_number=102).net_number == 102
