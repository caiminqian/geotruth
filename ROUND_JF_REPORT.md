# Round JF Report

- Baseline: `cc961ae`
- Code commit: `ad9a4ca`

## Pinned values

    assert kicad.Pad(id="96", shape="rect", at=kicad.Point(38.5, 30.0), size=(4.0, 2.7), net="SCL", net_number=65).id == "96"
    assert kicad.KiCadLayer(129, "In92.Cu", "signal").id == 129
    assert kicad.Via(center=kicad.Point(-35.0, 41.5), diameter_mm=4.7, net="SDA", net_number=66).net == "SDA"

## Verification

mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed.

## JG proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="97", shape="circle", at=kicad.Point(-38.5, 30.0), size=(4.0, 2.7), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(130, "In93.Cu", "signal").name == "In93.Cu"
    assert kicad.Via(center=kicad.Point(35.0, 42.0), diameter_mm=4.75, net="SCL", net_number=65).center == kicad.Point(35.0, 42.0)
