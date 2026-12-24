# Round IO Report

- Baseline: `164c4c4`
- Code commit: `8bbfcda`

## Pinned values

- Pad `79`: shape `"circle"` (at `(-31.5, 24.5)`, size `(3.3, 2.0)`, net `"SDA"`, net_number `66`)
- KiCadLayer `112`: name `"In75.Cu"` (kind `"signal"`)
- Via: diameter `3.85` mm (center `(-28.5, 33.5)`, net `"SDA"`, net_number `66`)

## Verification

Command:

    mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q

Result: 11 passed.

## IP proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="80", shape="rect", at=kicad.Point(32.0, -25.0), size=(3.4, 2.1), net="SCL", net_number=65).at == kicad.Point(32.0, -25.0)
assert kicad.KiCadLayer(113, "In76.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-29.0, 34.0), diameter_mm=3.9, net="SDA", net_number=66).net == "SDA"
```
