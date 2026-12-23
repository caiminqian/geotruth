# Round GP Report

- Baseline: 3398be6
- Code commit: 5b8b7db

## Pinned values

- Pad 28: shape circle, at (11.0, -8.0), size (0.9, 0.9), net "RESET", net_number 25; pinned `.net_number == 25`.
- KiCadLayer 61: name "In24.Cu", kind "signal"; pinned `.kind == "signal"`.
- Via: center (-8.0, 11.0), diameter_mm 1.3, net "RESET", net_number 25; pinned `.net_number == 25`.

## Verification

Command:

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## GQ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="29", shape="rect", at=kicad.Point(-11.5, 9.0), size=(1.4, 0.6), net="SDA", net_number=26).shape == "rect"
assert kicad.KiCadLayer(62, "In25.Cu", "signal").name == "In25.Cu"
assert kicad.Via(center=kicad.Point(9.0, -11.5), diameter_mm=1.35, net="SDA", net_number=26).diameter_mm == 1.35
```
