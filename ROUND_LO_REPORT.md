# Round LO Report

- Baseline: 8ebf3f0
- Code commit: 173aa8a

## Pinned values

    assert kicad.Pad(id="158", shape="rect", at=kicad.Point(68.0, 59.5), size=(9.8, 8.5), net="SDA", net_number=124).size == (9.8, 8.5)
    assert kicad.KiCadLayer(191, "In154.Cu", "signal").name == "In154.Cu"
    assert kicad.Via(center=kicad.Point(64.5, -71.5), diameter_mm=7.75, net="SCL", net_number=123).net_number == 123

## Verification

LO process completed rc=0 (wrapper log 2026-12-25T23:12:54Z,
head=173aa8a). Coordinator independently checked git diff
8ebf3f0..HEAD is exactly the 3 LO lines verbatim vs
ROUND_LN_REPORT.md proposal, reran tests/test_kicad.py:
11 passed. This report was written by the coordinator.

## LP proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="159", shape="rect", at=kicad.Point(68.5, 60.0), size=(9.9, 8.6), net="SDA", net_number=125).size == (9.9, 8.6)
    assert kicad.KiCadLayer(192, "In155.Cu", "signal").name == "In155.Cu"
    assert kicad.Via(center=kicad.Point(65.0, -72.0), diameter_mm=7.8, net="SCL", net_number=124).net_number == 124
