# Round HC Report

Baseline: 3b7bab0

Code commit: 4558abc

## Pinned values

- Pad id="41": shape == "rect" (at=(-17.5, 12.5), size=(1.6, 0.8), net="SDA", net_number=38)
- KiCadLayer 74 "In37.Cu": name == "In37.Cu"
- Via center=(13.0, -17.5): diameter_mm == 1.95 (net="SDA", net_number=38)

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed

## HD proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="42", shape="oval", at=kicad.Point(18.0, -12.5), size=(1.2, 0.7), net="INT", net_number=39).net == "INT"
assert kicad.KiCadLayer(75, "In38.Cu", "signal").id == 75
assert kicad.Via(center=kicad.Point(-13.5, 18.0), diameter_mm=2.0, net="INT", net_number=39).net == "INT"
```
