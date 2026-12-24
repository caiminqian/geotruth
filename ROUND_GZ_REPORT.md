# Round GZ Report

- Baseline: `ded2770`
- Code commit: `243f5f7` (test(kicad): pin Pad shape, inner copper layer name and Via diameter exactly)

## Pinned values

- Pad `id="38"`: `shape="rect"`, at `Point(16.0, -11.5)`, size `(1.5, 0.8)`, `net="TX"`, `net_number=35` — pinned `kicad.Pad(...).shape == "rect"`.
- Inner copper layer: `KiCadLayer(71, "In34.Cu", "signal")` — pinned `.name == "In34.Cu"`.
- Via: center `Point(-12.0, 16.0)`, `diameter_mm=1.8`, `net="TX"`, `net_number=35` — pinned `.diameter_mm == 1.8`.

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## HA proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="39", shape="oval", at=kicad.Point(-16.5, 12.0), size=(1.1, 0.7), net="RX", net_number=36).net == "RX"
assert kicad.KiCadLayer(72, "In35.Cu", "signal").id == 72
assert kicad.Via(center=kicad.Point(12.5, -16.5), diameter_mm=1.85, net="RX", net_number=36).net == "RX"
```
