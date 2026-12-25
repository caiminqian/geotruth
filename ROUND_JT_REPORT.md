# Round JT Report

- Baseline: `fcb3b74`
- Code commit: `c681f2a`

## Pinned values

- `kicad.Pad(id="111", shape="rect", at=kicad.Point(44.5, 36.0), size=(5.1, 3.8), net="SDA", net_number=77).size == (5.1, 3.8)`
- `kicad.KiCadLayer(144, "In107.Cu", "signal").name == "In107.Cu"`
- `kicad.Via(center=kicad.Point(41.0, -48.0), diameter_mm=5.4, net="SCL", net_number=76).net_number == 76`

## Verification

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 1.55s`.

## JU proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="112", shape="rect", at=kicad.Point(45.0, 36.5), size=(5.2, 3.9), net="SDA", net_number=78).size == (5.2, 3.9)
assert kicad.KiCadLayer(145, "In108.Cu", "signal").name == "In108.Cu"
assert kicad.Via(center=kicad.Point(41.5, -48.5), diameter_mm=5.45, net="SCL", net_number=77).net_number == 77
```
