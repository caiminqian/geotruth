# Round GU Report

- Baseline: 4b5fbcc
- Code commit: 09a5137

## Pinned values

Added three assertions in `tests/test_kicad.py::test_parse_inventory_counts`:

- `Pad(id="33", shape="circle", at=Point(-13.5, 10.5), size=(0.9, 0.9), net="MOSI", net_number=30).net == "MOSI"`
- `KiCadLayer(66, "In29.Cu", "signal").id == 66`
- `Via(center=Point(10.5, -13.5), diameter_mm=1.55, net="MOSI", net_number=30).net == "MOSI"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.42s`

## GV proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="34", shape="rect", at=kicad.Point(14.0, -10.5), size=(1.6, 0.8), net="CS", net_number=31).net_number == 31
assert kicad.KiCadLayer(67, "In30.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-10.5, 14.0), diameter_mm=1.6, net="CS", net_number=31).net_number == 31
```
