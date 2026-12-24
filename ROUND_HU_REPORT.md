# Round HU Report

- Baseline: `26dcc0a`
- Code commit: `95f883a` (`test(kicad): pin Pad size, inner copper layer kind and Via net exactly`)

## Pinned values (`tests/test_kicad.py`, `test_parse_inventory_counts`)

- `Pad(id="59", shape="circle", at=Point(-24.5, 19.5), size=(2.2, 1.0), net="SDA", net_number=56)` — `.size == (2.2, 1.0)`
- `KiCadLayer(92, "In55.Cu", "signal")` — `.kind == "signal"`
- `Via(center=Point(-21.5, 25.5), diameter_mm=2.85, net="SDA", net_number=56)` — `.net == "SDA"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed` (coordinator re-ran independently: 11 passed in 0.51s)

## HV proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="60", shape="rect", at=kicad.Point(25.0, -19.5), size=(2.3, 1.0), net="SCL", net_number=57).net == "SCL"
    assert kicad.KiCadLayer(93, "In56.Cu", "signal").id == 93
    assert kicad.Via(center=kicad.Point(22.0, 25.5), diameter_mm=2.9, net="SCL", net_number=57).center == kicad.Point(22.0, 25.5)
```
