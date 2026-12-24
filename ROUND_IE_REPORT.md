# Round IE Report

- Baseline: bd5b7c1
- Code commit: 9bab91dbff7a19edb8ccdd7d7eaa6a3a3bb6f3fe

## Pinned values

- `Pad(id="69", shape="circle", at=Point(-27.5, 22.0), size=(2.7, 1.5), net="SDA", net_number=66).size == (2.7, 1.5)`
- `KiCadLayer(102, "In65.Cu", "signal").id == 102`
- `Via(center=Point(-24.5, 28.0), diameter_mm=3.35, net="SDA", net_number=66).center == Point(-24.5, 28.0)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.64s`

## IF proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="70", shape="rect", at=kicad.Point(28.0, -22.0), size=(2.8, 1.6), net="SCL", net_number=65).shape == "rect"
assert kicad.KiCadLayer(103, "In66.Cu", "signal").name == "In66.Cu"
assert kicad.Via(center=kicad.Point(25.0, 29.0), diameter_mm=3.4, net="SCL", net_number=65).diameter_mm == 3.4
```
