# Round IU Report

Baseline: b28dd75
Code commit: c301c64

## Pinned values
- Pad id 85: shape circle
- KiCadLayer 118: In81.Cu name
- Via: center Point(31.5, 36.5), diameter_mm 4.15

## Verification
Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.72s

## Note
The first session died after editing tests/test_kicad.py, before test and commit. This tail session only verified, committed, and reported the change; the 3 assert lines were already present in the working tree and were not re-inserted.

## IV proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="86", shape="rect", at=kicad.Point(35.0, -27.0), size=(3.6, 2.3), net="SCL", net_number=65).at == kicad.Point(35.0, -27.0)
assert kicad.KiCadLayer(119, "In82.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-31.5, 36.5), diameter_mm=4.2, net="SDA", net_number=66).net == "SDA"
```
