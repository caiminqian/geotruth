# Round GW Report

Baseline: 2c2512c
Code commit: cb76854

## Pinned values (tests/test_kicad.py)
- Pad id="35", shape="oval", at=Point(-14.5, 11.0), size=(1.2, 0.7), net="RESET", net_number=32 → .shape == "oval"
- KiCadLayer(68, "In31.Cu", "signal").name == "In31.Cu"
- Via(center=Point(11.0, -14.5), diameter_mm=1.65, net="RESET", net_number=32).diameter_mm == 1.65

## Verification
Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.37s

## GX proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="36", shape="roundrect", at=kicad.Point(15.0, -11.0), size=(1.4, 0.9), net="SWDIO", net_number=33).net == "SWDIO"
assert kicad.KiCadLayer(69, "In32.Cu", "signal").id == 69
assert kicad.Via(center=kicad.Point(-11.0, 15.0), diameter_mm=1.7, net="SWDIO", net_number=33).net == "SWDIO"
```
