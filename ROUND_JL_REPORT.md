# Round JL Report

Baseline: 4370b91
Code commit: f2d7d15

## Pinned values

In `tests/test_kicad.py::test_parse_inventory_counts` (inside `test_parse_inventory_counts`):

- `Pad(id="103", shape="rect", at=Point(40.5, 32.0), size=(4.3, 3.0), net="SDA", net_number=69)` pins `.size == (4.3, 3.0)`
- `KiCadLayer(136, "In99.Cu", "signal")` pins `.name == "In99.Cu"`
- `Via(center=Point(37.0, -44.0), diameter_mm=5.0, net="SCL", net_number=68)` pins `.net_number == 68`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.73s

## JM proposal (copy verbatim, do not apply)

```
assert kicad.Pad(id="104", shape="rect", at=kicad.Point(41.0, 32.5), size=(4.4, 3.1), net="SDA", net_number=70).size == (4.4, 3.1)
assert kicad.KiCadLayer(137, "In100.Cu", "signal").name == "In100.Cu"
assert kicad.Via(center=kicad.Point(37.5, -44.5), diameter_mm=5.05, net="SCL", net_number=69).net_number == 69
```
