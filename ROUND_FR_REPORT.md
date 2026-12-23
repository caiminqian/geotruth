# Round FR Report

Baseline: 7326a72
Code commit: 018ac42 (test(kicad): pin Trace identifier, inner copper layers and Point fields exactly)

## Pinned values

Added 3 assertions in `tests/test_kicad.py::test_parse_inventory_counts`:
- `Trace(...).identifier == ""`
- `(KiCadLayer(2, "In1.Cu", "signal").is_copper, KiCadLayer(31, "B.Cu", "signal").is_copper) == (True, True)`
- `(Point(1.5, -2.5).x, Point(1.5, -2.5).y) == (1.5, -2.5)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.30s

## FS proposal (copy verbatim, do not apply)
FS: in test_parse_inventory_counts add assert kicad.Pad(id="1", shape="circle", at=kicad.Point(0.0, 0.0), size=(1.0, 1.0), net="GND").connected is True; assert kicad.KiCadLayer(44, "F.Cu", "user").is_copper is True; assert (kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1).center, kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1).diameter_mm) == (kicad.Point(1.0, 2.0), 0.6). FT proposal after FS: assert (kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(0.0, 2.0), width_mm=0.5, net="3V3", net_number=2, layer="B.Cu", layer_id=31).length_mm, kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(0.0, 2.0), width_mm=0.5, net="3V3", net_number=2, layer="B.Cu", layer_id=31).width_mm) == (2.0, 0.5); assert kicad.KiCadLayer(36, "B.SilkS", "signal").is_copper is True; assert kicad.Pad(id="2", shape="oval", at=kicad.Point(3.0, 4.0), size=(0.8, 0.8), net="SDA", net_number=3).connected is True.
