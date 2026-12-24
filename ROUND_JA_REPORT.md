# Round JA Report

- Baseline commit: `6e1f49f`
- Code commit: `4cf41ae` (tests/test_kicad.py only)

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `Pad(id="91", shape="circle", at=Point(-37.5, 29.0), size=(3.9, 2.6), net="SDA", net_number=66).shape == "circle"`
- `KiCadLayer(124, "In87.Cu", "signal").name == "In87.Cu"`
- `Via(center=Point(34.0, 39.0), diameter_mm=4.45, net="SCL", net_number=65).center == Point(34.0, 39.0)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.73s`

## JB proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="92", shape="rect", at=kicad.Point(38.0, -29.5), size=(3.9, 2.6), net="SCL", net_number=65).at == kicad.Point(38.0, -29.5)
assert kicad.KiCadLayer(125, "In88.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-34.5, 39.5), diameter_mm=4.5, net="SDA", net_number=66).diameter_mm == 4.5
```
