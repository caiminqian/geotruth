# Round LW Report

- Baseline: ee78ace
- Code commit: f84a962

## Pinned values

    assert kicad.Pad(id="166", shape="rect", at=kicad.Point(72.0, 63.5), size=(10.6, 9.3), net="SDA", net_number=132).size == (10.6, 9.3)
    assert kicad.KiCadLayer(199, "In162.Cu", "signal").name == "In162.Cu"
    assert kicad.Via(center=kicad.Point(68.5, -75.5), diameter_mm=8.15, net="SCL", net_number=131).net_number == 131

## Verification

Coordinator independently verified the LW diff is exactly the
3 lines proposed in ROUND_LV_REPORT.md and reran
tests/test_kicad.py: 11 passed. Synced to GitHub
(ok=1 fail=0). Note: the first LW process died after the
edit, before test/commit; a retry dispatched only the
unfinished commit step and landed f84a962.

## LX proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="167", shape="rect", at=kicad.Point(72.5, 64.0), size=(10.7, 9.4), net="SDA", net_number=133).size == (10.7, 9.4)
    assert kicad.KiCadLayer(200, "In163.Cu", "signal").name == "In163.Cu"
    assert kicad.Via(center=kicad.Point(69.0, -76.0), diameter_mm=8.2, net="SCL", net_number=132).net_number == 132
