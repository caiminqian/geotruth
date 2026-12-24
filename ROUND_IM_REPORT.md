# Round IM Report

- Baseline: f9199ad
- Code commit: 7aff4ae2188a8ade462d4eaf7920eb72f06e9067

## Pinned values

```python
assert kicad.Pad(id="77", shape="circle", at=kicad.Point(-30.5, 24.0), size=(3.2, 1.9), net="SDA", net_number=66).at == kicad.Point(-30.5, 24.0)
assert kicad.KiCadLayer(110, "In73.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-27.5, 32.5), diameter_mm=3.75, net="SDA", net_number=66).net == "SDA"
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.39s`.

## IN proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="78", shape="rect", at=kicad.Point(31.0, -24.0), size=(3.3, 2.0), net="SCL", net_number=65).size == (3.3, 2.0)
assert kicad.KiCadLayer(111, "In74.Cu", "signal").id == 111
assert kicad.Via(center=kicad.Point(28.0, 33.0), diameter_mm=3.8, net="SCL", net_number=65).center == kicad.Point(28.0, 33.0)
```
