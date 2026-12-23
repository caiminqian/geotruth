# Round GK Report

- Baseline: `3f4bf82`
- Code commit: `51f181b`

## Pinned values

- `Pad(id="23", shape="rect", at=Point(-8.5, 6.0), size=(1.0, 0.5), net="SCL", net_number=20).shape == "rect"`
- `KiCadLayer(56, "In19.Cu", "signal").name == "In19.Cu"`
- `Via(center=Point(6.0, -8.5), diameter_mm=1.05, net="SCL", net_number=20).diameter_mm == 1.05`

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed in 0.35s.

## GL proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="24", shape="oval", at=kicad.Point(9.0, -6.5), size=(1.2, 0.7), net="SDA", net_number=21).net == "SDA"
assert kicad.KiCadLayer(57, "In20.Cu", "signal").id == 57
assert kicad.Via(center=kicad.Point(-6.5, 9.0), diameter_mm=1.1, net="SDA", net_number=21).net == "SDA"
```
