# Round KD Report

- Baseline: `ce22b2d`
- Code commit: `0f55a79` — test(kicad): pin Pad size, inner copper layer name and Via net number exactly

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `Pad(id="121", ...).size == (6.1, 4.8)`
- `KiCadLayer(154, "In117.Cu", "signal").name == "In117.Cu"`
- `Via(center=kicad.Point(46.0, -53.0), diameter_mm=5.9, net="SCL", net_number=86).net_number == 86`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.85s`

## KE proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="122", shape="rect", at=kicad.Point(50.0, 41.5), size=(6.2, 4.9), net="SDA", net_number=88).size == (6.2, 4.9)
    assert kicad.KiCadLayer(155, "In118.Cu", "signal").name == "In118.Cu"
    assert kicad.Via(center=kicad.Point(46.5, -53.5), diameter_mm=5.95, net="SCL", net_number=87).net_number == 87
