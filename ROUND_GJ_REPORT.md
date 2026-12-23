# Round GJ Report

- Baseline: 43c54bc
- Code commit: 8d55d87 (3 GJ assert lines in tests/test_kicad.py; tests 11 passed)
- Do not edit code, do not re-commit code; report only.

## Pinned GJ values (verbatim)

```python
assert kicad.Pad(id="22", shape="circle", at=kicad.Point(8.0, 5.5), size=(0.9, 0.9), net="EN", net_number=19).net_number == 19
assert kicad.KiCadLayer(55, "In18.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-5.5, 8.0), diameter_mm=1.0, net="EN", net_number=19).net_number == 19
```

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## GK proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="23", shape="rect", at=kicad.Point(-8.5, 6.0), size=(1.0, 0.5), net="SCL", net_number=20).shape == "rect"
assert kicad.KiCadLayer(56, "In19.Cu", "signal").name == "In19.Cu"
assert kicad.Via(center=kicad.Point(6.0, -8.5), diameter_mm=1.05, net="SCL", net_number=20).diameter_mm == 1.05
```
