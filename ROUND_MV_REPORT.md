# Round MV Report

- Baseline HEAD: `3e9d42a`
- Step 3 code commit: `25c0ce3fd54cbaed045b0eebc8c9dd7d4863ffc3` — `test(kicad): pin Pad size, inner copper layer name and Via net number exactly`

## Pinned assertions added to `tests/test_kicad.py`

```python
assert kicad.Pad(id="191", shape="rect", at=kicad.Point(84.5, 76.0), size=(13.1, 11.8), net="SDA", net_number=157).size == (13.1, 11.8)
assert kicad.KiCadLayer(224, "In187.Cu", "signal").name == "In187.Cu"
assert kicad.Via(center=kicad.Point(81.5, -88.0), diameter_mm=9.4, net="SCL", net_number=156).net_number == 156
```

## Verification

- tests/test_kicad.py: 11 passed

## GitHub sync

- GitHub sync current up to `3e9d42a`.

## MW proposal

```python
assert kicad.Pad(id="192", shape="rect", at=kicad.Point(85.0, 76.5), size=(13.2, 11.9), net="SDA", net_number=158).size == (13.2, 11.9)
assert kicad.KiCadLayer(225, "In188.Cu", "signal").name == "In188.Cu"
assert kicad.Via(center=kicad.Point(82.0, -88.5), diameter_mm=9.45, net="SCL", net_number=157).net_number == 157
```
