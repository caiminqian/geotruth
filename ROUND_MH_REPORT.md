# Round MH Report

- Baseline: 30ceea2
- Code commit: 573798decbca47975b22df8fe2540dda41cbdc13

## Pinned values

    assert kicad.Pad(id="177", shape="rect", at=kicad.Point(77.5, 69.0), size=(11.7, 10.4), net="SDA", net_number=143).size == (11.7, 10.4)
    assert kicad.KiCadLayer(210, "In173.Cu", "signal").name == "In173.Cu"
    assert kicad.Via(center=kicad.Point(74.5, -81.0), diameter_mm=8.7, net="SCL", net_number=142).net_number == 142

## Verification

tests/test_kicad.py: 11 passed. GitHub sync current up to 30ceea2
(push_github.py 8651f9c ok=2 fail=0); retry push_github.py 30ceea2
after this round.

## MI proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="178", shape="rect", at=kicad.Point(78.0, 69.5), size=(11.8, 10.5), net="SDA", net_number=144).size == (11.8, 10.5)
    assert kicad.KiCadLayer(211, "In174.Cu", "signal").name == "In174.Cu"
    assert kicad.Via(center=kicad.Point(75.0, -81.5), diameter_mm=8.75, net="SCL", net_number=143).net_number == 143
