# Round LM Report

- Baseline: 5fcde68
- Code commit: 44043ca

## Pinned values

    assert kicad.Pad(id="156", shape="rect", at=kicad.Point(67.0, 58.5), size=(9.6, 8.3), net="SDA", net_number=122).size == (9.6, 8.3)
    assert kicad.KiCadLayer(189, "In152.Cu", "signal").name == "In152.Cu"
    assert kicad.Via(center=kicad.Point(63.5, -70.5), diameter_mm=7.65, net="SCL", net_number=121).net_number == 121

## Verification

LM main process died after the edit, before its own test run/commit
(wrapper log has start line only, no rc line; edit present
uncommitted). Coordinator independently verified the uncommitted
diff is exactly the 3 LM lines verbatim vs ROUND_LL_REPORT.md
proposal, reran tests/test_kicad.py: 11 passed (2026-12-26 06:55
CST check), and committed as 44043ca. This report was written by
the coordinator.

## LN proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="157", shape="rect", at=kicad.Point(67.5, 59.0), size=(9.7, 8.4), net="SDA", net_number=123).size == (9.7, 8.4)
    assert kicad.KiCadLayer(190, "In153.Cu", "signal").name == "In153.Cu"
    assert kicad.Via(center=kicad.Point(64.0, -71.0), diameter_mm=7.7, net="SCL", net_number=122).net_number == 122
