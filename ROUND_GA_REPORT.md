# Round GA Report

Baseline: `83d2556`

Code commit: `01c86c0` — `test(kicad): pin Pad shape, inner copper layer kind and Via net number exactly`

## Pinned values

Added to `tests/test_kicad.py` inside `test_parse_inventory_counts` (immediately after the Round FZ Via assert):

- `Pad(id="13", shape="rect", at=Point(-3.5, 0.75), size=(1.0, 0.6), net="MOSI", net_number=10).shape == "rect"`
- `KiCadLayer(46, "In9.Cu", "signal").kind == "signal"`
- `Via(center=Point(-6.5, 2.5), diameter_mm=0.55, net="MOSI", net_number=10).net_number == 10`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.35s`

## GB proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="14", shape="oval", at=kicad.Point(2.5, -3.25), size=(0.8, 1.2), net="MISO", net_number=11).net == "MISO"
assert kicad.KiCadLayer(47, "In10.Cu", "signal").name == "In10.Cu"
assert kicad.Via(center=kicad.Point(7.0, -2.0), diameter_mm=0.6, net="MISO", net_number=11).diameter_mm == 0.6
```
