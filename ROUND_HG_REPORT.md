# Round HG Report

## Baseline
- Baseline commit: 6a72a00
- Code commit (tests/test_kicad.py): f9efeac

## Pinned values
1. **Pad**
   - `Pad(id="45", shape="oval", at=Point(-19.5, 13.5), size=(1.3, 0.6), net="DATA", net_number=42)`
   - Pinned: `.net == "DATA"`
2. **KiCadLayer**
   - `KiCadLayer(78, "In41.Cu", "signal")`
   - Pinned: `.id == 78`
3. **Via**
   - `Via(center=Point(15.0, -19.0), diameter_mm=2.15, net="DATA", net_number=42)`
   - Pinned: `.net == "DATA"`

## Verification
Command:
```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```
Result: `11 passed`

## HH proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="46", shape="rect", at=kicad.Point(20.0, -14.0), size=(1.2, 1.0), net="IRQ", net_number=43).size == (1.2, 1.0)
assert kicad.KiCadLayer(79, "In42.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-16.0, 19.5), diameter_mm=2.2, net="IRQ", net_number=43).net_number == 43
```
