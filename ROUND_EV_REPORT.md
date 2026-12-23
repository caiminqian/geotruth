# GeoTruth Round EV Report

- Baseline: `281dd7b` (EU report; EU code `9903e7d`, coordinator verified full tests/ 188 passed, `push_github.py` `5420580` synced ok=2).
- Code commit: `2e0c257` — `test(kicad): pin fixed pad list and accident findings clearance exactly`.
- Scope: only `tests/test_kicad.py` edited (2 insertions); no production code changed; no push.

## What was pinned

In `test_parse_inventory_counts`, right after the line asserting the sorted accident pad-net set, inserted verbatim:

```python
    assert [(p.footprint, p.id, p.net) for p in fixed.pads] == [("SHT40-MOD-4P-2.54", "1", "3V3"), ("SHT40-MOD-4P-2.54", "2", "GND"), ("SHT40-MOD-4P-2.54", "3", "SDA"), ("SHT40-MOD-4P-2.54", "4", "SCL"), ("J1-4P-TH-2.54", "1", "GND"), ("J1-4P-TH-2.54", "2", "3V3"), ("J1-4P-TH-2.54", "3", "SDA"), ("J1-4P-TH-2.54", "4", "SCL")]
```

In `test_accident_board_reports_foreign_net_short`, right after `findings = kicad.check_kicad_pcb(ACCIDENT)`, inserted verbatim:

```python
    assert [(f.kind, f.level, f.detail["clearance"]) for f in findings] == [("SPACING_VIOLATION", "HARD", 3.937), ("FOREIGN_NET_SHORT", "HARD", -15.748)]
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.25s`.

## EW proposal (verbatim; not applied)

In `test_parse_inventory_counts` add:

```python
    assert [(p.footprint, p.id, p.net) for p in accident.pads] == [("SHT40-DFN-4", "1", "SDA"), ("SHT40-DFN-4", "2", "SCL"), ("SHT40-DFN-4", "3", "3V3"), ("SHT40-DFN-4", "4", "GND"), ("C-0603", "1", "3V3"), ("C-0603", "2", "GND"), ("J1-4P-TH-2.54", "1", "3V3"), ("J1-4P-TH-2.54", "2", "GND"), ("J1-4P-TH-2.54", "3", "SDA"), ("J1-4P-TH-2.54", "4", "SCL")]
    assert [t.net for t in fixed.traces] == ["3V3", "3V3", "GND", "GND", "SDA", "SDA", "SCL", "SCL"]
    assert [t.net for t in accident.traces] == ["SDA", "SDA", "SDA", "GND", "GND", "3V3", "3V3", "3V3", "SCL", "SCL", "SCL", "3V3", "GND"]
```

This proposal is copied verbatim and not applied in Round EV.
