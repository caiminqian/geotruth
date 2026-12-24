# Round HY Report

- Baseline commit: `f1699b0`
- Code commit (three HY assert lines in `tests/test_kicad.py`): `f1aaa0f`

## Pinned values

- Pad `id="63"`, `shape="circle"`, `at=Point(-25.5, 20.5)`, `size=(2.4, 1.2)`, `net="SDA"`, `net_number=60`; `.net == "SDA"`.
- `KiCadLayer(96, "In59.Cu", "signal").id == 96`.
- Via `center=Point(-22.5, 26.5)`, `diameter_mm=3.05`, `net="SDA"`, `net_number=60`; `.center == Point(-22.5, 26.5)`.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed (coordinator re-ran independently).

## HZ proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="64", shape="rect", at=kicad.Point(26.0, -20.5), size=(2.5, 1.2), net="SCL", net_number=61).shape == "rect"
    assert kicad.KiCadLayer(97, "In60.Cu", "signal").name == "In60.Cu"
    assert kicad.Via(center=kicad.Point(23.0, 26.5), diameter_mm=3.1, net="SCL", net_number=61).diameter_mm == 3.1
```
