# Round MG Report

- Baseline: 8651f9c
- Code commit: 3260d822ca7992813aa06a6037ac618adde86328

## Pinned values

    assert kicad.Pad(id="176", shape="rect", at=kicad.Point(77.0, 68.5), size=(11.6, 10.3), net="SDA", net_number=142).size == (11.6, 10.3)
    assert kicad.KiCadLayer(209, "In172.Cu", "signal").name == "In172.Cu"
    assert kicad.Via(center=kicad.Point(74.0, -80.5), diameter_mm=8.65, net="SCL", net_number=141).net_number == 141

## Verification

tests/test_kicad.py: 11 passed. GitHub sync current up to 8651f9c
(push_github.py 9f57ca7 ok=2 fail=0); retry push_github.py 8651f9c
after this round.

## MH proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="177", shape="rect", at=kicad.Point(77.5, 69.0), size=(11.7, 10.4), net="SDA", net_number=143).size == (11.7, 10.4)
    assert kicad.KiCadLayer(210, "In173.Cu", "signal").name == "In173.Cu"
    assert kicad.Via(center=kicad.Point(74.5, -81.0), diameter_mm=8.7, net="SCL", net_number=142).net_number == 142
