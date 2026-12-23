# Round GB Report

- Baseline: 34b8697
- Code commit: 595fc78

## Pinned values

- `kicad.Pad(id="14", shape="oval", at=kicad.Point(2.5, -3.25), size=(0.8, 1.2), net="MISO", net_number=11).net == "MISO"`
- `kicad.KiCadLayer(47, "In10.Cu", "signal").name == "In10.Cu"`
- `kicad.Via(center=kicad.Point(7.0, -2.0), diameter_mm=0.6, net="MISO", net_number=11).diameter_mm == 0.6`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.42s.

## GC proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="15", shape="roundrect", at=kicad.Point(-1.25, 4.5), size=(1.1, 0.7), net="CS", net_number=12).net_number == 12
assert kicad.KiCadLayer(48, "In11.Cu", "signal").id == 48
assert kicad.Via(center=kicad.Point(-8.0, 1.5), diameter_mm=0.65, net="CS", net_number=12).net == "CS"
```
