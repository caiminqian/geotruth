# Round JR Report

- Baseline: `4c44b5a` (docs: add Round JQ report)
- Code commit: `c85b815` (test(kicad): pin Pad size, inner copper layer name and Via net number exactly)

## Pinned values

- `kicad.Pad(id="109", shape="rect", at=kicad.Point(43.5, 35.0), size=(4.9, 3.6), net="SDA", net_number=75).size == (4.9, 3.6)`
- `kicad.KiCadLayer(142, "In105.Cu", "signal").name == "In105.Cu"`
- `kicad.Via(center=kicad.Point(40.0, -47.0), diameter_mm=5.3, net="SCL", net_number=74).net_number == 74`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.82s`

## JS proposal (copy verbatim, do not apply)

```
assert kicad.Pad(id="110", shape="rect", at=kicad.Point(44.0, 35.5), size=(5.0, 3.7), net="SDA", net_number=76).size == (5.0, 3.7)
assert kicad.KiCadLayer(143, "In106.Cu", "signal").name == "In106.Cu"
assert kicad.Via(center=kicad.Point(40.5, -47.5), diameter_mm=5.35, net="SCL", net_number=75).net_number == 75
```
