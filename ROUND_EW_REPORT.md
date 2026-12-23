# Round EW Report

Baseline: `ef1b1e7` (docs: add Round EV report).

## Pinned assertions

In `tests/test_kicad.py::test_parse_inventory_counts`, three assertions pin (code commit `20338b2`):

1. `accident.pads` full `(footprint, id, net)` list.
2. `fixed.traces` net order.
3. `accident.traces` net order.

## Verification

- `pytest tests/test_kicad.py -q`: 11 passed (worker).
- Full `tests/`: 188 passed (coordinator).

## EX proposal (verbatim, NOT applied)

In `test_parse_inventory_counts` add:

```python
assert [t.width_mm for t in fixed.traces] == [0.3, 0.3, 0.3, 0.3, 0.25, 0.25, 0.25, 0.25]
assert [t.width_mm for t in accident.traces] == [0.25, 0.25, 0.25, 0.3, 0.3, 0.3, 0.3, 0.3, 0.25, 0.25, 0.25, 0.25, 0.25]
assert [p.net_number for p in fixed.pads] == [2, 1, 3, 4, 1, 2, 3, 4]
assert [p.net_number for p in accident.pads] == [3, 4, 2, 1, 2, 1, 2, 1, 3, 4]
```
