# Round HW Report

- Baseline: `26946e1`
- Code commit: `70a5b10` (tests/test_kicad.py only)

## Pinned values

- `Pad id="61"`: `.at == Point(-25.0, 20.0)` (shape `circle`, size `(2.3, 1.1)`, net `SDA`, net_number `58`)
- `KiCadLayer(94, "In57.Cu", "signal")`: `.name == "In57.Cu"`
- `Via center Point(-22.0, 26.0)`, `diameter_mm=2.95`, `net="SDA"`, `net_number=58`: `.diameter_mm == 2.95`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed` (coordinator re-ran independently).

## HX proposal (copy verbatim, do not apply)

```python
    assert kicad.Pad(id="62", shape="rect", at=kicad.Point(25.5, -20.0), size=(2.4, 1.1), net="SCL", net_number=59).size == (2.4, 1.1)
    assert kicad.KiCadLayer(95, "In58.Cu", "signal").kind == "signal"
    assert kicad.Via(center=kicad.Point(22.5, 26.0), diameter_mm=3.0, net="SCL", net_number=59).net == "SCL"
```
