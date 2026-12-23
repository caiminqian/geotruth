# Round EZ Report

## Baseline
- Baseline commit: `5ff326c` (Round EY report).
- EY code commit: `5a29698`; coordinator verified full tests/ 188 passed; push_github.py `2e3ebce` synced ok=2.

## What was pinned
In `tests/test_kicad.py`, inside `test_parse_inventory_counts`, right after the `accident.pads` shape assertion added in EY, 4 assertions were inserted verbatim:

```python
assert [p.size for p in fixed.pads] == [(1.8, 1.8)] * 8
assert [p.size for p in accident.pads] == [(0.4, 0.5)] * 4 + [(0.9, 0.8)] * 2 + [(1.8, 1.8)] * 4
assert [p.drill for p in fixed.pads] == [1.0] * 8
assert [p.drill for p in accident.pads] == [None] * 6 + [1.0] * 4
```

## Verification
Command:

```
mkdir -p /dev/shm/geotruth-tmp; TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.27s`.

## Code commit
- `808446a` — `test(kicad): pin pad sizes and drills exactly` (only `tests/test_kicad.py`).

## FA proposal (verbatim, NOT applied)
In `test_parse_inventory_counts` add:

```python
assert [p.copper_layer_ids for p in fixed.pads] == [(0, 31)] * 8
assert [p.copper_layer_ids for p in accident.pads] == [(0,)] * 6 + [(0, 31)] * 4
assert [t.layer for t in fixed.traces] == ["F.Cu"] * 8
assert [t.layer for t in accident.traces] == ["F.Cu"] * 13
```
