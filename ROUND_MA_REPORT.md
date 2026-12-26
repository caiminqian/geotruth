# Round MA Report

- Baseline: c8a438d
- Code commit: e993338

## Pinned values

    assert kicad.Pad(id="170", shape="rect", at=kicad.Point(74.0, 65.5), size=(11.0, 9.7), net="SDA", net_number=136).size == (11.0, 9.7)
    assert kicad.KiCadLayer(203, "In166.Cu", "signal").name == "In166.Cu"
    assert kicad.Via(center=kicad.Point(70.5, -77.5), diameter_mm=8.35, net="SCL", net_number=135).net_number == 135

## Verification

Coordinator independently verified the MA diff is exactly the
3 lines proposed in ROUND_LZ_REPORT.md and reran
tests/test_kicad.py: 11 passed. Synced to GitHub
(ok=1 fail=0).

## MB proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="171", shape="rect", at=kicad.Point(74.5, 66.0), size=(11.1, 9.8), net="SDA", net_number=137).size == (11.1, 9.8)
    assert kicad.KiCadLayer(204, "In167.Cu", "signal").name == "In167.Cu"
    assert kicad.Via(center=kicad.Point(71.0, -78.0), diameter_mm=8.4, net="SCL", net_number=136).net_number == 136
