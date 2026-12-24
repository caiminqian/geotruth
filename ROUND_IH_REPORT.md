# Round IH Report

- Baseline: `db2ab61`
- Code commit: `4bc248b` (test(kicad): pin Pad size, inner copper layer id and Via center exactly)

## Pinned values

Added in `tests/test_kicad.py` inside `test_parse_inventory_counts`:

- `assert kicad.Pad(id="72", shape="rect", at=kicad.Point(28.5, -22.5), size=(3.0, 1.7), net="SCL", net_number=65).size == (3.0, 1.7)`
- `assert kicad.KiCadLayer(105, "In68.Cu", "signal").id == 105`
- `assert kicad.Via(center=kicad.Point(25.5, 30.0), diameter_mm=3.5, net="SCL", net_number=65).center == kicad.Point(25.5, 30.0)`

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.21s`.

## II proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="73", shape="circle", at=kicad.Point(-28.5, 23.0), size=(3.0, 1.7), net="SDA", net_number=66).shape == "circle"
assert kicad.KiCadLayer(106, "In69.Cu", "signal").name == "In69.Cu"
assert kicad.Via(center=kicad.Point(-25.5, 30.5), diameter_mm=3.55, net="SDA", net_number=66).diameter_mm == 3.55
```
