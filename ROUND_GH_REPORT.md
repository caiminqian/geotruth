# Round GH Report

- Baseline: 21dd8c9
- Code commit: f2eb466 (test(kicad): pin Pad shape, inner copper layer name and Via diameter exactly)

## Pinned values

Added three assertions in `test_parse_inventory_counts` immediately after the Round GG Via assert:

- `Pad(id="20", shape="oval", at=Point(7.5, -4.5), size=(1.2, 0.7), net="RX", net_number=17).shape == "oval"`
- `KiCadLayer(53, "In16.Cu", "signal").name == "In16.Cu"`
- `Via(center=Point(-4.0, -7.0), diameter_mm=0.9, net="RX", net_number=17).diameter_mm == 0.9`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.33s.

## GI proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="21", shape="roundrect", at=kicad.Point(-7.5, 5.0), size=(1.1, 0.6), net="RST", net_number=18).net == "RST"
assert kicad.KiCadLayer(54, "In17.Cu", "signal").id == 54
assert kicad.Via(center=kicad.Point(5.0, -7.5), diameter_mm=0.95, net="RST", net_number=18).net == "RST"
```
