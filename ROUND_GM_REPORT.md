# Round GM Report

- Baseline: bf3bf0f
- Code commit: 300de77

## Pinned values

Added 3 assertions to `test_parse_inventory_counts` in `tests/test_kicad.py` right after the Round GL Via assert:

- `Pad(id="25", shape="circle", at=Point(-9.5, 7.0), size=(0.8, 0.8), net="MOSI", net_number=22).net_number == 22`
- `KiCadLayer(58, "In21.Cu", "signal").kind == "signal"`
- `Via(center=Point(7.0, -9.5), diameter_mm=1.15, net="MOSI", net_number=22).net_number == 22`

## Verification

Command:

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.40s`.

## GN proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="26", shape="rect", at=kicad.Point(10.0, -7.5), size=(1.3, 0.8), net="MISO", net_number=23).shape == "rect"
assert kicad.KiCadLayer(59, "In22.Cu", "signal").name == "In22.Cu"
assert kicad.Via(center=kicad.Point(-7.5, 10.0), diameter_mm=1.2, net="MISO", net_number=23).diameter_mm == 1.2
```
