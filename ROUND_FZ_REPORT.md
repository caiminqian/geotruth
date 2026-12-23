# Round FZ Report

- Baseline: 0d13bb0
- Code commit: 38202c4

## Pinned values (tests/test_kicad.py)

- `kicad.Pad(id="12", shape="circle", at=kicad.Point(3.25, -1.75), size=(0.9, 0.9), net="SDA", net_number=9).number == "12"`
- `kicad.KiCadLayer(45, "In8.Cu", "signal").is_copper is True`
- `kicad.Via(center=kicad.Point(5.5, 4.5), diameter_mm=0.75, net="SDA", net_number=9).net == "SDA"`

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: 11 passed in 0.32s

## GA proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="13", shape="rect", at=kicad.Point(-3.5, 0.75), size=(1.0, 0.6), net="MOSI", net_number=10).shape == "rect"
assert kicad.KiCadLayer(46, "In9.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-6.5, 2.5), diameter_mm=0.55, net="MOSI", net_number=10).net_number == 10
```
