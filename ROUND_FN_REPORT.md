# Round FN Report

- Baseline: `14d9b15` (docs: add Round FM report)
- Code commit: `6790afc` — test(kicad): pin empty KicadBoard defaults exactly

## Pinned values (empty `kicad.KicadBoard()` defaults)

- `(pads, traces, vias, layers, nets, version, generator) == ((), (), (), (), {}, "", "")`
- `copper_layer_ids == ()` and `copper_layer_names == ()`
- `nets_used() == ()`

Inserted in `tests/test_kicad.py::test_parse_inventory_counts`, immediately after the two `is_copper` assert lines. Nothing else changed.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.30s

## FO proposal (copy verbatim, do not apply)
FO: in test_parse_inventory_counts add assert kicad.Point(1.5, -2.5).as_tuple() == (1.5, -2.5) and assert kicad.KiCadLayer(0, "F.Cu", "signal").is_copper is True and assert kicad.KiCadLayer(36, "B.SilkS", "user").is_copper is False and assert kicad.KiCadLayer(44, "Edge.Cuts", "user").is_copper is False. FP proposal after FO: pin Pad defaults via p = kicad.Pad(id="7", shape="rect", at=kicad.Point(1.0, 2.0), size=(0.5, 0.6)): assert (p.number, p.connected, p.drill, p.net, p.net_number) == ("7", False, None, None, None) and assert (p.layer_names, p.copper_layer_ids, p.copper_layer_names, p.footprint, p.footprint_at, p.footprint_angle, p.pad_angle) == ((), (), (), None, None, 0.0, 0.0); and Trace length: assert kicad.Trace(start=kicad.Point(0.0, 0.0), end=kicad.Point(3.0, 4.0), width_mm=0.25, net="GND", net_number=1, layer="F.Cu", layer_id=0).length_mm == 5.0.
