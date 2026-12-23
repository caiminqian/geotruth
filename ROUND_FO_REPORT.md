# Round FO Report

- Baseline: `1c1e003`
- Code commit: `d7478fb029fb062368e9e186094a71429a953d47` (d7478fb) — `test(kicad): pin Point.as_tuple and KiCadLayer.is_copper exactly`
- Scope: `tests/test_kicad.py` only, inside `test_parse_inventory_counts`

## Pinned values

Inserted immediately after `assert _empty.nets_used() == ()` in `test_parse_inventory_counts`:

```python
assert kicad.Point(1.5, -2.5).as_tuple() == (1.5, -2.5)
assert kicad.KiCadLayer(0, "F.Cu", "signal").is_copper is True
assert kicad.KiCadLayer(36, "B.SilkS", "user").is_copper is False
assert kicad.KiCadLayer(44, "Edge.Cuts", "user").is_copper is False
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.33s`

## FP proposal (copy verbatim, do not apply)
FP: in test_parse_inventory_counts add p = kicad.Pad(id="7", shape="rect", at=kicad.Point(1.0, 2.0), size=(0.5, 0.6)); assert (p.number, p.connected, p.drill, p.net, p.net_number) == ("7", False, None, None, None); assert (p.layer_names, p.copper_layer_ids, p.copper_layer_names, p.footprint, p.footprint_at, p.footprint_angle, p.pad_angle) == ((), (), (), None, None, 0.0, 0.0); assert kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(3.0, 4.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).length_mm == 5.0. FQ proposal after FP: v = kicad.Via(center=kicad.Point(1.0, 2.0), diameter_mm=0.6, net="GND", net_number=1); assert (v.layer_names, v.copper_layer_ids, v.drill_mm) == ((), (), None); assert (kicad.MIL_PER_MM, kicad.COPPER_TRACKS, kicad.CENTRELINE_TRACKS) == (39.37007874015748, "copper", "centerline").
