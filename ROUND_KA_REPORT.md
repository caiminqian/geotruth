# Round KA Report

- Baseline: 6a91740
- Code commit: 654199a

## Pinned values

In `tests/test_kicad.py` (`test_parse_inventory_counts`):

```python
    assert kicad.Pad(id="118", shape="rect", at=kicad.Point(48.0, 39.5), size=(5.8, 4.5), net="SDA", net_number=84).size == (5.8, 4.5)
    assert kicad.KiCadLayer(151, "In114.Cu", "signal").name == "In114.Cu"
    assert kicad.Via(center=kicad.Point(44.5, -51.5), diameter_mm=5.75, net="SCL", net_number=83).net_number == 83
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.99s`.

## KB proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="119", shape="rect", at=kicad.Point(48.5, 40.0), size=(5.9, 4.6), net="SDA", net_number=85).size == (5.9, 4.6)
    assert kicad.KiCadLayer(152, "In115.Cu", "signal").name == "In115.Cu"
    assert kicad.Via(center=kicad.Point(45.0, -52.0), diameter_mm=5.8, net="SCL", net_number=84).net_number == 84
```
