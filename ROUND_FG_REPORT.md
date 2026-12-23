# Round FG Report

## Baseline

- `7cc5210` (Round FF report; FF code `9c59c4d`).

## What was pinned

In `tests/test_kicad.py::test_parse_inventory_counts`, immediately after the `accident.pads` `p.footprint_at` assertion inserted in FF, two exact assertions on trace start points were added:

```python
assert [(t.start.x, t.start.y) for t in fixed.traces] == [(29.0, 4.19), (46.54, 4.19), (29.0, 6.73), (44.0, 6.73), (29.0, 9.27), (49.08, 9.27), (29.0, 11.81), (51.62, 11.81)]
assert [(t.start.x, t.start.y) for t in accident.traces] == [(5.5, 5.5), (5.5, 4.0), (35.08, 4.0), (6.5, 5.5), (32.54, 5.5), (6.5, 6.5), (6.5, 7.2), (30.0, 7.2), (5.5, 6.5), (5.5, 8.0), (37.62, 8.0), (9.2, 6.0), (10.8, 6.0)]
```

## Verification

```
TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
...........                                                              [100%]
11 passed in 0.15s
```

## Code commit

- Hash: `194731e` (`test(kicad): pin trace start points exactly`)

## FH proposal (verbatim, NOT applied)

In `test_parse_inventory_counts`:

```python
assert [(t.end.x, t.end.y) for t in fixed.traces] == [(46.54, 4.19), (46.54, 8.0), (44.0, 6.73), (44.0, 8.0), (49.08, 9.27), (49.08, 8.0), (51.62, 11.81), (51.62, 8.0)]
assert [(t.end.x, t.end.y) for t in accident.traces] == [(5.5, 4.0), (35.08, 4.0), (35.08, 6.0), (32.54, 5.5), (32.54, 6.0), (6.5, 7.2), (30.0, 7.2), (30.0, 6.0), (5.5, 8.0), (37.62, 8.0), (37.62, 6.0), (9.2, 7.2), (10.8, 5.6)]
```
