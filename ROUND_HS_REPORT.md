# Round HS Report

- Baseline: `866ab2b`
- Code commit: `3606790` (`test(kicad): pin Pad shape, inner copper layer id and Via center exactly`)

## Pinned values (`tests/test_kicad.py`, `test_parse_inventory_counts`)

- `Pad(id="57", shape="oval", at=Point(-24.0, 19.0), size=(2.1, 0.9), net="SDA", net_number=54)` — `.shape == "oval"`
- `KiCadLayer(90, "In53.Cu", "signal")` — `.id == 90`
- `Via(center=Point(-21.0, 25.0), diameter_mm=2.75, net="SDA", net_number=54)` — `.center == Point(-21.0, 25.0)`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed` (coordinator re-ran independently: 11 passed in 0.25s)

## HT proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="58", shape="rect", at=kicad.Point(24.5, -19.0), size=(2.1, 1.0), net="SCL", net_number=55).at == kicad.Point(24.5, -19.0)
    assert kicad.KiCadLayer(91, "In54.Cu", "signal").name == "In54.Cu"
    assert kicad.Via(center=kicad.Point(21.5, 25.0), diameter_mm=2.8, net="SCL", net_number=55).diameter_mm == 2.8
```
