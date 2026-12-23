# Round GF Report

- Baseline: ac61fd0
- Code commit: 8b749f521b50d72a4766a9a4f72f50ee87ebb3d4

## Pinned values

- `Pad(id="18", shape="circle", at=Point(6.0, 3.5), size=(0.8, 0.8), net="SDA", net_number=15).net == "SDA"`
- `KiCadLayer(51, "In14.Cu", "signal").id == 51`
- `Via(center=Point(-2.25, 5.5), diameter_mm=0.8, net="SDA", net_number=15).net == "SDA"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.35s

## GG proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="19", shape="rect", at=kicad.Point(-6.5, 4.0), size=(1.0, 0.5), net="TX", net_number=16).net_number == 16
assert kicad.KiCadLayer(52, "In15.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(3.75, 6.5), diameter_mm=0.85, net="TX", net_number=16).net_number == 16
```
