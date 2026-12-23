# Round GI Report

- Baseline: 843e1d4
- Code commit: e968ed3

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `Pad(id="21", shape="roundrect", at=Point(-7.5, 5.0), size=(1.1, 0.6), net="RST", net_number=18).net == "RST"`
- `KiCadLayer(54, "In17.Cu", "signal").id == 54`
- `Via(center=Point(5.0, -7.5), diameter_mm=0.95, net="RST", net_number=18).net == "RST"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.36s`

## GJ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="22", shape="circle", at=kicad.Point(8.0, 5.5), size=(0.9, 0.9), net="EN", net_number=19).net_number == 19
assert kicad.KiCadLayer(55, "In18.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-5.5, 8.0), diameter_mm=1.0, net="EN", net_number=19).net_number == 19
```
