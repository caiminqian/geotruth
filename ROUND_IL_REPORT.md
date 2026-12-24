# Round IL Report

- Baseline: 3d554c3
- Code commit: bd582246bb5425b86e3ada0d78f16343724fce86

## Pinned values

- `Pad(id="76", shape="rect", at=Point(30.0, -23.5), size=(3.2, 1.9), net="SCL", net_number=65).shape == "rect"`
- `KiCadLayer(109, "In72.Cu", "signal").name == "In72.Cu"`
- `Via(center=Point(27.0, 32.0), diameter_mm=3.7, net="SCL", net_number=65).diameter_mm == 3.7`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.67s`.

## IM proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="77", shape="circle", at=kicad.Point(-30.5, 24.0), size=(3.2, 1.9), net="SDA", net_number=66).at == kicad.Point(-30.5, 24.0)
assert kicad.KiCadLayer(110, "In73.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-27.5, 32.5), diameter_mm=3.75, net="SDA", net_number=66).net == "SDA"
```
