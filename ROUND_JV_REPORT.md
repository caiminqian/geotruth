# Round JV Report

- Baseline: `cb7e2ba`
- Code commit: `f981669` (`test(kicad): pin Pad size, inner copper layer name and Via net number exactly`)

## Pinned values

- `Pad(id="113", ... size=(5.3, 4.0)).size == (5.3, 4.0)`
- `KiCadLayer(146, "In109.Cu", "signal").name == "In109.Cu"`
- `Via(center=kicad.Point(42.0, -49.0), diameter_mm=5.5, net="SCL", net_number=78).net_number == 78`

## Verification

Command:

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.79s`

## JW proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="114", shape="rect", at=kicad.Point(46.0, 37.5), size=(5.4, 4.1), net="SDA", net_number=80).size == (5.4, 4.1)
assert kicad.KiCadLayer(147, "In110.Cu", "signal").name == "In110.Cu"
assert kicad.Via(center=kicad.Point(42.5, -49.5), diameter_mm=5.55, net="SCL", net_number=79).net_number == 79
```
