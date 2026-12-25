# Round KP Report

- Baseline: 4375685
- Code commit: 73dcf54

## Pinned values

    assert kicad.Pad(id="133", shape="rect", at=kicad.Point(55.5, 47.0), size=(7.3, 6.0), net="SDA", net_number=99).size == (7.3, 6.0)
    assert kicad.KiCadLayer(166, "In129.Cu", "signal").name == "In129.Cu"
    assert kicad.Via(center=kicad.Point(52.0, -59.0), diameter_mm=6.5, net="SCL", net_number=98).net_number == 98

## Verification

KP dispatch (pack2, 2026-12-25T15:45:41+00:00) rc=0, head=73dcf54 (15:47:31+00:00), tests/test_kicad.py 11 passed. Coordinator independently verified: diff 4375685..73dcf54 is exactly the 3 KP lines verbatim vs ROUND_KO_REPORT.md proposal, full suite 188 passed in 82.12s. KO+KP files synced to GitHub this run (push_github.py fcbcd27). Report completed by coordinator from verified commit (same as Round KG-KO precedent).

## KQ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="134", shape="rect", at=kicad.Point(56.0, 47.5), size=(7.4, 6.1), net="SDA", net_number=100).size == (7.4, 6.1)
    assert kicad.KiCadLayer(167, "In130.Cu", "signal").name == "In130.Cu"
    assert kicad.Via(center=kicad.Point(52.5, -59.5), diameter_mm=6.55, net="SCL", net_number=99).net_number == 99
