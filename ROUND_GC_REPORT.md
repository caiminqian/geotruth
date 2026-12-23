# Round GC Report

- Baseline: 8f4cdc9
- Code commit: e27e56f
- Change: 3 GC assertion lines in `tests/test_kicad.py` (uncommitted before this round; committed as-is, no code edits).

## Pinned values (3 GC lines)

```python
assert kicad.Pad(id="15", shape="roundrect", at=kicad.Point(-1.25, 4.5), size=(1.1, 0.7), net="CS", net_number=12).net_number == 12
assert kicad.KiCadLayer(48, "In11.Cu", "signal").id == 48
assert kicad.Via(center=kicad.Point(-8.0, 1.5), diameter_mm=0.65, net="CS", net_number=12).net == "CS"
```

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.20s`

## GD proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="16", shape="trapezoid", at=kicad.Point(3.75, 1.25), size=(0.9, 0.9), net="RESET", net_number=13).shape == "trapezoid"
assert kicad.KiCadLayer(49, "In12.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(0.5, -7.5), diameter_mm=0.7, net="RESET", net_number=13).net_number == 13
```
