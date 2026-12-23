# Round FL Report

- Baseline: 32751fc (FK report)
- Code commit: f30abdc (FL code)
- Note: the first FL dispatch died (sandbox restart) after committing the code. This tail only writes the report; no code or tests edited.

## Pinned values
- Pads/traces/vias/layers/nets = 8/8/0/11/5 (fixed)
- Accident = 10/13/0/11/5

## Verification
Command: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`
Result: 11 passed
## FM proposal (copy verbatim, do not apply)
In test_parse_inventory_counts add assert [layer.is_copper for layer in fixed.layers] == [True, True] + [False] * 9 and same for accident. FN proposal after FM: pin [p.number for p in fixed.pads] == ["1", "2", "3", "4", "1", "2", "3", "4"] and [p.number for p in accident.pads] == ["1", "2", "3", "4", "1", "2", "1", "2", "3", "4"].
