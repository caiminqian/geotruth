# Round IB Report

- Baseline: 79f0bc2
- Code commit: 0c9dd05138f0bcdcb2fdb5ba32b08a2a72661987

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `kicad.Pad(id="66", shape="rect", at=kicad.Point(26.5, -21.0), size=(2.6, 1.3), net="SCL", net_number=63).size == (2.6, 1.3)`
- `kicad.KiCadLayer(99, "In62.Cu", "signal").id == 99`
- `kicad.Via(center=kicad.Point(23.5, 27.0), diameter_mm=3.2, net="SCL", net_number=63).center == kicad.Point(23.5, 27.0)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.52s

## IC proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="67", shape="circle", at=kicad.Point(-26.5, 21.5), size=(2.6, 1.4), net="SDA", net_number=64).net == "SDA"
assert kicad.KiCadLayer(100, "In63.Cu", "signal").name == "In63.Cu"
assert kicad.Via(center=kicad.Point(-23.5, 27.5), diameter_mm=3.25, net="SDA", net_number=64).diameter_mm == 3.25
```
