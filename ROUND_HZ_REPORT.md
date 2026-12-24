# Round HZ Report

Baseline: `6e5e0d5`
Code commit: `754d3e7` (3 HZ assert lines in `tests/test_kicad.py`; first HZ session died after the code commit, before the report; coordinator independently verified 11 passed and diff is exactly those 3 lines)

## Pinned values

- `Pad(id="64", shape="rect", at=Point(26.0, -20.5), size=(2.5, 1.2), net="SCL", net_number=61)`: `.shape == "rect"`
- `KiCadLayer(97, "In60.Cu", "signal")`: `.name == "In60.Cu"`
- `Via(center=Point(23.0, 26.5), diameter_mm=3.1, net="SCL", net_number=61)`: `.diameter_mm == 3.1`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed` (coordinator re-ran independently).

## IA proposal (copy verbatim, do not apply)

```
assert kicad.Pad(id="65", shape="circle", at=kicad.Point(-26.0, 21.0), size=(2.5, 1.3), net="SDA", net_number=62).at == kicad.Point(-26.0, 21.0)
assert kicad.KiCadLayer(98, "In61.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-23.0, 27.0), diameter_mm=3.15, net="SDA", net_number=62).net == "SDA"
```
