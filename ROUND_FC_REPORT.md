# Round FC Report

Baseline: `434d69c` (FB report; FB code `18d894c`).

## What was pinned

In `tests/test_kicad.py::test_parse_inventory_counts`, right after the FB `accident.traces` `layer_id` assertion, these 4 assertions were added verbatim:

```python
    assert [p.layer_names for p in fixed.pads] == [("*.Cu", "*.Mask")] * 8
    assert [p.layer_names for p in accident.pads] == [("F.Cu", "F.Paste", "F.Mask")] * 6 + [("*.Cu", "*.Mask")] * 4
    assert [(p.footprint_angle, p.pad_angle) for p in fixed.pads] == [(0.0, 0.0)] * 8
    assert [(p.footprint_angle, p.pad_angle) for p in accident.pads] == [(0.0, 0.0)] * 10
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp
TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.35s`.

Code commit: `ce1cb64` (`test(kicad): pin pad layer names and angles exactly`).

## FD proposal (verbatim, not applied)

In `test_parse_inventory_counts` add:
`assert [p.footprint for p in fixed.pads] == ["SHT40-MOD-4P-2.54"] * 4 + ["J1-4P-TH-2.54"] * 4`; add `assert [p.footprint for p in accident.pads] == ["SHT40-DFN-4"] * 4 + ["C-0603"] * 2 + ["J1-4P-TH-2.54"] * 4`; add `assert [p.id for p in fixed.pads] == ["1", "2", "3", "4", "1", "2", "3", "4"]`; add `assert [p.id for p in accident.pads] == ["1", "2", "3", "4", "1", "2", "1", "2", "3", "4"]`.
