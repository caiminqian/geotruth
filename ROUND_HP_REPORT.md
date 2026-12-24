# Round HP Report

- Baseline: `153ddc6`
- Code commit: `e654986` (tests/test_kicad.py)

## Pinned values

Added 3 asserts to `test_parse_inventory_counts` in `tests/test_kicad.py`:

```python
assert kicad.Pad(id="54", shape="circle", at=kicad.Point(23.0, 18.0), size=(1.8, 0.9), net="SCL", net_number=51).at == kicad.Point(23.0, 18.0)
assert kicad.KiCadLayer(87, "In50.Cu", "signal").id == 87
assert kicad.Via(center=kicad.Point(20.0, -24.0), diameter_mm=2.6, net="SCL", net_number=51).center == kicad.Point(20.0, -24.0)
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.51s`

## HQ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="55", shape="rect", at=kicad.Point(-23.5, 18.5), size=(1.9, 0.9), net="SDA", net_number=52).size == (1.9, 0.9)
assert kicad.KiCadLayer(88, "In51.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-20.5, 24.5), diameter_mm=2.65, net="SDA", net_number=52).diameter_mm == 2.65
```
