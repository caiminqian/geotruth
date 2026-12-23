# Round GL Report

- Baseline: `103ab82`
- Code commit: `2d7c6d6` (3 GL assert lines in `tests/test_kicad.py`)

## Pinned values (GL)

```python
assert kicad.Pad(id="24", shape="oval", at=kicad.Point(9.0, -6.5), size=(1.2, 0.7), net="SDA", net_number=21).net == "SDA"
assert kicad.KiCadLayer(57, "In20.Cu", "signal").id == 57
assert kicad.Via(center=kicad.Point(-6.5, 9.0), diameter_mm=1.1, net="SDA", net_number=21).net == "SDA"
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed

## GM proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="25", shape="circle", at=kicad.Point(-9.5, 7.0), size=(0.8, 0.8), net="MOSI", net_number=22).net_number == 22
assert kicad.KiCadLayer(58, "In21.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(7.0, -9.5), diameter_mm=1.15, net="MOSI", net_number=22).net_number == 22
```
