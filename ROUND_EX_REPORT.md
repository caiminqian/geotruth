# Round EX Report

Baseline: `955b553`
Code commit: `9477c47` (`test(kicad): pin trace widths and pad net numbers exactly`)

## Pinned assertions (`tests/test_kicad.py`, `test_parse_inventory_counts`)

Four assertions added:
- `fixed.traces` `width_mm` == `[0.3, 0.3, 0.3, 0.3, 0.25, 0.25, 0.25, 0.25]`
- `accident.traces` `width_mm` == `[0.25, 0.25, 0.25, 0.3, 0.3, 0.3, 0.3, 0.3, 0.25, 0.25, 0.25, 0.25, 0.25]`
- `fixed.pads` `net_number` == `[2, 1, 3, 4, 1, 2, 3, 4]`
- `accident.pads` `net_number` == `[3, 4, 2, 1, 2, 1, 2, 1, 3, 4]`

## Verification

`pytest tests/test_kicad.py -q` -> 11 passed (worker and coordinator).

## EY proposal (verbatim, NOT applied)
In test_parse_inventory_counts add assert [t.net_number for t in fixed.traces] == [2, 2, 1, 1, 3, 3, 4, 4]; add assert [t.net_number for t in accident.traces] == [3, 3, 3, 1, 1, 2, 2, 2, 4, 4, 4, 2, 1]; add assert [p.shape for p in fixed.pads] == ["circle"] * 8; add assert [p.shape for p in accident.pads] == ["rect"] * 6 + ["circle"] * 4.
