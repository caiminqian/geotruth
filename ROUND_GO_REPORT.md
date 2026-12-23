# Round GO Report

- Baseline: 0eec4c3
- Code commit: b8cfa47

## Pinned values

- Pad 27: shape oval, at (-10.5, 8.0), size (1.2, 0.7), net "CS", net_number 24; pinned `.net == "CS"`.
- KiCadLayer 60: name "In23.Cu", kind "signal"; pinned `.id == 60`.
- Via: center (8.0, -10.5), diameter_mm 1.25, net "CS", net_number 24; pinned `.net == "CS"`.

## Verification

Command:

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.39s.

## GP proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="28", shape="circle", at=kicad.Point(11.0, -8.0), size=(0.9, 0.9), net="RESET", net_number=25).net_number == 25
assert kicad.KiCadLayer(61, "In24.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(-8.0, 11.0), diameter_mm=1.3, net="RESET", net_number=25).net_number == 25
```
