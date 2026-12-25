# GeoTruth Round JJ Report

- Baseline: `a52c793`
- Code commit: `0ccc28e`

## Pinned assertions (already in tests/test_kicad.py)

```python
    assert kicad.Pad(id="101", shape="rect", at=kicad.Point(39.5, 31.0), size=(4.1, 2.8), net="SDA", net_number=67).size == (4.1, 2.8)
    assert kicad.KiCadLayer(134, "In97.Cu", "signal").name == "In97.Cu"
    assert kicad.Via(center=kicad.Point(36.0, -43.0), diameter_mm=4.9, net="SCL", net_number=66).net_number == 66
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.19s`

## JK proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="102", shape="rect", at=kicad.Point(40.0, 31.5), size=(4.2, 2.9), net="SDA", net_number=68).size == (4.2, 2.9)
    assert kicad.KiCadLayer(135, "In98.Cu", "signal").name == "In98.Cu"
    assert kicad.Via(center=kicad.Point(36.5, -43.5), diameter_mm=4.95, net="SCL", net_number=67).net_number == 67
```
