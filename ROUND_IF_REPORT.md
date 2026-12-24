# Round IF Report

- Baseline: `68614e5`
- Code commit: `523de80` (test(kicad): pin Pad shape, inner copper layer name and Via diameter exactly)

## Pinned values

Added in `tests/test_kicad.py` inside `test_parse_inventory_counts`:

- `kicad.Pad(id="70", shape="rect", at=kicad.Point(28.0, -22.0), size=(2.8, 1.6), net="SCL", net_number=65).shape == "rect"`
- `kicad.KiCadLayer(103, "In66.Cu", "signal").name == "In66.Cu"`
- `kicad.Via(center=kicad.Point(25.0, 29.0), diameter_mm=3.4, net="SCL", net_number=65).diameter_mm == 3.4`

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.56s`.

## IG proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="71", shape="circle", at=kicad.Point(-28.0, 22.5), size=(2.9, 1.6), net="SDA", net_number=66).at == kicad.Point(-28.0, 22.5)
assert kicad.KiCadLayer(104, "In67.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-25.0, 29.5), diameter_mm=3.45, net="SDA", net_number=66).net == "SDA"
```
