# Round HA Report

Baseline: 248cdd7

Code commit: 8118801

## Pinned values

- `kicad.Pad(id="39", shape="oval", at=kicad.Point(-16.5, 12.0), size=(1.1, 0.7), net="RX", net_number=36).net == "RX"`
- `kicad.KiCadLayer(72, "In35.Cu", "signal").id == 72`
- `kicad.Via(center=kicad.Point(12.5, -16.5), diameter_mm=1.85, net="RX", net_number=36).net == "RX"`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.39s`

## HB proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="40", shape="circle", at=kicad.Point(17.0, -12.0), size=(0.9, 0.9), net="SCL", net_number=37).net_number == 37
assert kicad.KiCadLayer(73, "In36.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-12.5, 17.0), diameter_mm=1.9, net="SCL", net_number=37).net_number == 37
```
