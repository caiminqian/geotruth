# Round FF Report

- Baseline: `2ccabba` (FE report; FE code `e2c6a76`, coordinator verified `tests/test_kicad.py` 11 passed, `push_github.py` `e01cd63` synced ok=2).
- Code commit: `9c59c4d` — `test(kicad): pin pad footprint origins exactly`
- Scope: only `tests/test_kicad.py` edited plus this new report. No production code touched, no push.
- Note: FF opencode process (pack2) edited the 2 lines then exited before commit/report (same tail pattern as FB/FD/FE); coordinator independently verified and committed code + this report.

## What was pinned

In `test_parse_inventory_counts`, immediately after the FE-inserted `p.at` assertion lines, two exact assertions were added:

```python
assert [(p.footprint_at.x, p.footprint_at.y) for p in fixed.pads] == [(0.0, 0.0)] * 8
assert [(p.footprint_at.x, p.footprint_at.y) for p in accident.pads] == [(6.0, 6.0)] * 4 + [(10.0, 6.0)] * 2 + [(33.81, 6.0)] * 4
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp; TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.26s` (coordinator rerun).

## FG proposal (verbatim, not applied; coordinator-measured)

In `test_parse_inventory_counts` add:

```python
assert [(t.start.x, t.start.y) for t in fixed.traces] == [(29.0, 4.19), (46.54, 4.19), (29.0, 6.73), (44.0, 6.73), (29.0, 9.27), (49.08, 9.27), (29.0, 11.81), (51.62, 11.81)]
assert [(t.start.x, t.start.y) for t in accident.traces] == [(5.5, 5.5), (5.5, 4.0), (35.08, 4.0), (6.5, 5.5), (32.54, 5.5), (6.5, 6.5), (6.5, 7.2), (30.0, 7.2), (5.5, 6.5), (5.5, 8.0), (37.62, 8.0), (9.2, 6.0), (10.8, 6.0)]
```
