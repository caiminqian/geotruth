# Round GY Report

Baseline: 032402e

Code commit: 031a9dd (`test(kicad): pin Pad net number, inner copper layer kind and Via net number exactly`)

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `kicad.Pad(id="37", shape="circle", at=kicad.Point(-15.5, 11.5), size=(1.0, 1.0), net="SWCLK", net_number=34).net_number == 34`
- `kicad.KiCadLayer(70, "In33.Cu", "signal").kind == "signal"`
- `kicad.Via(center=kicad.Point(11.5, -15.5), diameter_mm=1.75, net="SWCLK", net_number=34).net_number == 34`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.41s

## GZ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="38", shape="rect", at=kicad.Point(16.0, -11.5), size=(1.5, 0.8), net="TX", net_number=35).shape == "rect"
assert kicad.KiCadLayer(71, "In34.Cu", "signal").name == "In34.Cu"
assert kicad.Via(center=kicad.Point(-12.0, 16.0), diameter_mm=1.8, net="TX", net_number=35).diameter_mm == 1.8
```
