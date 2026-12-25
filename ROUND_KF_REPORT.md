# Round KF Report

- Baseline: 719e790
- Code commit: f6da59b

## Pinned values

    assert kicad.Pad(id="123", shape="rect", at=kicad.Point(50.5, 42.0), size=(6.3, 5.0), net="SDA", net_number=89).size == (6.3, 5.0)
    assert kicad.KiCadLayer(156, "In119.Cu", "signal").name == "In119.Cu"
    assert kicad.Via(center=kicad.Point(47.0, -54.0), diameter_mm=6.0, net="SCL", net_number=88).net_number == 88

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed

## KG proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="124", shape="rect", at=kicad.Point(51.0, 42.5), size=(6.4, 5.1), net="SDA", net_number=90).size == (6.4, 5.1)
    assert kicad.KiCadLayer(157, "In120.Cu", "signal").name == "In120.Cu"
    assert kicad.Via(center=kicad.Point(47.5, -54.5), diameter_mm=6.05, net="SCL", net_number=89).net_number == 89
