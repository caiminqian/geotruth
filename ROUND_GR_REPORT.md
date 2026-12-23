# Round GR Report

- Baseline: 639dff1
- Code commit: 8f16494

## Pinned values

- Pad 30 oval at (12.0, -9.0), size (1.0, 0.8), net MOSI, net_number 27; pinned `.net == "MOSI"`.
- KiCadLayer 63 `In26.Cu` signal; pinned `.id == 63`.
- Via center (-9.0, 12.0), diameter_mm 1.4, net MOSI, net_number 27; pinned `.net == "MOSI"`.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## GS proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="31", shape="circle", at=kicad.Point(-12.5, 10.0), size=(0.8, 0.8), net="MISO", net_number=28).net_number == 28
assert kicad.KiCadLayer(64, "In27.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(10.0, -12.5), diameter_mm=1.45, net="MISO", net_number=28).net_number == 28
```
