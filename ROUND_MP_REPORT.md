# Round MP Report

- Baseline: `d8c1c70`
- Code commit: `65d410a928a42a3bc960e5ff35a911f4f237ace2`
- Verification: `python3 tests/test_kicad.py` — 11 KiCad parser/geometry tests passed
- GitHub sync: current up to `d8c1c70` (`push_github.py 7a5a770 ok=2 fail=0`)

## Pinned lines (tests/test_kicad.py)

```python
    assert kicad.Pad(id="185", shape="rect", at=kicad.Point(81.5, 73.0), size=(12.5, 11.2), net="SDA", net_number=151).size == (12.5, 11.2)
    assert kicad.KiCadLayer(218, "In181.Cu", "signal").name == "In181.Cu"
    assert kicad.Via(center=kicad.Point(78.5, -85.0), diameter_mm=9.1, net="SCL", net_number=150).net_number == 150
```

## MQ proposal

```python
    assert kicad.Pad(id="186", shape="rect", at=kicad.Point(82.0, 73.5), size=(12.6, 11.3), net="SDA", net_number=152).size == (12.6, 11.3)
    assert kicad.KiCadLayer(219, "In182.Cu", "signal").name == "In182.Cu"
    assert kicad.Via(center=kicad.Point(79.0, -85.5), diameter_mm=9.15, net="SCL", net_number=151).net_number == 151
```
