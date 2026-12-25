# Round LI Report

- Baseline: 7a13688
- Code commit: e32747b

## Pinned values

    assert kicad.Pad(id="152", shape="rect", at=kicad.Point(65.0, 56.5), size=(9.2, 7.9), net="SDA", net_number=118).size == (9.2, 7.9)
    assert kicad.KiCadLayer(185, "In148.Cu", "signal").name == "In148.Cu"
    assert kicad.Via(center=kicad.Point(61.5, -68.5), diameter_mm=7.45, net="SCL", net_number=117).net_number == 117

## Verification

LI main process rc=0 head=e32747b on 2026-12-25 21:43 UTC.
Coordinator independently verified diff vs 7a13688 is exactly the
3 LI lines verbatim vs ROUND_LH_REPORT.md proposal and reran
tests/test_kicad.py: 11 passed (2026-12-26 05:55 CST check).
This report was written by the coordinator.

## LJ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="153", shape="rect", at=kicad.Point(65.5, 57.0), size=(9.3, 8.0), net="SDA", net_number=119).size == (9.3, 8.0)
    assert kicad.KiCadLayer(186, "In149.Cu", "signal").name == "In149.Cu"
    assert kicad.Via(center=kicad.Point(62.0, -69.0), diameter_mm=7.5, net="SCL", net_number=118).net_number == 118
