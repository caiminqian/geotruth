# Round GS Report

- Baseline: c825099
- Code commit: 30f183f

## Pinned values

- `kicad.Pad(id="31", shape="circle", at=kicad.Point(-12.5, 10.0), size=(0.8, 0.8), net="MISO", net_number=28).net_number == 28`
- `kicad.KiCadLayer(64, "In27.Cu", "signal").kind == "signal"`
- `kicad.Via(center=kicad.Point(10.0, -12.5), diameter_mm=1.45, net="MISO", net_number=28).net_number == 28`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.39s.

## GT proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="32", shape="rect", at=kicad.Point(13.0, -10.0), size=(1.5, 0.7), net="SCK", net_number=29).shape == "rect"
assert kicad.KiCadLayer(65, "In28.Cu", "signal").name == "In28.Cu"
assert kicad.Via(center=kicad.Point(-10.0, 13.0), diameter_mm=1.5, net="SCK", net_number=29).diameter_mm == 1.5
```
