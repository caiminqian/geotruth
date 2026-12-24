# Round HL Report

Baseline: `90f7167` (`docs: add Round HK report`)
Code commit: `aea7678` (`test(kicad): pin Pad shape, inner copper layer name and Via net exactly`)

## Pinned values

The three assert lines appended to `tests/test_kicad.py` pin:

- Pad `id="50"` at `Point(22.0, 16.0)` with `shape="oval"`, size `(1.4, 0.7)`, `net="MISO"`, `net_number=47` — pins `.shape == "oval"`.
- `KiCadLayer(83, "In46.Cu", "signal")` — pins `.name == "In46.Cu"`.
- Via centered at `Point(-18.0, 22.0)`, `diameter_mm=2.4`, `net="MISO"`, `net_number=47` — pins `.net == "MISO"`.

Verification command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`.

## HM proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="51", shape="circle", at=kicad.Point(-22.0, 16.5), size=(1.5, 0.8), net="SDA", net_number=48).size == (1.5, 0.8)
assert kicad.KiCadLayer(84, "In47.Cu", "signal").id == 84
assert kicad.Via(center=kicad.Point(18.5, -22.5), diameter_mm=2.45, net="SDA", net_number=48).center == kicad.Point(18.5, -22.5)
```
