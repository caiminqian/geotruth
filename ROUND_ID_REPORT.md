# Round ID Report

- Baseline: 9cecaca
- Code commit: b8a32b826008b139b1a8c874a7d5f64a128e3f92

## Pinned values

- `Pad(id="68", shape="rect", at=Point(27.0, -21.5), size=(2.7, 1.4), net="SCL", net_number=65).at == Point(27.0, -21.5)`
- `KiCadLayer(101, "In64.Cu", "signal").kind == "signal"`
- `Via(center=Point(24.0, 27.5), diameter_mm=3.3, net="SCL", net_number=65).net == "SCL"`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.64s`

## IE proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="69", shape="circle", at=kicad.Point(-27.5, 22.0), size=(2.7, 1.5), net="SDA", net_number=66).size == (2.7, 1.5)
assert kicad.KiCadLayer(102, "In65.Cu", "signal").id == 102
assert kicad.Via(center=kicad.Point(-24.5, 28.0), diameter_mm=3.35, net="SDA", net_number=66).center == kicad.Point(-24.5, 28.0)
```
