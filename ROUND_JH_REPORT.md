# Round JH Report

- Baseline: `d28ae0a`
- Code commit: `a232e77`

## Pinned values

    assert kicad.Pad(id="99", shape="oval", at=kicad.Point(-38.5, -30.0), size=(4.0, 2.7), net="SCL", net_number=65).at == kicad.Point(-38.5, -30.0)
    assert kicad.KiCadLayer(132, "In95.Cu", "signal").id == 132
    assert kicad.Via(center=kicad.Point(-35.0, 42.5), diameter_mm=4.8, net="SDA", net_number=66).net == "SDA"

## Verification

mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed. Round JG independently re-verified before this round: 11 passed.

## JI proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="100", shape="rect", at=kicad.Point(39.0, 30.5), size=(4.0, 2.7), net="SDA", net_number=66).size == (4.0, 2.7)
    assert kicad.KiCadLayer(133, "In96.Cu", "signal").name == "In96.Cu"
    assert kicad.Via(center=kicad.Point(35.5, -42.5), diameter_mm=4.85, net="SCL", net_number=65).net_number == 65
