# Round GE Report

- Baseline: `d6482c1`
- Code commit: `be1badf` (`be1badf1945eafbcbde4bb3fad3a9f3f8be62fff`)

## Pinned values

Inserted in `tests/test_kicad.py` inside `test_parse_inventory_counts` (after the Round GD Via assert):

- `Pad(id="17", shape="oval", ...).shape == "oval"`
- `KiCadLayer(50, "In13.Cu", "signal").name == "In13.Cu"`
- `Via(center=Point(4.25, -6.0), diameter_mm=0.75, ...).diameter_mm == 0.75`

## Verification

Command:

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.36s`

## GF proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="18", shape="circle", at=kicad.Point(6.0, 3.5), size=(0.8, 0.8), net="SDA", net_number=15).net == "SDA"
assert kicad.KiCadLayer(51, "In14.Cu", "signal").id == 51
assert kicad.Via(center=kicad.Point(-2.25, 5.5), diameter_mm=0.8, net="SDA", net_number=15).net == "SDA"
```
