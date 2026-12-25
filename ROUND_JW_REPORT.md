# Round JW Report

- Baseline: 74282bb
- Code commit: c65eefb9289b60f84d77784f47270bed72bd9884

## Pinned values (tests/test_kicad.py)

- `Pad(id="114", shape="rect", at=(46.0, 37.5), size=(5.4, 4.1), net="SDA", net_number=80).size == (5.4, 4.1)`
- `KiCadLayer(147, "In110.Cu", "signal").name == "In110.Cu"`
- `Via(center=(42.5, -49.5), diameter_mm=5.55, net="SCL", net_number=79).net_number == 79`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## JX proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="115", shape="rect", at=kicad.Point(46.5, 38.0), size=(5.5, 4.2), net="SDA", net_number=81).size == (5.5, 4.2)
    assert kicad.KiCadLayer(148, "In111.Cu", "signal").name == "In111.Cu"
    assert kicad.Via(center=kicad.Point(43.0, -50.0), diameter_mm=5.6, net="SCL", net_number=80).net_number == 80
```
