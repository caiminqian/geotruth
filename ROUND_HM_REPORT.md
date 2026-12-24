# Round HM Report

- Baseline: `205c372`
- Code commit: `37f57c1`

## Pinned values

- `Pad(id="51", shape="circle", at=Point(-22.0, 16.5), size=(1.5, 0.8), net="SDA", net_number=48).size == (1.5, 0.8)`
- `KiCadLayer(84, "In47.Cu", "signal").id == 84`
- `Via(center=Point(18.5, -22.5), diameter_mm=2.45, net="SDA", net_number=48).center == Point(18.5, -22.5)`

Verification:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.52s`

## HN proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="52", shape="rect", at=kicad.Point(22.5, 17.0), size=(1.6, 0.9), net="SCL", net_number=49).net == "SCL"
assert kicad.KiCadLayer(85, "In48.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-19.0, 23.0), diameter_mm=2.5, net="SCL", net_number=49).diameter_mm == 2.5
```
