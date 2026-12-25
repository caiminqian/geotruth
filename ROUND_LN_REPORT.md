# Round LN Report

- Baseline: 5447a9b
- Code commit: d66f413

## Pinned values

    assert kicad.Pad(id="157", shape="rect", at=kicad.Point(67.5, 59.0), size=(9.7, 8.4), net="SDA", net_number=123).size == (9.7, 8.4)
    assert kicad.KiCadLayer(190, "In153.Cu", "signal").name == "In153.Cu"
    assert kicad.Via(center=kicad.Point(64.0, -71.0), diameter_mm=7.7, net="SCL", net_number=122).net_number == 122

## Verification

LN main process died after its own test run (11 passed in
opencode-round-ln.log), before commit (wrapper log has start line
only, no rc line; no live process at 2026-12-26 07:10 CST check).
Coordinator independently verified the uncommitted diff is exactly
the 3 LN lines verbatim vs ROUND_LM_REPORT.md proposal, reran
tests/test_kicad.py: 11 passed, and committed as d66f413. This
report was written by the coordinator.

## LO proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="158", shape="rect", at=kicad.Point(68.0, 59.5), size=(9.8, 8.5), net="SDA", net_number=124).size == (9.8, 8.5)
    assert kicad.KiCadLayer(191, "In154.Cu", "signal").name == "In154.Cu"
    assert kicad.Via(center=kicad.Point(64.5, -71.5), diameter_mm=7.75, net="SCL", net_number=123).net_number == 123
