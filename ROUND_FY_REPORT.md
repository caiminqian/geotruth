# Round FY Report

- Baseline: `b1fd2bc`
- Code commit: `337a2b3`

## Pinned values

Added three assertions to `test_parse_inventory_counts` in `tests/test_kicad.py`:

- `Pad(id="11", shape="oval", at=Point(-1.5, 2.25), size=(0.7, 1.1), net="SCL", net_number=8).net_number == 8`
- `KiCadLayer(44, "In7.Cu", "signal").name == "In7.Cu"`
- `Via(center=Point(-8.0, -1.5), diameter_mm=0.65, net="SCL", net_number=8).diameter_mm == 0.65`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 1.72s`

## FZ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="12", shape="circle", at=kicad.Point(3.25, -1.75), size=(0.9, 0.9), net="SDA", net_number=9).number == "12"
assert kicad.KiCadLayer(45, "In8.Cu", "signal").is_copper is True
assert kicad.Via(center=kicad.Point(5.5, 4.5), diameter_mm=0.75, net="SDA", net_number=9).net == "SDA"
```
