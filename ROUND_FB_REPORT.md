# Round FB Report

## Baseline
- Baseline commit: `046e609` (FA report; FA code `a1ddaca`, coordinator verified full `tests/` 188 passed, `push_github.py` `204891d` synced ok=2).

## What was pinned
In `tests/test_kicad.py::test_parse_inventory_counts`, immediately after the `accident.traces` layer assertion, four assertions were added:

```python
assert [p.copper_layer_names for p in fixed.pads] == [("F.Cu", "B.Cu")] * 8
assert [p.copper_layer_names for p in accident.pads] == [("F.Cu",)] * 6 + [("F.Cu", "B.Cu")] * 4
assert [t.layer_id for t in fixed.traces] == [0] * 8
assert [t.layer_id for t in accident.traces] == [0] * 13
```

## Verification
`pytest tests/test_kicad.py -q` = `11 passed in 0.27s` (per opencode-round-fb.log).
Code commit: `18d894c`.

## Coordinator verification (tail completion)
Process died after writing the first report chunk, before finishing/committing it; only the report tail+commit was missing. Coordinator independently verified: diff `046e609..18d894c` is exactly the 4 assertions above; full `pytest tests/ -q` = `188 passed in 80.53s`.

## FC proposal (verbatim, NOT applied)
In `test_parse_inventory_counts`, after the FB assertions, add:
```python
    assert [p.layer_names for p in fixed.pads] == [("*.Cu", "*.Mask")] * 8
    assert [p.layer_names for p in accident.pads] == [("F.Cu", "F.Paste", "F.Mask")] * 6 + [("*.Cu", "*.Mask")] * 4
    assert [(p.footprint_angle, p.pad_angle) for p in fixed.pads] == [(0.0, 0.0)] * 8
    assert [(p.footprint_angle, p.pad_angle) for p in accident.pads] == [(0.0, 0.0)] * 10
```
