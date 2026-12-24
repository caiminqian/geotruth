# GeoTruth Round II Report

- Baseline: `fd63af2`
- Code commit: `821cdce`

## Pinned values (tests/test_kicad.py)

- `kicad.Pad(id="73", shape="circle", at=kicad.Point(-28.5, 23.0), size=(3.0, 1.7), net="SDA", net_number=66).shape == "circle"`
- `kicad.KiCadLayer(106, "In69.Cu", "signal").name == "In69.Cu"`
- `kicad.Via(center=kicad.Point(-25.5, 30.5), diameter_mm=3.55, net="SDA", net_number=66).diameter_mm == 3.55`

## Verification

Command: mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed.

## IJ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="74", shape="rect", at=kicad.Point(29.0, -23.0), size=(3.1, 1.8), net="SCL", net_number=65).at == kicad.Point(29.0, -23.0)
assert kicad.KiCadLayer(107, "In70.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(26.0, 31.0), diameter_mm=3.6, net="SCL", net_number=65).net == "SCL"
```
