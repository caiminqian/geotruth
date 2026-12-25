# Round JQ Report

- Baseline: cc35287
- Code commit: 33e5a4f

## Pinned values

    assert kicad.Pad(id="108", shape="rect", at=kicad.Point(43.0, 34.5), size=(4.8, 3.5), net="SDA", net_number=74).size == (4.8, 3.5)
    assert kicad.KiCadLayer(141, "In104.Cu", "signal").name == "In104.Cu"
    assert kicad.Via(center=kicad.Point(39.5, -46.5), diameter_mm=5.25, net="SCL", net_number=73).net_number == 73

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed in 0.71s

## JR proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="109", shape="rect", at=kicad.Point(43.5, 35.0), size=(4.9, 3.6), net="SDA", net_number=75).size == (4.9, 3.6)
    assert kicad.KiCadLayer(142, "In105.Cu", "signal").name == "In105.Cu"
    assert kicad.Via(center=kicad.Point(40.0, -47.0), diameter_mm=5.3, net="SCL", net_number=74).net_number == 74
