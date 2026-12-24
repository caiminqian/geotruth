# Round IZ Report

- Baseline: `27943d6`
- Code commit: `4a90335a50a1329093f3ddeeeb94e1a120769955`

## Pinned values

- `kicad.Pad(id="90", shape="rect", at=kicad.Point(37.0, -29.0), size=(3.8, 2.5), net="SCL", net_number=65).size == (3.8, 2.5)`
- `kicad.KiCadLayer(123, "In86.Cu", "signal").id == 123`
- `kicad.Via(center=kicad.Point(-33.5, 38.5), diameter_mm=4.4, net="SDA", net_number=66).net == "SDA"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.72s.

## JA proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="91", shape="circle", at=kicad.Point(-37.5, 29.0), size=(3.9, 2.6), net="SDA", net_number=66).shape == "circle"
assert kicad.KiCadLayer(124, "In87.Cu", "signal").name == "In87.Cu"
assert kicad.Via(center=kicad.Point(34.0, 39.0), diameter_mm=4.45, net="SCL", net_number=65).center == kicad.Point(34.0, 39.0)
```
