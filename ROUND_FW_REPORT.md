# Round FW Report
- Baseline: 84a4083
- Code commit: c588bdc (test(kicad): pin Pad number, inner copper layer and Via net exactly)
## Pinned values
- assert kicad.Pad(id="5", shape="rect", at=kicad.Point(-3.0, 4.0), size=(0.6, 0.6), net="GND", net_number=6).number == "5"
- assert kicad.KiCadLayer(39, "In2.Cu", "signal").is_copper is True
- assert kicad.Via(center=kicad.Point(7.0, -3.0), diameter_mm=1.0, net="GND", net_number=6).net == "GND"
## Verification
Command: mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
Result: 11 passed in 0.23s (coordinator verified)
## FX proposal (copy verbatim, do not apply)
```python
assert kicad.Pad(id="9", shape="circle", at=kicad.Point(1.25, -2.5), size=(0.8, 0.8), net="VCC", net_number=3).number == "9"
assert kicad.KiCadLayer(42, "In5.Cu", "signal").is_copper is True
assert kicad.Via(center=kicad.Point(-4.5, 6.0), diameter_mm=0.8, net="VCC", net_number=3).net == "VCC"
```
