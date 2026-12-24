# Round HH Report

Baseline: 13bce9f
Code commit: 5404eb9 — test(kicad): pin Pad size, inner copper layer kind and Via net number exactly

## Pinned values

Added 3 assertions to `test_parse_inventory_counts` in `tests/test_kicad.py`:

- `Pad(id="46", shape="rect", at=Point(20.0, -14.0), size=(1.2, 1.0), net="IRQ", net_number=43)` — pins `.size == (1.2, 1.0)`
- `KiCadLayer(79, "In42.Cu", "signal")` — pins `.kind == "signal"`
- `Via(center=Point(-16.0, 19.5), diameter_mm=2.2, net="IRQ", net_number=43)` — pins `.net_number == 43`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## HI proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="47", shape="circle", at=kicad.Point(-20.5, 14.5), size=(1.0, 1.0), net="CS", net_number=44).shape == "circle"
assert kicad.KiCadLayer(80, "In43.Cu", "signal").name == "In43.Cu"
assert kicad.Via(center=kicad.Point(16.5, -20.5), diameter_mm=2.25, net="CS", net_number=44).diameter_mm == 2.25
```
