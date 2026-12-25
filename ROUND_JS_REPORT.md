# Round JS Report

- Baseline: 50343ca
- Code commit: f1f91c6

## Pinned values (tests/test_kicad.py)

```python
assert kicad.Pad(id="110", shape="rect", at=kicad.Point(44.0, 35.5), size=(5.0, 3.7), net="SDA", net_number=76).size == (5.0, 3.7)
assert kicad.KiCadLayer(143, "In106.Cu", "signal").name == "In106.Cu"
assert kicad.Via(center=kicad.Point(40.5, -47.5), diameter_mm=5.35, net="SCL", net_number=75).net_number == 75
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.21s

## JT proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="111", shape="rect", at=kicad.Point(44.5, 36.0), size=(5.1, 3.8), net="SDA", net_number=77).size == (5.1, 3.8)
assert kicad.KiCadLayer(144, "In107.Cu", "signal").name == "In107.Cu"
assert kicad.Via(center=kicad.Point(41.0, -48.0), diameter_mm=5.4, net="SCL", net_number=76).net_number == 76
```
