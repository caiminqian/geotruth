# Round JG Report

Baseline: `9e9595e`
Code commit: `e2593b8` — `test(kicad): pin Pad shape, inner copper layer name and Via center exactly`

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts, after Round JF Via assert)

- `Pad(id="97", shape="circle", at=Point(-38.5, 30.0), size=(4.0, 2.7), net="SDA", net_number=66).shape == "circle"`
- `KiCadLayer(130, "In93.Cu", "signal").name == "In93.Cu"`
- `Via(center=Point(35.0, 42.0), diameter_mm=4.75, net="SCL", net_number=65).center == Point(35.0, 42.0)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.76s`

## JH proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="98", shape="rect", at=kicad.Point(38.5, -30.0), size=(4.0, 2.7), net="SCL", net_number=65).at == kicad.Point(38.5, -30.0)
    assert kicad.KiCadLayer(131, "In94.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-35.0, 42.5), diameter_mm=4.8, net="SDA", net_number=66).diameter_mm == 4.8
```
