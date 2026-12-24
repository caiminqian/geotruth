# Round HR Report

- Baseline: `8f81e4f`
- Code commit: `e22d6826ae90f4ad9238c784269eb9fdc5435936` (`test(kicad): pin Pad net, inner copper layer name and Via net exactly`)

## Pinned values (`tests/test_kicad.py`, `test_parse_inventory_counts`)

- `Pad(id="56", shape="circle", at=Point(24.0, 19.0), size=(2.0, 0.9), net="SCL", net_number=53)` — `.net == "SCL"`
- `KiCadLayer(89, "In52.Cu", "signal")` — `.name == "In52.Cu"`
- `Via(center=Point(21.0, -24.5), diameter_mm=2.7, net="SCL", net_number=53)` — `.net == "SCL"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.52s`

## HS proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="57", shape="oval", at=kicad.Point(-24.0, 19.0), size=(2.1, 0.9), net="SDA", net_number=54).shape == "oval"
    assert kicad.KiCadLayer(90, "In53.Cu", "signal").id == 90
    assert kicad.Via(center=kicad.Point(-21.0, 25.0), diameter_mm=2.75, net="SDA", net_number=54).center == kicad.Point(-21.0, 25.0)
```
