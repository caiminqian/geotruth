# Round HI Report

## Baseline
- Baseline commit: 96ecea8
- Code commit (tests/test_kicad.py): 39e845c

## Pinned values
1. **Pad**
   - `Pad(id="47", shape="circle", at=Point(-20.5, 14.5), size=(1.0, 1.0), net="CS", net_number=44)`
   - Pinned: `.shape == "circle"`
2. **KiCadLayer**
   - `KiCadLayer(80, "In43.Cu", "signal")`
   - Pinned: `.name == "In43.Cu"`
3. **Via**
   - `Via(center=Point(16.5, -20.5), diameter_mm=2.25, net="CS", net_number=44)`
   - Pinned: `.diameter_mm == 2.25`

## Verification
Command:
```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```
Result: `11 passed`

## HJ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="48", shape="oval", at=kicad.Point(21.0, -15.0), size=(1.1, 0.7), net="MOSI", net_number=45).net == "MOSI"
assert kicad.KiCadLayer(81, "In44.Cu", "signal").id == 81
assert kicad.Via(center=kicad.Point(-17.0, 21.0), diameter_mm=2.3, net="MOSI", net_number=45).net == "MOSI"
```
