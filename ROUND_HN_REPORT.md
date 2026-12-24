# Round HN Report

- Baseline: `309c050`
- Code commit: `4a23f3d` (`test(kicad): pin Pad net, inner copper layer kind and Via diameter exactly`)

## Pinned values

- `Pad(id="52", shape="rect", at=Point(22.5, 17.0), size=(1.6, 0.9), net="SCL", net_number=49)` — pins `.net == "SCL"`.
- `KiCadLayer(85, "In48.Cu", "signal")` — pins `.kind == "signal"`.
- `Via(center=Point(-19.0, 23.0), diameter_mm=2.5, net="SCL", net_number=49)` — pins `.diameter_mm == 2.5`.

Verification command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`.

## HO proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="53", shape="oval", at=kicad.Point(-23.0, 17.5), size=(1.7, 0.8), net="SDA", net_number=50).shape == "oval"
assert kicad.KiCadLayer(86, "In49.Cu", "signal").name == "In49.Cu"
assert kicad.Via(center=kicad.Point(19.5, -23.5), diameter_mm=2.55, net="SDA", net_number=50).net == "SDA"
```
