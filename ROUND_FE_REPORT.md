# Round FE Report

- Baseline: `e01cd63` (FD report; FD code `908fb87`, coordinator verified `tests/test_kicad.py` 11 passed and full `tests/` 188 passed, `push_github.py` `5c16dc3` synced ok=2).
- Code commit: `e2c6a76` — `test(kicad): pin pad positions exactly`
- Scope: only `tests/test_kicad.py` edited plus this new report. No production code touched, no push.
- Note: FE opencode process (pack2) edited and passed tests, then exited before commit/report (wrapper log has start line, no rc line); coordinator independently verified and committed code + this report, same as FB/FD tail pattern.

## What was pinned

In `test_parse_inventory_counts`, immediately after the FD-inserted `p.id` assertion lines, two exact assertions were added:

```python
assert [(p.at.x, p.at.y) for p in fixed.pads] == [(29.0, 4.19), (29.0, 6.73), (29.0, 9.27), (29.0, 11.81), (44.0, 8.0), (46.54, 8.0), (49.08, 8.0), (51.62, 8.0)]
assert [(p.at.x, p.at.y) for p in accident.pads] == [(5.5, 5.5), (5.5, 6.5), (6.5, 6.5), (6.5, 5.5), (9.2, 6.0), (10.8, 6.0), (30.0, 6.0), (32.54, 6.0), (35.08, 6.0), (37.62, 6.0)]
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp; TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.19s` (coordinator rerun; FE process log also showed 11 passed).

## FF proposal (verbatim, not applied; coordinator-measured)

In `test_parse_inventory_counts` add:

```python
assert [(p.footprint_at.x, p.footprint_at.y) for p in fixed.pads] == [(0.0, 0.0)] * 8
assert [(p.footprint_at.x, p.footprint_at.y) for p in accident.pads] == [(6.0, 6.0)] * 4 + [(10.0, 6.0)] * 2 + [(33.81, 6.0)] * 4
```
