# Round FA Report

Baseline: `204891d` (docs: add Round EZ report; EZ code `808446a`).

## What was pinned

In `tests/test_kicad.py::test_parse_inventory_counts`, immediately after the EZ `accident.pads` drill assertion, four exact assertions were added:

```python
    assert [p.copper_layer_ids for p in fixed.pads] == [(0, 31)] * 8
    assert [p.copper_layer_ids for p in accident.pads] == [(0,)] * 6 + [(0, 31)] * 4
    assert [t.layer for t in fixed.traces] == ["F.Cu"] * 8
    assert [t.layer for t in accident.traces] == ["F.Cu"] * 13
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp
TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `........... [100%] 11 passed in 0.27s`.

Code commit: `a1ddaca` (`test(kicad): pin pad copper layers and trace layers exactly`).

## Coordinator verification (tail completion)
Process died with Transport socket-closed after writing this report, before committing it; only the report commit was missing. Coordinator independently verified: diff `204891d..a1ddaca` is exactly the 4 assertions above in `tests/test_kicad.py`; full `pytest tests/ -q` = `188 passed in 85.92s`.

## FB proposal (verbatim, NOT applied)
In `test_parse_inventory_counts`, immediately after the FA trace-layer assertions, add:

```python
    assert [p.copper_layer_names for p in fixed.pads] == [("F.Cu", "B.Cu")] * 8
    assert [p.copper_layer_names for p in accident.pads] == [("F.Cu",)] * 6 + [("F.Cu", "B.Cu")] * 4
    assert [t.layer_id for t in fixed.traces] == [0] * 8
    assert [t.layer_id for t in accident.traces] == [0] * 13
```
