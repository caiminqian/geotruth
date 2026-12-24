# Round HV Report

- Baseline: `e7093bb`
- Code commit: `3f0b35a` (`test(kicad): pin Pad net, inner copper layer id and Via center exactly`)

## Pinned values (`tests/test_kicad.py`, `test_parse_inventory_counts`)

- `Pad(id="60", shape="rect", at=Point(25.0, -19.5), size=(2.3, 1.0), net="SCL", net_number=57)` - `.net == "SCL"`
- `KiCadLayer(93, "In56.Cu", "signal")` - `.id == 93`
- `Via(center=Point(22.0, 25.5), diameter_mm=2.9, net="SCL", net_number=57)` - `.center == Point(22.0, 25.5)`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed` (coordinator re-ran independently: 11 passed in 0.21s)

## HW proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="61", shape="circle", at=kicad.Point(-25.0, 20.0), size=(2.3, 1.1), net="SDA", net_number=58).at == kicad.Point(-25.0, 20.0)
    assert kicad.KiCadLayer(94, "In57.Cu", "signal").name == "In57.Cu"
    assert kicad.Via(center=kicad.Point(-22.0, 26.0), diameter_mm=2.95, net="SDA", net_number=58).diameter_mm == 2.95
```
