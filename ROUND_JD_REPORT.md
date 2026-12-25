# Round JD Report

- Baseline: `b4e97df`
- Code commit: `b1d7fd8`

## Pinned values

The three assert lines already present in `tests/test_kicad.py`:

- `assert kicad.Pad(id="94", shape="rect", at=kicad.Point(38.5, -30.0), size=(4.0, 2.7), net="SCL", net_number=65).net == "SCL"`
- `assert kicad.KiCadLayer(127, "In90.Cu", "signal").name == "In90.Cu"`
- `assert kicad.Via(center=kicad.Point(-35.0, 40.5), diameter_mm=4.6, net="SDA", net_number=66).center == kicad.Point(-35.0, 40.5)`
## Verification

mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed.

## JE proposal (copy verbatim, do not apply)

    assert kicad.Pad(id=\"95\", shape=\"circle\", at=kicad.Point(-38.5, -30.0), size=(4.0, 2.7), net=\"SDA\", net_number=66).net_number == 66
    assert kicad.KiCadLayer(128, \"In91.Cu\", \"signal\").kind == \"signal\"
    assert kicad.Via(center=kicad.Point(35.0, 41.0), diameter_mm=4.65, net=\"SCL\", net_number=65).diameter_mm == 4.65
