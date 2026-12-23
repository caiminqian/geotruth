# Round FV Report

- Baseline: `3ea0dfe`
- Code commit: `e5da5dd` (test(kicad): pin Pad number, inner copper layer and Via drill default exactly)

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `kicad.Pad(id="4", shape="circle", at=kicad.Point(5.0, -1.0), size=(1.0, 1.0), net="VCC", net_number=5).number == "4"`
- `kicad.KiCadLayer(38, "In1.Cu", "power").is_copper is True`
- `kicad.Via(center=kicad.Point(6.0, -2.0), diameter_mm=0.9, net="VCC", net_number=5).drill_mm is None`

## Verification

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.29s`.

## FW proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="5", shape="rect", at=kicad.Point(-3.0, 4.0), size=(0.6, 0.6), net="GND", net_number=6).number == "5"
    assert kicad.KiCadLayer(39, "In2.Cu", "signal").is_copper is True
    assert kicad.Via(center=kicad.Point(7.0, -3.0), diameter_mm=1.0, net="GND", net_number=6).net == "GND"
```
