# Round EY Report

Baseline: `2e3ebce` (EX report; EX code `9477c47`, full tests/ 188 passed, push_github.py `955b553` synced ok=2). Pack2 (pack1 402 exhausted).

## What was pinned

In `tests/test_kicad.py`, `test_parse_inventory_counts`, 4 assertions were inserted directly after the `accident.pads` `net_number` assertion:

```python
assert [t.net_number for t in fixed.traces] == [2, 2, 1, 1, 3, 3, 4, 4]
assert [t.net_number for t in accident.traces] == [3, 3, 3, 1, 1, 2, 2, 2, 4, 4, 4, 2, 1]
assert [p.shape for p in fixed.pads] == ["circle"] * 8
assert [p.shape for p in accident.pads] == ["rect"] * 6 + ["circle"] * 4
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp
TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.29s`.

Code commit: `5a29698` (`test(kicad): pin trace net numbers and pad shapes exactly`).

## EZ proposal (verbatim, not applied)

In `test_parse_inventory_counts` add:

```python
assert [p.size for p in fixed.pads] == [(1.8, 1.8)] * 8
assert [p.size for p in accident.pads] == [(0.4, 0.5)] * 4 + [(0.9, 0.8)] * 2 + [(1.8, 1.8)] * 4
assert [p.drill for p in fixed.pads] == [1.0] * 8
assert [p.drill for p in accident.pads] == [None] * 6 + [1.0] * 4
```
