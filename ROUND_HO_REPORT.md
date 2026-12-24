# Round HO Report

- Baseline: b08bbf5
- Code commit: 8b48b35

## Pinned values

- `kicad.Pad(id="53", shape="oval", at=kicad.Point(-23.0, 17.5), size=(1.7, 0.8), net="SDA", net_number=50).shape == "oval"`
- `kicad.KiCadLayer(86, "In49.Cu", "signal").name == "In49.Cu"`
- `kicad.Via(center=kicad.Point(19.5, -23.5), diameter_mm=2.55, net="SDA", net_number=50).net == "SDA"`

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: 11 passed.

## HP proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="54", shape="circle", at=kicad.Point(23.0, 18.0), size=(1.8, 0.9), net="SCL", net_number=51).at == kicad.Point(23.0, 18.0)
    assert kicad.KiCadLayer(87, "In50.Cu", "signal").id == 87
    assert kicad.Via(center=kicad.Point(20.0, -24.0), diameter_mm=2.6, net="SCL", net_number=51).center == kicad.Point(20.0, -24.0)
```
