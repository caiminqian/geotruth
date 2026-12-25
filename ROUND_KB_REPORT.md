# Round KB Report

- Baseline: `9286eb4`
- Code commit: `c9ff0b9`

## Pinned values

```python
    assert kicad.Pad(id="119", shape="rect", at=kicad.Point(48.5, 40.0), size=(5.9, 4.6), net="SDA", net_number=85).size == (5.9, 4.6)
    assert kicad.KiCadLayer(152, "In115.Cu", "signal").name == "In115.Cu"
    assert kicad.Via(center=kicad.Point(45.0, -52.0), diameter_mm=5.8, net="SCL", net_number=84).net_number == 84
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`

## KC proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="120", shape="rect", at=kicad.Point(49.0, 40.5), size=(6.0, 4.7), net="SDA", net_number=86).size == (6.0, 4.7)
    assert kicad.KiCadLayer(153, "In116.Cu", "signal").name == "In116.Cu"
    assert kicad.Via(center=kicad.Point(45.5, -52.5), diameter_mm=5.85, net="SCL", net_number=85).net_number == 85
```
