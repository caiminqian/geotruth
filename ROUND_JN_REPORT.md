# Round JN Report

- Baseline: `b8077c6`
- Code commit: `aa924a3`

## Pinned values

- `kicad.Pad(id="105", ... size=(4.5, 3.2), net="SDA", net_number=71).size == (4.5, 3.2)`
- `kicad.KiCadLayer(138, "In101.Cu", "signal").name == "In101.Cu"`
- `kicad.Via(center=kicad.Point(38.0, -45.0), diameter_mm=5.1, net="SCL", net_number=70).net_number == 70`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: **11 passed** in 0.68s.

## JO proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="106", shape="rect", at=kicad.Point(42.0, 33.5), size=(4.6, 3.3), net="SDA", net_number=72).size == (4.6, 3.3)
    assert kicad.KiCadLayer(139, "In102.Cu", "signal").name == "In102.Cu"
    assert kicad.Via(center=kicad.Point(38.5, -45.5), diameter_mm=5.15, net="SCL", net_number=71).net_number == 71
