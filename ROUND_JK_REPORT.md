# Round JK Report

- Baseline: 37efde2
- Code commit: 16968a7

## Pinned assertions

assert kicad.Pad(id="102", shape="rect", at=kicad.Point(40.0, 31.5), size=(4.2, 2.9), net="SDA", net_number=68).size == (4.2, 2.9)
assert kicad.KiCadLayer(135, "In98.Cu", "signal").name == "In98.Cu"
assert kicad.Via(center=kicad.Point(36.5, -43.5), diameter_mm=4.95, net="SCL", net_number=67).net_number == 67

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed

## JL proposal (copy verbatim, do not apply)

assert kicad.Pad(id="103", shape="rect", at=kicad.Point(40.5, 32.0), size=(4.3, 3.0), net="SDA", net_number=69).size == (4.3, 3.0)
assert kicad.KiCadLayer(136, "In99.Cu", "signal").name == "In99.Cu"
assert kicad.Via(center=kicad.Point(37.0, -44.0), diameter_mm=5.0, net="SCL", net_number=68).net_number == 68
