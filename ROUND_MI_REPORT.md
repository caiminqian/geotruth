# Round MI Report

- Baseline: 689adc4
- Code commit: 2593512

## Pinned values

    assert kicad.Pad(id="178", shape="rect", at=kicad.Point(78.0, 69.5), size=(11.8, 10.5), net="SDA", net_number=144).size == (11.8, 10.5)
    assert kicad.KiCadLayer(211, "In174.Cu", "signal").name == "In174.Cu"
    assert kicad.Via(center=kicad.Point(75.0, -81.5), diameter_mm=8.75, net="SCL", net_number=143).net_number == 143

## Verification

tests/test_kicad.py: 11 passed. GitHub sync current up to 2593512
(push_github.py 689adc4 ok=1 fail=0); this report file pending sync,
retry push_github.py 2593512 after this round.

## MJ proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="179", shape="rect", at=kicad.Point(78.5, 70.0), size=(11.9, 10.6), net="SDA", net_number=145).size == (11.9, 10.6)
    assert kicad.KiCadLayer(212, "In175.Cu", "signal").name == "In175.Cu"
    assert kicad.Via(center=kicad.Point(75.5, -82.0), diameter_mm=8.8, net="SCL", net_number=144).net_number == 144
