# Round HT Report

- Baseline: `6925ece`
- Code commit: `be4c0eb` (`test(kicad): pin Pad at, inner copper layer name and Via diameter exactly`)

## Pinned values (`tests/test_kicad.py`, `test_parse_inventory_counts`)

- `Pad(id="58", shape="rect", at=Point(24.5, -19.0), size=(2.1, 1.0), net="SCL", net_number=55)` — `.at == Point(24.5, -19.0)`
- `KiCadLayer(91, "In54.Cu", "signal")` — `.name == "In54.Cu"`
- `Via(center=Point(21.5, 25.0), diameter_mm=2.8, net="SCL", net_number=55)` — `.diameter_mm == 2.8`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed` (coordinator re-ran independently: 11 passed in 0.21s)

## HU proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="59", shape="circle", at=kicad.Point(-24.5, 19.5), size=(2.2, 1.0), net="SDA", net_number=56).size == (2.2, 1.0)
    assert kicad.KiCadLayer(92, "In55.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(-21.5, 25.5), diameter_mm=2.85, net="SDA", net_number=56).net == "SDA"
```
