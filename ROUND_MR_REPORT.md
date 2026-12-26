# Round MR Report

- Baseline: cb52577
- Code commit: 4732b21081119eed18e838737e6aea5e8b8342ba
- Commit message: test(kicad): pin Pad size, inner copper layer name and Via net number exactly
- Verification: tests/test_kicad.py: 11 passed
- GitHub sync: current up to cb52577 (push_github.py ad310e1 ok=2 fail=0)

## Pinned lines (tests/test_kicad.py)

```python
assert kicad.Pad(id="187", shape="rect", at=kicad.Point(82.5, 74.0), size=(12.7, 11.4), net="SDA", net_number=153).size == (12.7, 11.4)
assert kicad.KiCadLayer(220, "In183.Cu", "signal").name == "In183.Cu"
assert kicad.Via(center=kicad.Point(79.5, -86.0), diameter_mm=9.2, net="SCL", net_number=152).net_number == 152
```

## MS proposal

```python
assert kicad.Pad(id="188", shape="rect", at=kicad.Point(83.0, 74.5), size=(12.8, 11.5), net="SDA", net_number=154).size == (12.8, 11.5)
assert kicad.KiCadLayer(221, "In184.Cu", "signal").name == "In184.Cu"
assert kicad.Via(center=kicad.Point(80.0, -86.5), diameter_mm=9.25, net="SCL", net_number=153).net_number == 153
```
