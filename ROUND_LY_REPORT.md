# Round LY Report

- Baseline: 4332103

## Pinned values

    assert kicad.Pad(id="168", shape="rect", at=kicad.Point(73.0, 64.5), size=(10.8, 9.5), net="SDA", net_number=134).size == (10.8, 9.5)
    assert kicad.KiCadLayer(201, "In164.Cu", "signal").name == "In164.Cu"
    assert kicad.Via(center=kicad.Point(69.5, -76.5), diameter_mm=8.25, net="SCL", net_number=133).net_number == 133

## Verification

Coordinator independently verified the LY diff is exactly the
3 lines proposed in ROUND_LX_REPORT.md and reran
tests/test_kicad.py: 11 passed. Note: the LY process exited
after the edit without a wrapper rc line; only the unfinished
commit and report steps were dispatched here.

## LZ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="169", shape="rect", at=kicad.Point(73.5, 65.0), size=(10.9, 9.6), net="SDA", net_number=135).size == (10.9, 9.6)
    assert kicad.KiCadLayer(202, "In165.Cu", "signal").name == "In165.Cu"
    assert kicad.Via(center=kicad.Point(70.0, -77.0), diameter_mm=8.3, net="SCL", net_number=134).net_number == 134
