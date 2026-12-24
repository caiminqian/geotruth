# Round HX Report

- Baseline: `de50f8c`
- Code commit: `cc8cb77` — test(kicad): pin Pad size, inner copper layer kind and Via net exactly

## Pinned values added to `tests/test_kicad.py`

In `test_parse_inventory_counts`, after the Round HW `Via` assert:

- `Pad(id="62", shape="rect", at=Point(25.5, -20.0), size=(2.4, 1.1), net="SCL", net_number=59).size == (2.4, 1.1)`
- `KiCadLayer(95, "In58.Cu", "signal").kind == "signal"`
- `Via(center=Point(22.5, 26.0), diameter_mm=3.0, net="SCL", net_number=59).net == "SCL"`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.57s`

## HY proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="63", shape="circle", at=kicad.Point(-25.5, 20.5), size=(2.4, 1.2), net="SDA", net_number=60).net == "SDA"
    assert kicad.KiCadLayer(96, "In59.Cu", "signal").id == 96
    assert kicad.Via(center=kicad.Point(-22.5, 26.5), diameter_mm=3.05, net="SDA", net_number=60).center == kicad.Point(-22.5, 26.5)
```
