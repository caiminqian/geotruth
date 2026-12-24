# GeoTruth Round IR Report

- Baseline: `51c5765`
- Code commit: `41cc7a8`

## Pinned values

- `kicad.Pad(id="82", shape="rect", at=kicad.Point(33.0, -26.0), size=(3.5, 2.2), net="SCL", net_number=65).shape == "rect"`
- `kicad.KiCadLayer(115, "In78.Cu", "signal").name == "In78.Cu"`
- `kicad.Via(center=kicad.Point(-30.0, 35.0), diameter_mm=4.0, net="SDA", net_number=66).diameter_mm == 4.0`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.60s`

## IS proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="83", shape="circle", at=kicad.Point(-33.5, 26.5), size=(3.5, 2.2), net="SDA", net_number=66).at == kicad.Point(-33.5, 26.5)
assert kicad.KiCadLayer(116, "In79.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(30.5, 35.5), diameter_mm=4.05, net="SCL", net_number=65).net == "SCL"
```
