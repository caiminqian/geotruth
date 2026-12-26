# Round MT Report

- Baseline: 021f74e
- Code commit: 636933e04404c24895b192b0d035c357a6c886cf
- Commit message: test(kicad): pin Pad size, inner copper layer name and Via net number exactly
- Verification: python3 tests/test_kicad.py: 11 passed
- GitHub sync: current up to 021f74e (push_github.py db6ef4b ok=2 fail=0)

## Pinned lines (tests/test_kicad.py)

```python
assert kicad.Pad(id="189", shape="rect", at=kicad.Point(83.5, 75.0), size=(12.9, 11.6), net="SDA", net_number=155).size == (12.9, 11.6)
assert kicad.KiCadLayer(222, "In185.Cu", "signal").name == "In185.Cu"
assert kicad.Via(center=kicad.Point(80.5, -87.0), diameter_mm=9.3, net="SCL", net_number=154).net_number == 154
```

## MU proposal

```python
assert kicad.Pad(id="190", shape="rect", at=kicad.Point(84.0, 75.5), size=(13.0, 11.7), net="SDA", net_number=156).size == (13.0, 11.7)
assert kicad.KiCadLayer(223, "In186.Cu", "signal").name == "In186.Cu"
assert kicad.Via(center=kicad.Point(81.0, -87.5), diameter_mm=9.35, net="SCL", net_number=155).net_number == 155
```
