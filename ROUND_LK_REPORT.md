# Round LK Report

- Baseline: 02af8b5
- Code commit: 69b98b9

## Pinned values

    assert kicad.Pad(id="154", shape="rect", at=kicad.Point(66.0, 57.5), size=(9.4, 8.1), net="SDA", net_number=120).size == (9.4, 8.1)
    assert kicad.KiCadLayer(187, "In150.Cu", "signal").name == "In150.Cu"
    assert kicad.Via(center=kicad.Point(62.5, -69.5), diameter_mm=7.55, net="SCL", net_number=119).net_number == 119

## Verification

LK main process died after the edit and its own 11-passed run
(socket connection closed unexpectedly; wrapper log has start line
only, no rc line; edit present uncommitted). Coordinator
independently verified the uncommitted diff is exactly the 3 LK
lines verbatim vs ROUND_LJ_REPORT.md proposal, reran
tests/test_kicad.py: 11 passed (2026-12-26 06:25 CST check), and
committed as 69b98b9. This report was written by the coordinator.

## LL proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="155", shape="rect", at=kicad.Point(66.5, 58.0), size=(9.5, 8.2), net="SDA", net_number=121).size == (9.5, 8.2)
    assert kicad.KiCadLayer(188, "In151.Cu", "signal").name == "In151.Cu"
    assert kicad.Via(center=kicad.Point(63.0, -70.0), diameter_mm=7.6, net="SCL", net_number=120).net_number == 120
