# GeoTruth Round IV Report

- Baseline: 8cbb440
- Code commit: 2344828 test(kicad): pin Pad position, inner copper layer kind and Via net exactly

## Pinned values

- `kicad.Pad(id="86", shape="rect", at=kicad.Point(35.0, -27.0), size=(3.6, 2.3), net="SCL", net_number=65).at == kicad.Point(35.0, -27.0)`
- `kicad.KiCadLayer(119, "In82.Cu", "signal").kind == "signal"`
- `kicad.Via(center=kicad.Point(-31.5, 36.5), diameter_mm=4.2, net="SDA", net_number=66).net == "SDA"`

## Verification

Command:

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## IW proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="87", shape="circle", at=kicad.Point(-35.5, 28.0), size=(3.7, 2.4), net="SDA", net_number=66).size == (3.7, 2.4)
assert kicad.KiCadLayer(120, "In83.Cu", "signal").id == 120
assert kicad.Via(center=kicad.Point(32.0, 37.0), diameter_mm=4.25, net="SCL", net_number=65).net_number == 65
```
