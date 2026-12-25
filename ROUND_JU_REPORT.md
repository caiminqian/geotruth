# Round JU Report

- Baseline: `7247e3e`
- Code commit: `f210646` — test(kicad): pin Pad size, inner copper layer name and Via net number exactly

## Pinned values

- `Pad(id="112", shape="rect", at=Point(45.0, 36.5), size=(5.2, 3.9), net="SDA", net_number=78).size == (5.2, 3.9)`
- `KiCadLayer(145, "In108.Cu", "signal").name == "In108.Cu"`
- `Via(center=Point(41.5, -48.5), diameter_mm=5.45, net="SCL", net_number=77).net_number == 77`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.88s`

## JV proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="113", shape="rect", at=kicad.Point(45.5, 37.0), size=(5.3, 4.0), net="SDA", net_number=79).size == (5.3, 4.0)
    assert kicad.KiCadLayer(146, "In109.Cu", "signal").name == "In109.Cu"
    assert kicad.Via(center=kicad.Point(42.0, -49.0), diameter_mm=5.5, net="SCL", net_number=78).net_number == 78
