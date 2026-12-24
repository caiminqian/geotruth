# Round IA Report

- Baseline: `a524463` (docs: add Round HZ report)
- Code commit: `0780bff` (test(kicad): pin Pad at, inner copper layer kind and Via net exactly)

## Pinned values

- `Pad(id="65", shape="circle", at=Point(-26.0, 21.0), size=(2.5, 1.3), net="SDA", net_number=62)` — `.at == Point(-26.0, 21.0)`
- `KiCadLayer(98, "In61.Cu", "signal")` — `.kind == "signal"`
- `Via(center=Point(-23.0, 27.0), diameter_mm=3.15, net="SDA", net_number=62)` — `.net == "SDA"`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed (coordinator re-ran independently).

## IB proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="66", shape="rect", at=kicad.Point(26.5, -21.0), size=(2.6, 1.3), net="SCL", net_number=63).size == (2.6, 1.3)
assert kicad.KiCadLayer(99, "In62.Cu", "signal").id == 99
assert kicad.Via(center=kicad.Point(23.5, 27.0), diameter_mm=3.2, net="SCL", net_number=63).center == kicad.Point(23.5, 27.0)
```
