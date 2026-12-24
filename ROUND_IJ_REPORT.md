# Round IJ Report

Baseline: `85f85e0`
Code commit: `4e2c5cc0651a89bb0ae9a8edf7d91cbdfef976b2` (`4e2c5cc`)

## Pinned values

- `Pad.at` for `Pad(id="74", shape="rect", at=Point(29.0, -23.0), size=(3.1, 1.8), net="SCL", net_number=65)` == `kicad.Point(29.0, -23.0)`
- `KiCadLayer(107, "In70.Cu", "signal").kind` == `"signal"`
- `Via(center=Point(26.0, 31.0), diameter_mm=3.6, net="SCL", net_number=65).net` == `"SCL"`

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: `11 passed in 0.79s`

## IK proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="75", shape="circle", at=kicad.Point(-29.5, 23.5), size=(3.1, 1.8), net="SDA", net_number=66).size == (3.1, 1.8)
assert kicad.KiCadLayer(108, "In71.Cu", "signal").id == 108
assert kicad.Via(center=kicad.Point(-26.5, 31.5), diameter_mm=3.65, net="SDA", net_number=66).center == kicad.Point(-26.5, 31.5)
```
