# Round IG Report

- Baseline: `b44e4a8`
- Code commit: `c1d61f7` (test(kicad): pin Pad at, inner copper layer kind and Via net exactly)

## Pinned values

Added in `tests/test_kicad.py` inside `test_parse_inventory_counts`:

- `assert kicad.Pad(id="71", shape="circle", at=kicad.Point(-28.0, 22.5), size=(2.9, 1.6), net="SDA", net_number=66).at == kicad.Point(-28.0, 22.5)`
- `assert kicad.KiCadLayer(104, "In67.Cu", "signal").kind == "signal"`
- `assert kicad.Via(center=kicad.Point(-25.0, 29.5), diameter_mm=3.45, net="SDA", net_number=66).net == "SDA"`

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.17s`.

## IH proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="72", shape="rect", at=kicad.Point(28.5, -22.5), size=(3.0, 1.7), net="SCL", net_number=65).size == (3.0, 1.7)
assert kicad.KiCadLayer(105, "In68.Cu", "signal").id == 105
assert kicad.Via(center=kicad.Point(25.5, 30.0), diameter_mm=3.5, net="SCL", net_number=65).center == kicad.Point(25.5, 30.0)
```
