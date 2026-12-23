# Round FP Report

- Baseline: bf3a95b
- Code commit: f48872c (test(kicad): pin Pad defaults and Trace length exactly)

## Pinned values

- `kicad.Pad(id="7", shape="rect", at=kicad.Point(1.0, 2.0), size=(0.5, 0.6))`:
  `number="7"`, `connected=False`, `drill=None`, `net=None`, `net_number=None`;
  `layer_names=()`, `copper_layer_ids=()`, `copper_layer_names=()`,
  `footprint=None`, `footprint_at=None`, `footprint_angle=0.0`, `pad_angle=0.0`.
- `kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(3.0, 4.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).length_mm == 5.0`.

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## FQ proposal (copy verbatim, do not apply)
FQ: in test_parse_inventory_counts add v = kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1); assert (v.layer_names, v.copper_layer_ids, v.drill_mm) == ((), (), None); assert (kicad.MIL_PER_MM, kicad.COPPER_TRACKS, kicad.CENTRELINE_TRACKS) == (39.37007874015748, "copper", "centerline"). FR proposal after FQ: assert kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(1.0, 0.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).identifier == ""; assert kicad.KiCadLayer(2, "In1.Cu", "signal").is_copper is True; assert kicad.KiCadLayer(31, "B.Cu", "signal").is_copper is True; assert (kicad.Point(1.5, -2.5).x, kicad.Point(1.5, -2.5).y) == (1.5, -2.5).
