# Round FD Report

- Baseline: `5c16dc3` (FC report; FC code `ce1cb64`, `tests/test_kicad.py` 11 passed, `push_github.py` `434d69c` synced ok=2).
- Code commit: `908fb87` — `test(kicad): pin pad footprints and ids exactly`
- Scope: only `tests/test_kicad.py` edited plus this new report. No production code touched, no push.

## What was pinned

In `test_parse_inventory_counts`, immediately after the FC-inserted `footprint_angle`/`pad_angle` assertion lines, four exact assertions were added:

```python
assert [p.footprint for p in fixed.pads] == ["SHT40-MOD-4P-2.54"] * 4 + ["J1-4P-TH-2.54"] * 4
assert [p.footprint for p in accident.pads] == ["SHT40-DFN-4"] * 4 + ["C-0603"] * 2 + ["J1-4P-TH-2.54"] * 4
assert [p.id for p in fixed.pads] == ["1", "2", "3", "4", "1", "2", "3", "4"]
assert [p.id for p in accident.pads] == ["1", "2", "3", "4", "1", "2", "1", "2", "3", "4"]
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp; TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.29s`.

## FE proposal (verbatim, not applied)

In `test_parse_inventory_counts` add:

```python
assert [(p.at.x, p.at.y) for p in fixed.pads] == [(29.0, 4.19), (29.0, 6.73), (29.0, 9.27), (29.0, 11.81), (44.0, 8.0), (46.54, 8.0), (49.08, 8.0), (51.62, 8.0)]
assert [(p.at.x, p.at.y) for p in accident.pads] == [(5.5, 5.5), (5.5, 6.5), (6.5, 6.5), (6.5, 5.5), (9.2, 6.0), (10.8, 6.0), (30.0, 6.0), (32.54, 6.0), (35.08, 6.0), (37.62, 6.0)]
```
