# Round HB Report

Baseline: 9af491d
Code commit: a0c9030

## Pinned values
- Pad(id="40", shape="circle", at=(17.0, -12.0), size=(0.9, 0.9), net="SCL", net_number=37).net_number == 37
- KiCadLayer(73, "In36.Cu", "signal").kind == "signal"
- Via(center=(-12.5, 17.0), diameter_mm=1.9, net="SCL", net_number=37).net_number == 37

## Verification
Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`
Result: 11 passed

## HC proposal (copy verbatim, do not apply)
```python
assert kicad.Pad(id="41", shape="rect", at=kicad.Point(-17.5, 12.5), size=(1.6, 0.8), net="SDA", net_number=38).shape == "rect"
assert kicad.KiCadLayer(74, "In37.Cu", "signal").name == "In37.Cu"
assert kicad.Via(center=kicad.Point(13.0, -17.5), diameter_mm=1.95, net="SDA", net_number=38).diameter_mm == 1.95
```
