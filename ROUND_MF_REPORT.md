# Round MF Report

- Baseline: 9f57ca7
- Code commit: b2d2e65

## Pinned values

    assert kicad.Pad(id="175", shape="rect", at=kicad.Point(76.5, 68.0), size=(11.5, 10.2), net="SDA", net_number=141).size == (11.5, 10.2)
    assert kicad.KiCadLayer(208, "In171.Cu", "signal").name == "In171.Cu"
    assert kicad.Via(center=kicad.Point(73.0, -80.0), diameter_mm=8.6, net="SCL", net_number=140).net_number == 140

## Verification

tests/test_kicad.py: 11 passed. GitHub sync current up to 9f57ca7
(push_github.py a773355 ok=1 fail=0); retry push_github.py 9f57ca7
after this round.

## MG proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="176", shape="rect", at=kicad.Point(77.0, 68.5), size=(11.6, 10.3), net="SDA", net_number=142).size == (11.6, 10.3)
    assert kicad.KiCadLayer(209, "In172.Cu", "signal").name == "In172.Cu"
    assert kicad.Via(center=kicad.Point(74.0, -80.5), diameter_mm=8.65, net="SCL", net_number=141).net_number == 141
