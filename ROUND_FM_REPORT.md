# Round FM Report

- Baseline: c32ee50
- Code commit: 54342f5
- Change: `tests/test_kicad.py`, `test_parse_inventory_counts` — added two `is_copper` assertions after the container-length asserts.
- Pinned values: `[layer.is_copper for layer in fixed.layers] == [True, True] + [False] * 9` and `[layer.is_copper for layer in accident.layers] == [True, True] + [False] * 9` for both boards.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.30s`.

## FN proposal (copy verbatim, do not apply)
Note: FL report FN idea (p.number) is void: Pad has no number field and p.id lists are already pinned. FN instead: in test_parse_inventory_counts add assert (kicad.KicadBoard().pads, kicad.KicadBoard().traces, kicad.KicadBoard().vias, kicad.KicadBoard().layers, kicad.KicadBoard().nets, kicad.KicadBoard().version, kicad.KicadBoard().generator) == ((), (), (), (), {}, "", "") and assert kicad.KicadBoard().copper_layer_ids == () and kicad.KicadBoard().copper_layer_names == () and kicad.KicadBoard().nets_used() == (). FO proposal after FN: pin kicad.Point(1.5, -2.5).as_tuple() == (1.5, -2.5) and kicad.KiCadLayer(0, "F.Cu", "signal").is_copper is True and kicad.KiCadLayer(36, "B.SilkS", "user").is_copper is False and kicad.KiCadLayer(44, "Edge.Cuts", "user").is_copper is False.
