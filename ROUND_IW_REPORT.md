# Round IW Report

- Baseline: `8692e38`
- Code commit: `54f82c9`

## Pinned values

Added to `tests/test_kicad.py` in `test_parse_inventory_counts`:
- `Pad(id="87", shape="circle", at=Point(-35.5, 28.0), size=(3.7, 2.4), net="SDA", net_number=66)` -> `.size == (3.7, 2.4)`
- `KiCadLayer(120, "In83.Cu", "signal")` -> `.id == 120`
- `Via(center=Point(32.0, 37.0), diameter_mm=4.25, net="SCL", net_number=65)` -> `.net_number == 65`

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: **11 passed** in 0.75s

## IX proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="88", shape="rect", at=kicad.Point(36.0, -28.0), size=(3.7, 2.4), net="SCL", net_number=65).shape == "rect"
assert kicad.KiCadLayer(121, "In84.Cu", "signal").name == "In84.Cu"
assert kicad.Via(center=kicad.Point(-32.5, 37.5), diameter_mm=4.3, net="SDA", net_number=66).center == kicad.Point(-32.5, 37.5)
```
