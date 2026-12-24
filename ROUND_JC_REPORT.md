# Round JC Report

- Baseline: `d920405`
- Code commit: `cd14bdb` — test(kicad): pin Pad size, inner copper layer id and Via net exactly

## Pinned values (tests/test_kicad.py, test_parse_inventory_counts)

- `kicad.Pad(id="93", shape="circle", at=kicad.Point(-38.5, 30.0), size=(4.0, 2.7), net="SDA", net_number=66).size == (4.0, 2.7)`
- `kicad.KiCadLayer(126, "In89.Cu", "signal").id == 126`
- `kicad.Via(center=kicad.Point(35.0, 40.0), diameter_mm=4.55, net="SCL", net_number=65).net == "SCL"`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.63s`.

## JD proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="94", shape="rect", at=kicad.Point(38.5, -30.0), size=(4.0, 2.7), net="SCL", net_number=65).net == "SCL"
    assert kicad.KiCadLayer(127, "In90.Cu", "signal").name == "In90.Cu"
    assert kicad.Via(center=kicad.Point(-35.0, 40.5), diameter_mm=4.6, net="SDA", net_number=66).center == kicad.Point(-35.0, 40.5)
```
