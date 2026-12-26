# Round LU Report

- Baseline: 6a700d1
- Code commit: d1d4221

## Pinned values

    assert kicad.Pad(id="164", shape="rect", at=kicad.Point(71.0, 62.5), size=(10.4, 9.1), net="SDA", net_number=130).size == (10.4, 9.1)
    assert kicad.KiCadLayer(197, "In160.Cu", "signal").name == "In160.Cu"
    assert kicad.Via(center=kicad.Point(67.5, -74.5), diameter_mm=8.05, net="SCL", net_number=129).net_number == 129

## Verification

Coordinator independently verified the LU diff is exactly the
3 lines proposed in ROUND_LT_REPORT.md and reran
tests/test_kicad.py: 11 passed. Synced to GitHub
(ok=1 fail=0).

## LV proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="165", shape="rect", at=kicad.Point(71.5, 63.0), size=(10.5, 9.2), net="SDA", net_number=131).size == (10.5, 9.2)
    assert kicad.KiCadLayer(198, "In161.Cu", "signal").name == "In161.Cu"
    assert kicad.Via(center=kicad.Point(68.0, -75.0), diameter_mm=8.1, net="SCL", net_number=130).net_number == 130
