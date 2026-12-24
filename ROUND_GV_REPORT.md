# Round GV Report

Baseline: 343df43

Code commit: f787a83

## Pinned values

Added to `tests/test_kicad.py` in `test_parse_inventory_counts`:

- `Pad(id="34", shape="rect", at=Point(14.0, -10.5), size=(1.6, 0.8), net="CS", net_number=31).net_number == 31`
- `KiCadLayer(67, "In30.Cu", "signal").kind == "signal"`
- `Via(center=Point(-10.5, 14.0), diameter_mm=1.6, net="CS", net_number=31).net_number == 31`

## Verification

Command:
```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## GW proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="35", shape="oval", at=kicad.Point(-14.5, 11.0), size=(1.2, 0.7), net="RESET", net_number=32).shape == "oval"
assert kicad.KiCadLayer(68, "In31.Cu", "signal").name == "In31.Cu"
assert kicad.Via(center=kicad.Point(11.0, -14.5), diameter_mm=1.65, net="RESET", net_number=32).diameter_mm == 1.65
```
