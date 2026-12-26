# Round EU Report

## Baseline
- Baseline commit: `5420580` (ET report; ET code `7bcf702`, coordinator verified full tests/ 188 passed, `push_github.py` `10025b6` synced ok=2).
- Pack: Pack2 (pack1 402 exhausted).

## What was pinned
In `tests/test_kicad.py::test_parse_inventory_counts`, immediately after `assert fixed.copper_layer_names == ("F.Cu", "B.Cu")`, inserted exactly these 4 assertions (coordinator measured 2026-12-23, verbatim):

```python
assert accident.copper_layer_names == ("F.Cu", "B.Cu")
assert [t.identifier for t in accident.traces] == [f"segment:{i}" for i in range(1, 14)]
assert [t.identifier for t in fixed.traces] == [f"segment:{i}" for i in range(1, 9)]
assert sorted(set(p.net for p in accident.pads)) == ["3V3", "GND", "SCL", "SDA"]
```

## Verification
Command:

```
mkdir -p /dev/shm/geotruth-tmp; TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.33s`.

Code commit: `9903e7d` — `test(kicad): pin inventory layer names, trace ids and pad nets exactly`.

## EV proposal (verbatim, not applied)
- In `test_accident_board_reports_foreign_net_short` add:
  `assert [(f.kind, f.level, f.detail["clearance"]) for f in findings] == [("SPACING_VIOLATION", "HARD", 3.937), ("FOREIGN_NET_SHORT", "HARD", -15.748)]`
- In `test_parse_inventory_counts` add:
  `assert [(p.footprint, p.id, p.net) for p in fixed.pads] == [("SHT40-MOD-4P-2.54", "1", "3V3"), ("SHT40-MOD-4P-2.54", "2", "GND"), ("SHT40-MOD-4P-2.54", "3", "SDA"), ("SHT40-MOD-4P-2.54", "4", "SCL"), ("J1-4P-TH-2.54", "1", "GND"), ("J1-4P-TH-2.54", "2", "3V3"), ("J1-4P-TH-2.54", "3", "SDA"), ("J1-4P-TH-2.54", "4", "SCL")]`

## Verification
- Worker: `pytest tests/test_kicad.py -q` → 11 passed.
- Coordinator independent: `pytest tests/ -q` → 188 passed (2026-12-23).
- Code commit: `9903e7d`. Diff vs baseline: tests/test_kicad.py +4 lines only.
- Worker died after writing report head (no docs commit); coordinator completed this tail.

## EV proposal (not applied)
- In `test_accident_board_reports_foreign_net_short` add exact findings kind/level/clearance list.
- In `test_parse_inventory_counts` add exact fixed pads (footprint, id, net) list.
