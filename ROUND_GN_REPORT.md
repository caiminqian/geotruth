# Round GN Report

- Baseline: `dcb6b25`
- Code commit: `b95168a`

## Pinned values

```python
assert kicad.Pad(id="26", shape="rect", at=kicad.Point(10.0, -7.5), size=(1.3, 0.8), net="MISO", net_number=23).shape == "rect"
assert kicad.KiCadLayer(59, "In22.Cu", "signal").name == "In22.Cu"
assert kicad.Via(center=kicad.Point(-7.5, 10.0), diameter_mm=1.2, net="MISO", net_number=23).diameter_mm == 1.2
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## GO proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="27", shape="oval", at=kicad.Point(-10.5, 8.0), size=(1.2, 0.7), net="CS", net_number=24).net == "CS"
assert kicad.KiCadLayer(60, "In23.Cu", "signal").id == 60
assert kicad.Via(center=kicad.Point(8.0, -10.5), diameter_mm=1.25, net="CS", net_number=24).net == "CS"
```
