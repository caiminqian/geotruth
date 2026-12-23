# Round FH Report

Baseline: `2b7efaa` (FG report; FG code `194731e`).

## What was pinned

In `tests/test_kicad.py::test_parse_inventory_counts`, immediately after the `accident.traces` `t.start` assertion line from FG, two assertions were added:

```python
assert [(t.end.x, t.end.y) for t in fixed.traces] == [(46.54, 4.19), (46.54, 8.0), (44.0, 6.73), (44.0, 8.0), (49.08, 9.27), (49.08, 8.0), (51.62, 11.81), (51.62, 8.0)]
assert [(t.end.x, t.end.y) for t in accident.traces] == [(5.5, 4.0), (35.08, 4.0), (35.08, 6.0), (32.54, 5.5), (32.54, 6.0), (6.5, 7.2), (30.0, 7.2), (30.0, 6.0), (5.5, 8.0), (37.62, 8.0), (37.62, 6.0), (9.2, 7.2), (10.8, 5.6)]
```

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp
TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.26s`.

Code commit: `38d44b3`.

## FI proposal (verbatim, not applied)

in test_parse_inventory_counts add assert fixed.nets == {0: "", 1: "GND", 2: "3V3", 3: "SDA", 4: "SCL"}; add assert accident.nets == {0: "", 1: "GND", 2: "3V3", 3: "SDA", 4: "SCL"}; add assert (fixed.version, fixed.generator, fixed.vias) == ("20211014", "sht40-mod-fpc-gen", ()); add assert (accident.version, accident.generator, accident.vias) == ("20211014", "sht40-fpc-gen", ()).
