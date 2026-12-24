# Round IN Report

- Baseline: `c9d327f`
- Code commit: `8b19e23`

## Pinned values

- Pad id="78" size == (3.3, 2.0)
- KiCadLayer(111, "In74.Cu", "signal").id == 111
- Via center (28.0, 33.0) == kicad.Point(28.0, 33.0)

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.60s`

## IO proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="79", shape="circle", at=kicad.Point(-31.5, 24.5), size=(3.3, 2.0), net="SDA", net_number=66).shape == "circle"
    assert kicad.KiCadLayer(112, "In75.Cu", "signal").name == "In75.Cu"
    assert kicad.Via(center=kicad.Point(-28.5, 33.5), diameter_mm=3.85, net="SDA", net_number=66).diameter_mm == 3.85
```
