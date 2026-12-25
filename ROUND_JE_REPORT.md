# Round JE Report

- Baseline: `2a98d8e`
- Code commit: `71aab2f`

## Pinned values

    assert kicad.Pad(id="95", shape="circle", at=kicad.Point(-38.5, -30.0), size=(4.0, 2.7), net="SDA", net_number=66).net_number == 66
    assert kicad.KiCadLayer(128, "In91.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(35.0, 41.0), diameter_mm=4.65, net="SCL", net_number=65).diameter_mm == 4.65

## Verification

mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed.

## JF proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="96", shape="rect", at=kicad.Point(38.5, 30.0), size=(4.0, 2.7), net="SCL", net_number=65).id == "96"
    assert kicad.KiCadLayer(129, "In92.Cu", "signal").id == 129
    assert kicad.Via(center=kicad.Point(-35.0, 41.5), diameter_mm=4.7, net="SDA", net_number=66).net == "SDA"
