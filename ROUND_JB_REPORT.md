# Round JB Report

- Baseline: 66671a4
- Code commit: 4cc7089 (test(kicad): pin Pad position, inner copper layer kind and Via diameter exactly)

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `Pad(id="92", shape="rect", at=(38.0, -29.5), size=(3.9, 2.6), net="SCL", net_number=65).at == Point(38.0, -29.5)`
- `KiCadLayer(125, "In88.Cu", "signal").kind == "signal"`
- `Via(center=Point(-34.5, 39.5), diameter_mm=4.5, net="SDA", net_number=66).diameter_mm == 4.5`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.99s.

## JC proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="93", shape="circle", at=kicad.Point(-38.5, 30.0), size=(4.0, 2.7), net="SDA", net_number=66).size == (4.0, 2.7)
    assert kicad.KiCadLayer(126, "In89.Cu", "signal").id == 126
    assert kicad.Via(center=kicad.Point(35.0, 40.0), diameter_mm=4.55, net="SCL", net_number=65).net == "SCL"
```
