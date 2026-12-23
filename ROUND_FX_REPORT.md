# Round FX report

- Baseline: `2532f26`
- Code commit: `37f2105` (`37f21057b1dfb0e2380a11164f5b36cbba386af8`)

## Pinned FX lines

As present in the committed diff (`git show HEAD -- tests/test_kicad.py`):

```python
assert kicad.Pad(id="9", shape="circle", at=kicad.Point(1.25, -2.5), size=(0.8, 0.8), net="VCC", net_number=3).number == "9"
assert kicad.KiCadLayer(42, "In5.Cu", "signal").is_copper is True
assert kicad.Via(center=kicad.Point(-4.5, 6.0), diameter_mm=0.8, net="VCC", net_number=3).net == "VCC"
```

## Verification

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 2.53s`.

## FY proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="11", shape="oval", at=kicad.Point(-1.5, 2.25), size=(0.7, 1.1), net="SCL", net_number=8).net_number == 8
assert kicad.KiCadLayer(44, "In7.Cu", "signal").name == "In7.Cu"
assert kicad.Via(center=kicad.Point(-8.0, -1.5), diameter_mm=0.65, net="SCL", net_number=8).diameter_mm == 0.65
```
