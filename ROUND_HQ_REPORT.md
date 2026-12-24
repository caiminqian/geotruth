# GeoTruth Round HQ Report

- Baseline: `2433a3e`
- Code commit: `4bb4b81` (`test(kicad): pin Pad size, inner copper layer kind and Via diameter exactly`)

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `kicad.Pad(id="55", ...).size == (1.9, 0.9)`
- `kicad.KiCadLayer(88, "In51.Cu", "signal").kind == "signal"`
- `kicad.Via(center=kicad.Point(-20.5, 24.5), diameter_mm=2.65, ...).diameter_mm == 2.65`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.48s`

## HR proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="56", shape="circle", at=kicad.Point(24.0, 19.0), size=(2.0, 0.9), net="SCL", net_number=53).net == "SCL"
assert kicad.KiCadLayer(89, "In52.Cu", "signal").name == "In52.Cu"
assert kicad.Via(center=kicad.Point(21.0, -24.5), diameter_mm=2.7, net="SCL", net_number=53).net == "SCL"
```
