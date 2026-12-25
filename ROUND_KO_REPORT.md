# Round KO Report

- Baseline: 138a876
- Code commit: fcbcd27

## Pinned values

    assert kicad.Pad(id="132", shape="rect", at=kicad.Point(55.0, 46.5), size=(7.2, 5.9), net="SDA", net_number=98).size == (7.2, 5.9)
    assert kicad.KiCadLayer(165, "In128.Cu", "signal").name == "In128.Cu"
    assert kicad.Via(center=kicad.Point(51.5, -58.5), diameter_mm=6.45, net="SCL", net_number=97).net_number == 97

## Verification

First KO dispatch (pack2, 2026-12-25T15:28:25+00:00) died silently ~19s in with no edit and no commit. Coordinator re-dispatched only the unfinished KO step with the 3 lines inlined in the prompt and ls/git-status probing forbidden; retry rc=0, head=fcbcd27 (15:42:40+00:00), tests/test_kicad.py 11 passed. Coordinator independently verified: diff 138a876..fcbcd27 is exactly the 3 KO lines verbatim vs ROUND_KN_REPORT.md proposal, full suite 188 passed in 85.01s. KN files also synced to GitHub this run (push_github.py 15f44c1, ok=2 fail=0). Report completed by coordinator from verified commit (same as Round KG-KN precedent).

## KP proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="133", shape="rect", at=kicad.Point(55.5, 47.0), size=(7.3, 6.0), net="SDA", net_number=99).size == (7.3, 6.0)
    assert kicad.KiCadLayer(166, "In129.Cu", "signal").name == "In129.Cu"
    assert kicad.Via(center=kicad.Point(52.0, -59.0), diameter_mm=6.5, net="SCL", net_number=98).net_number == 98
