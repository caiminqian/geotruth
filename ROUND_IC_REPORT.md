# Round IC Report

- Baseline: b5076e5
- Code commit: f4619bf

## Pinned values

- `Pad(id="67", shape="circle", at=Point(-26.5, 21.5), size=(2.6, 1.4), net="SDA", net_number=64).net == "SDA"`
- `KiCadLayer(100, "In63.Cu", "signal").name == "In63.Cu"`
- `Via(center=Point(-23.5, 27.5), diameter_mm=3.25, net="SDA", net_number=64).diameter_mm == 3.25`

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.61s`

## ID proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="68", shape="rect", at=kicad.Point(27.0, -21.5), size=(2.7, 1.4), net="SCL", net_number=65).at == kicad.Point(27.0, -21.5)
assert kicad.KiCadLayer(101, "In64.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(24.0, 27.5), diameter_mm=3.3, net="SCL", net_number=65).net == "SCL"
```
