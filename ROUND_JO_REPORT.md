# Round JO Report

- Baseline: `93c56d3`
- Code commit: `c861164`

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `Pad(id="106", shape="rect", at=Point(42.0, 33.5), size=(4.6, 3.3), net="SDA", net_number=72).size == (4.6, 3.3)`
- `KiCadLayer(139, "In102.Cu", "signal").name == "In102.Cu"`
- `Via(center=Point(38.5, -45.5), diameter_mm=5.15, net="SCL", net_number=71).net_number == 71`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.75s.

## JP proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="107", shape="rect", at=kicad.Point(42.5, 34.0), size=(4.7, 3.4), net="SDA", net_number=73).size == (4.7, 3.4)
    assert kicad.KiCadLayer(140, "In103.Cu", "signal").name == "In103.Cu"
    assert kicad.Via(center=kicad.Point(39.0, -46.0), diameter_mm=5.2, net="SCL", net_number=72).net_number == 72
