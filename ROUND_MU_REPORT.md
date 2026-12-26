# Round MU Report

- Baseline HEAD: `260aaf8`
- Step 3 code commit: `3b14e2d80d42c6d1209682d6fb33cbcac7089ac4` (`test(kicad): pin Pad size, inner copper layer name and Via net number exactly`)
- GitHub sync: current up to `260aaf8` (no push performed)

## Pinned lines added to `tests/test_kicad.py`

Inserted immediately after the Via `net_number=154` assert (line 652):

```python
assert kicad.Pad(id="190", shape="rect", at=kicad.Point(84.0, 75.5), size=(13.0, 11.7), net="SDA", net_number=156).size == (13.0, 11.7)
assert kicad.KiCadLayer(223, "In186.Cu", "signal").name == "In186.Cu"
assert kicad.Via(center=kicad.Point(81.0, -87.5), diameter_mm=9.35, net="SCL", net_number=155).net_number == 155
```

## Verification

tests/test_kicad.py: 11 passed

## MV proposal

```python
assert kicad.Pad(id="191", shape="rect", at=kicad.Point(84.5, 76.0), size=(13.1, 11.8), net="SDA", net_number=157).size == (13.1, 11.8)
assert kicad.KiCadLayer(224, "In187.Cu", "signal").name == "In187.Cu"
assert kicad.Via(center=kicad.Point(81.5, -88.0), diameter_mm=9.4, net="SCL", net_number=156).net_number == 156
```
