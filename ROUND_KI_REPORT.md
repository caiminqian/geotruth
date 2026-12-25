# Round KI Report

- Baseline: aa33757
- Code commit: dbc3e43

## Pinned values

    assert kicad.Pad(id="126", shape="rect", at=kicad.Point(52.0, 43.5), size=(6.6, 5.3), net="SDA", net_number=92).size == (6.6, 5.3)
    assert kicad.KiCadLayer(159, "In122.Cu", "signal").name == "In122.Cu"
    assert kicad.Via(center=kicad.Point(48.5, -55.5), diameter_mm=6.15, net="SCL", net_number=91).net_number == 91

## Verification

Coordinator independent run: full suite 188 passed; tests/test_kicad.py 11 passed (per KI log).
Note: KI tail (report step) died with no rc line and no report; report completed by coordinator from verified commit dbc3e43 (same as Round KG/KH precedent).

## KJ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="127", shape="rect", at=kicad.Point(52.5, 44.0), size=(6.7, 5.4), net="SDA", net_number=93).size == (6.7, 5.4)
    assert kicad.KiCadLayer(160, "In123.Cu", "signal").name == "In123.Cu"
    assert kicad.Via(center=kicad.Point(49.0, -56.0), diameter_mm=6.2, net="SCL", net_number=92).net_number == 92
