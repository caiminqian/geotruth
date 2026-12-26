# Round MJ Report

- Baseline: b734407
- Code commit: 3388304

## Pinned values

    assert kicad.Pad(id="179", shape="rect", at=kicad.Point(78.5, 70.0), size=(11.9, 10.6), net="SDA", net_number=145).size == (11.9, 10.6)
    assert kicad.KiCadLayer(212, "In175.Cu", "signal").name == "In175.Cu"
    assert kicad.Via(center=kicad.Point(75.5, -82.0), diameter_mm=8.8, net="SCL", net_number=144).net_number == 144

## Verification

tests/test_kicad.py: 11 passed. GitHub sync current up to b734407
(push_github.py 2593512 ok=1 fail=0); retry push_github.py b734407
after this round.

## MK proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="180", shape="rect", at=kicad.Point(79.0, 70.5), size=(12.0, 10.7), net="SDA", net_number=146).size == (12.0, 10.7)
    assert kicad.KiCadLayer(213, "In176.Cu", "signal").name == "In176.Cu"
    assert kicad.Via(center=kicad.Point(76.0, -82.5), diameter_mm=8.85, net="SCL", net_number=145).net_number == 145
