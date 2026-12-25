# Round KH Report

- Baseline: 3943cdc
- Code commit: 2930153

## Pinned values

    assert kicad.Pad(id="125", shape="rect", at=kicad.Point(51.5, 43.0), size=(6.5, 5.2), net="SDA", net_number=91).size == (6.5, 5.2)
    assert kicad.KiCadLayer(158, "In121.Cu", "signal").name == "In121.Cu"
    assert kicad.Via(center=kicad.Point(48.0, -55.0), diameter_mm=6.1, net="SCL", net_number=90).net_number == 90

## Verification

Coordinator independent run: full suite 188 passed; tests/test_kicad.py 11 passed.
Note: KH tail attempts 1-3 died (huge git status dump; socket closed; truncated after Glob), no report; report completed by coordinator from verified commit 2930153 (same as Round KG precedent).

## KI proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="126", shape="rect", at=kicad.Point(52.0, 43.5), size=(6.6, 5.3), net="SDA", net_number=92).size == (6.6, 5.3)
    assert kicad.KiCadLayer(159, "In122.Cu", "signal").name == "In122.Cu"
    assert kicad.Via(center=kicad.Point(48.5, -55.5), diameter_mm=6.15, net="SCL", net_number=91).net_number == 91
