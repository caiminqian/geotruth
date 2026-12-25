# Round KN Report

- Baseline: 15f44c1
- Code commit: 45d3738

## Pinned values

    assert kicad.Pad(id="131", shape="rect", at=kicad.Point(54.5, 46.0), size=(7.1, 5.8), net="SDA", net_number=97).size == (7.1, 5.8)
    assert kicad.KiCadLayer(164, "In127.Cu", "signal").name == "In127.Cu"
    assert kicad.Via(center=kicad.Point(51.0, -58.0), diameter_mm=6.4, net="SCL", net_number=96).net_number == 96

## Verification

KN main step (pack2) applied the 3 KN assert lines verbatim after the KM lines, tests/test_kicad.py 11 passed, committed 45d3738, rc=0 (wrapper log 2026-12-25T15:16:26+00:00), no report written in that step. Coordinator independently verified: diff 15f44c1..45d3738 is exactly the 3 KN lines verbatim vs ROUND_KM_REPORT.md proposal, full suite 188 passed in 84.72s. Report completed by coordinator from verified commit (same as Round KG-KM precedent).

## KO proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="132", shape="rect", at=kicad.Point(55.0, 46.5), size=(7.2, 5.9), net="SDA", net_number=98).size == (7.2, 5.9)
    assert kicad.KiCadLayer(165, "In128.Cu", "signal").name == "In128.Cu"
    assert kicad.Via(center=kicad.Point(51.5, -58.5), diameter_mm=6.45, net="SCL", net_number=97).net_number == 97
