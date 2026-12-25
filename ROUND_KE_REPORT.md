# Round KE Report

- Baseline: `d21be58`
- Code commit: `c556cd2`

## Pinned values

- `Pad.size`: `Pad(id="122", shape="rect", at=Point(50.0, 41.5), size=(6.2, 4.9), net="SDA", net_number=88).size == (6.2, 4.9)`
- `KiCadLayer.name`: `KiCadLayer(155, "In118.Cu", "signal").name == "In118.Cu"`
- `Via.net_number`: `Via(center=Point(46.5, -53.5), diameter_mm=5.95, net="SCL", net_number=87).net_number == 87`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.82s`

## KF proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="123", shape="rect", at=kicad.Point(50.5, 42.0), size=(6.3, 5.0), net="SDA", net_number=89).size == (6.3, 5.0)
assert kicad.KiCadLayer(156, "In119.Cu", "signal").name == "In119.Cu"
assert kicad.Via(center=kicad.Point(47.0, -54.0), diameter_mm=6.0, net="SCL", net_number=88).net_number == 88
```
