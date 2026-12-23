# Round GD Report

- Baseline: 6bcd9fe
- Code commit: c7bc436

## GD pinned values (tests/test_kicad.py)

```python
assert kicad.Pad(id="16", shape="trapezoid", at=kicad.Point(3.75, 1.25), size=(0.9, 0.9), net="RESET", net_number=13).shape == "trapezoid"
assert kicad.KiCadLayer(49, "In12.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(0.5, -7.5), diameter_mm=0.7, net="RESET", net_number=13).net_number == 13
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.23s`.

## GE proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="17", shape="oval", at=kicad.Point(-3.5, 2.25), size=(1.4, 0.6), net="SCL", net_number=14).shape == "oval"
assert kicad.KiCadLayer(50, "In13.Cu", "signal").name == "In13.Cu"
assert kicad.Via(center=kicad.Point(4.25, -6.0), diameter_mm=0.75, net="SCL", net_number=14).diameter_mm == 0.75
```
