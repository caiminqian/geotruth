# Round LZ Report

- Baseline: b711059
- Code commit: fa4a5d2

## Pinned values

    assert kicad.Pad(id="169", shape="rect", at=kicad.Point(73.5, 65.0), size=(10.9, 9.6), net="SDA", net_number=135).size == (10.9, 9.6)
    assert kicad.KiCadLayer(202, "In165.Cu", "signal").name == "In165.Cu"
    assert kicad.Via(center=kicad.Point(70.0, -77.0), diameter_mm=8.3, net="SCL", net_number=134).net_number == 134

## Verification

Coordinator independently verified the LZ diff is exactly the
3 lines proposed in ROUND_LY_REPORT.md and reran
tests/test_kicad.py: 11 passed. Synced to GitHub
(ok=1 fail=0).

## MA proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="170", shape="rect", at=kicad.Point(74.0, 65.5), size=(11.0, 9.7), net="SDA", net_number=136).size == (11.0, 9.7)
    assert kicad.KiCadLayer(203, "In166.Cu", "signal").name == "In166.Cu"
    assert kicad.Via(center=kicad.Point(70.5, -77.5), diameter_mm=8.35, net="SCL", net_number=135).net_number == 135
