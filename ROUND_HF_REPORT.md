# Round HF Report

## Baseline
- Baseline commit: bb39ff1
- Code commit (tests/test_kicad.py): 25b1cd4

## Pinned values
1. **Pad**
   - `Pad(id="44", shape="rect", at=Point(19.0, -13.0), size=(1.1, 0.9), net="CLK", net_number=41)`
   - Pinned: `.shape == "rect"`
2. **KiCadLayer**
   - `KiCadLayer(77, "In40.Cu", "signal")`
   - Pinned: `.name == "In40.Cu"`
3. **Via**
   - `Via(center=Point(-14.5, 18.5), diameter_mm=2.1, net="CLK", net_number=41)`
   - Pinned: `.diameter_mm == 2.1`

## Verification
Command:
```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```
Result: `11 passed`

## HG proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="45", shape="oval", at=kicad.Point(-19.5, 13.5), size=(1.3, 0.6), net="DATA", net_number=42).net == "DATA"
assert kicad.KiCadLayer(78, "In41.Cu", "signal").id == 78
assert kicad.Via(center=kicad.Point(15.0, -19.0), diameter_mm=2.15, net="DATA", net_number=42).net == "DATA"
```
