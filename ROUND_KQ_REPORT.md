# Round KQ Report

- Baseline: 6f6e4b0
- Code commit: 8d70b25

## Pinned values

    assert kicad.Pad(id="134", shape="rect", at=kicad.Point(56.0, 47.5), size=(7.4, 6.1), net="SDA", net_number=100).size == (7.4, 6.1)
    assert kicad.KiCadLayer(167, "In130.Cu", "signal").name == "In130.Cu"
    assert kicad.Via(center=kicad.Point(52.5, -59.5), diameter_mm=6.55, net="SCL", net_number=99).net_number == 99

## Verification

KQ dispatch (pack2, 2026-12-25T16:11:46+00:00) rc=0, head=8d70b25 (16:13:00+00:00), tests/test_kicad.py 11 passed. Coordinator independently verified 2026-12-26: diff 6f6e4b0..8d70b25 is exactly the 3 KQ lines verbatim vs ROUND_KP_REPORT.md proposal, full suite 188 passed in 88.49s. Report completed by coordinator from verified commit (same as Round KG-KP precedent).

## KR proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="135", shape="rect", at=kicad.Point(56.5, 48.0), size=(7.5, 6.2), net="SDA", net_number=101).size == (7.5, 6.2)
    assert kicad.KiCadLayer(168, "In131.Cu", "signal").name == "In131.Cu"
    assert kicad.Via(center=kicad.Point(53.0, -60.0), diameter_mm=6.6, net="SCL", net_number=100).net_number == 100
