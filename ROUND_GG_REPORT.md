# Round GG Report

- Baseline: b756c88
- Code commit: 42af691

## Pinned values

The 3 GG assert lines in tests/test_kicad.py pin these values:

- `kicad.Pad(id="19", shape="rect", at=kicad.Point(-6.5, 4.0), size=(1.0, 0.5), net="TX", net_number=16).net_number == 16`
- `kicad.KiCadLayer(52, "In15.Cu", "signal").kind == "signal"`
- `kicad.Via(center=kicad.Point(3.75, 6.5), diameter_mm=0.85, net="TX", net_number=16).net_number == 16`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## GH proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="20", shape="oval", at=kicad.Point(7.5, -4.5), size=(1.2, 0.7), net="RX", net_number=17).shape == "oval"
assert kicad.KiCadLayer(53, "In16.Cu", "signal").name == "In16.Cu"
assert kicad.Via(center=kicad.Point(-4.0, -7.0), diameter_mm=0.9, net="RX", net_number=17).diameter_mm == 0.9
```
