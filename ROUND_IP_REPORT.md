# Round IP Report

- Baseline: `502154e`
- Code commit: `de0b61a`

## Pinned values

In `tests/test_kicad.py` inside `test_parse_inventory_counts` (Round IO Via assert), three asserts were added:

- `kicad.Pad(id="80", ...).at == kicad.Point(32.0, -25.0)`
- `kicad.KiCadLayer(113, "In76.Cu", "signal").kind == "signal"`
- `kicad.Via(center=kicad.Point(-29.0, 34.0), ...).net == "SDA"`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## IQ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="81", shape="circle", at=kicad.Point(-32.5, 25.5), size=(3.4, 2.1), net="SDA", net_number=66).size == (3.4, 2.1)
assert kicad.KiCadLayer(114, "In77.Cu", "signal").id == 114
assert kicad.Via(center=kicad.Point(29.5, 34.5), diameter_mm=3.95, net="SCL", net_number=65).center == kicad.Point(29.5, 34.5)
```
