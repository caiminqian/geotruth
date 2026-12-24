# Round IT Report

- Baseline: `1084b6e`
- Code commit: `373e3b0` (`test(kicad): pin Pad size, inner copper layer id and Via net number exactly`)

## Pinned values

Added in `tests/test_kicad.py` (`test_parse_inventory_counts`):
- `Pad(id="84", shape="rect", at=Point(34.0, -26.5), size=(3.5, 2.2), net="SCL", net_number=65).size == (3.5, 2.2)`
- `KiCadLayer(117, "In80.Cu", "signal").id == 117`
- `Via(center=Point(-31.0, 36.0), diameter_mm=4.1, net="SDA", net_number=66).net_number == 66`

## Verification

Command:
```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```
Result: `11 passed in 0.67s`

## IU proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="85", shape="circle", at=kicad.Point(-34.5, 27.0), size=(3.6, 2.3), net="SDA", net_number=66).shape == "circle"
assert kicad.KiCadLayer(118, "In81.Cu", "signal").name == "In81.Cu"
assert kicad.Via(center=kicad.Point(31.5, 36.5), diameter_mm=4.15, net="SCL", net_number=65).diameter_mm == 4.15
```
