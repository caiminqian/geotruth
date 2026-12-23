# Round FJ Report

- Baseline: 84a5636
- Code commit: 3384e7c
- First FJ dispatch died after the edit; this tail round was re-dispatched solely to commit the already-applied edit and write this report. No re-edit of `tests/test_kicad.py`.

## What was pinned

Fixed and accident boards layers list:

- `fixed` and `accident`: `((0,"F.Cu","signal"), (31,"B.Cu","signal"), (36,"B.SilkS","user"), (37,"F.SilkS","user"), (38,"B.Mask","user"), (39,"F.Mask","user"), (40,"Dwgs.User","user"), (41,"Cmts.User","user"), (42,"Eco1.User","user"), (43,"Eco2.User","user"), (44,"Edge.Cuts","user"))`
- `fixed`: `(fixed.copper_layer_ids, fixed.nets_used()) == ((0, 31), ("3V3", "GND", "SCL", "SDA"))`
- `accident`: same assertion for `accident`.

## Verification

- Command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`
- Result: 11 passed in 0.18s
## FK proposal (copy verbatim, do not apply)
In test_parse_inventory_counts add assert fixed.segments is fixed.traces; add assert accident.segments is accident.traces; add assert (type(fixed.pads), type(fixed.traces), type(fixed.layers), type(fixed.nets)) == (tuple, tuple, tuple, dict); add same for accident. FL proposal after FK: pin (len(fixed.pads), len(fixed.traces), len(fixed.vias), len(fixed.layers), len(fixed.nets)) == (8, 8, 0, 11, 5) and accident == (10, 13, 0, 11, 5).
