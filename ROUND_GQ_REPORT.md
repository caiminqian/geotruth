# Round GQ Report

- Baseline: 795b7f3
- Code commit: 4140704b683a924b9e225298c932993b11905aa7 (4140704)

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `Pad(id="29", shape="rect", at=Point(-11.5, 9.0), size=(1.4, 0.6), net="SDA", net_number=26).shape == "rect"`
- `KiCadLayer(62, "In25.Cu", "signal").name == "In25.Cu"`
- `Via(center=Point(9.0, -11.5), diameter_mm=1.35, net="SDA", net_number=26).diameter_mm == 1.35`

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: 11 passed in 0.40s.

## GR proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="30", shape="oval", at=kicad.Point(12.0, -9.0), size=(1.0, 0.8), net="MOSI", net_number=27).net == "MOSI"
assert kicad.KiCadLayer(63, "In26.Cu", "signal").id == 63
assert kicad.Via(center=kicad.Point(-9.0, 12.0), diameter_mm=1.4, net="MOSI", net_number=27).net == "MOSI"
```
