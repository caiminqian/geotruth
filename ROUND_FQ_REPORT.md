# Round FQ Report

- Baseline: 3823be7
- Code commit: 3ad7c39

## Pinned values

- Via defaults: `layer_names=()`, `copper_layer_ids=()`, `drill_mm=None`
- `MIL_PER_MM = 39.37007874015748`
- `COPPER_TRACKS = "copper"`
- `CENTRELINE_TRACKS = "centerline"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.21s.

Note: the first FQ attempt died with "Transport socket closed" after the edit; this tail completed it.

## FR proposal (copy verbatim, do not apply)
FR: in test_parse_inventory_counts add assert kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(1.0, 0.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).identifier == ""; assert kicad.KiCadLayer(2, "In1.Cu", "signal").is_copper is True; assert kicad.KiCadLayer(31, "B.Cu", "signal").is_copper is True; assert (kicad.Point(1.5, -2.5).x, kicad.Point(1.5, -2.5).y) == (1.5, -2.5). FS proposal after FR: assert kicad.Pad(id="1", shape="circle", at=kicad.Point(0.0, 0.0), size=(1.0, 1.0), net="GND").connected is True; assert kicad.KiCadLayer(44, "F.Cu", "user").is_copper is True; assert (kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1).center, kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1).diameter_mm) == (kicad.Point(1.0, 2.0), 0.6).
