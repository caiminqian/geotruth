# Round JM Report

- Baseline: `25ec2e6`
- Code commit: `06def61`

## Pinned values

Added three assertions in `tests/test_kicad.py` (`test_parse_inventory_counts`):
- `Pad` size `(4.4, 3.1)` for pad `104`
- Inner copper layer name `In100.Cu` for `KiCadLayer(137, ...)`
- Via net number `69` for the Round JL Via

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.74s`.

## JN proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="105", shape="rect", at=kicad.Point(41.5, 33.0), size=(4.5, 3.2), net="SDA", net_number=71).size == (4.5, 3.2)
    assert kicad.KiCadLayer(138, "In101.Cu", "signal").name == "In101.Cu"
    assert kicad.Via(center=kicad.Point(38.0, -45.0), diameter_mm=5.1, net="SCL", net_number=70).net_number == 70
