# Round IQ Report

- Baseline: `790c437`
- Code commit: `df86576564ebee515d0e7b3d48c6363dd482105a` (`test(kicad): pin Pad size, inner copper layer id and Via center exactly`)

## Pinned values

- Pad `id="81"` size `(3.4, 2.1)`
- `KiCadLayer` 114 `In77.Cu` id `114`
- Via center `Point(29.5, 34.5)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.19s`

## Session note

The first session died on transport after the edit and test passed; this tail only committed the test file and wrote this report.

## IR proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="82", shape="rect", at=kicad.Point(33.0, -26.0), size=(3.5, 2.2), net="SCL", net_number=65).shape == "rect"
assert kicad.KiCadLayer(115, "In78.Cu", "signal").name == "In78.Cu"
assert kicad.Via(center=kicad.Point(-30.0, 35.0), diameter_mm=4.0, net="SDA", net_number=66).diameter_mm == 4.0
```
