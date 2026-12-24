# Round IK Report

- Baseline: `d7b76ef`
- Code commit: `844a65e`

## Pinned values

- Pad `id=75` size == `(3.1, 1.8)`
- `KiCadLayer(108, "In71.Cu", "signal").id == 108`
- Via center `Point(-26.5, 31.5)`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`

## IL proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="76", shape="rect", at=kicad.Point(30.0, -23.5), size=(3.2, 1.9), net="SCL", net_number=65).shape == "rect"
assert kicad.KiCadLayer(109, "In72.Cu", "signal").name == "In72.Cu"
assert kicad.Via(center=kicad.Point(27.0, 32.0), diameter_mm=3.7, net="SCL", net_number=65).diameter_mm == 3.7
```
