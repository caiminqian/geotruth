# Round LV Report

- Baseline: 7413d27
- Code commit: 606bb25

## Pinned values

    assert kicad.Pad(id="165", shape="rect", at=kicad.Point(71.5, 63.0), size=(10.5, 9.2), net="SDA", net_number=131).size == (10.5, 9.2)
    assert kicad.KiCadLayer(198, "In161.Cu", "signal").name == "In161.Cu"
    assert kicad.Via(center=kicad.Point(68.0, -75.0), diameter_mm=8.1, net="SCL", net_number=130).net_number == 130

## Verification

Coordinator independently verified the LV diff is exactly the
3 lines proposed in ROUND_LU_REPORT.md and reran
tests/test_kicad.py: 11 passed. Synced to GitHub
(ok=1 fail=0).

## LW proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="166", shape="rect", at=kicad.Point(72.0, 63.5), size=(10.6, 9.3), net="SDA", net_number=132).size == (10.6, 9.3)
    assert kicad.KiCadLayer(199, "In162.Cu", "signal").name == "In162.Cu"
    assert kicad.Via(center=kicad.Point(68.5, -75.5), diameter_mm=8.15, net="SCL", net_number=131).net_number == 131
