# Round KR Report

- Baseline: f72f738
- Code commit: 0e010a0

## Pinned values

    assert kicad.Pad(id="135", shape="rect", at=kicad.Point(56.5, 48.0), size=(7.5, 6.2), net="SDA", net_number=101).size == (7.5, 6.2)
    assert kicad.KiCadLayer(168, "In131.Cu", "signal").name == "In131.Cu"
    assert kicad.Via(center=kicad.Point(53.0, -60.0), diameter_mm=6.6, net="SCL", net_number=100).net_number == 100

## Verification

KR main dispatch (pack2, 2026-12-25T16:28:29+00:00) applied the 3 lines then died with sandbox restart 16:33Z, before test/commit. Coordinator verified diff vs f72f738 is exactly the 3 KR lines verbatim vs ROUND_KQ_REPORT.md proposal, tests/test_kicad.py 11 passed; kr-tail redispatch (16:41:29+00:00) rc=0, head=0e010a0. Coordinator independently verified full suite 188 passed in 80.49s. Report completed by coordinator from verified commit (same as Round KG-KQ precedent).

## KS proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="136", shape="rect", at=kicad.Point(57.0, 48.5), size=(7.6, 6.3), net="SDA", net_number=102).size == (7.6, 6.3)
    assert kicad.KiCadLayer(169, "In132.Cu", "signal").name == "In132.Cu"
    assert kicad.Via(center=kicad.Point(53.5, -60.5), diameter_mm=6.65, net="SCL", net_number=101).net_number == 101
