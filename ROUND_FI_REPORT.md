# Round FI Report

Baseline: fcae798.

## Pinned assertions
- `assert fixed.nets == {0: "", 1: "GND", 2: "3V3", 3: "SDA", 4: "SCL"}`
- Same for `accident.nets`.
- `assert (fixed.version, fixed.generator, fixed.vias) == ("20211014", "sht40-mod-fpc-gen", ())`
- `assert (accident.version, accident.generator, accident.vias) == ("20211014", "sht40-fpc-gen", ())`

## Execution note
First FI dispatch died after edit+test; tail committed code b8b2531, then the Transport socket closed before the report. Tail2 was re-dispatched for report only.

## Verification
- `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q` => 11 passed
- Code commit: b8b2531.

## FJ proposal (copy verbatim, do not apply)
In `test_parse_inventory_counts` add:

```python
assert [(layer.id, layer.name, layer.kind) for layer in fixed.layers] == [(0, "F.Cu", "signal"), (31, "B.Cu", "signal"), (36, "B.SilkS", "user"), (37, "F.SilkS", "user"), (38, "B.Mask", "user"), (39, "F.Mask", "user"), (40, "Dwgs.User", "user"), (41, "Cmts.User", "user"), (42, "Eco1.User", "user"), (43, "Eco2.User", "user"), (44, "Edge.Cuts", "user")]
```

Add same for `accident.layers`.

```python
assert (fixed.copper_layer_ids, fixed.nets_used()) == ((0, 31), ("3V3", "GND", "SCL", "SDA"))
assert (accident.copper_layer_ids, accident.nets_used()) == ((0, 31), ("3V3", "GND", "SCL", "SDA"))
```
