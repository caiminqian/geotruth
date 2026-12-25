# Round JP Report — GeoTruth JP tail

- Baseline: `625c599`
- Code commit: `2685b43` (test(kicad): pin Pad size, inner copper layer name and Via net number exactly)
- Scope: JP tail only; `tests/test_kicad.py` only (no other test edits).

## Pinned values

- `kicad.Pad(id="107", ...).size == (4.7, 3.4)`
- `kicad.KiCadLayer(140, "In103.Cu", "signal").name == "In103.Cu"`
- `kicad.Via(center=kicad.Point(39.0, -46.0), diameter_mm=5.2, net="SCL", net_number=72).net_number == 72`


## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`

## JQ proposal (copy verbatim, do not apply)

```
    assert kicad.Pad(id="108", shape="rect", at=kicad.Point(43.0, 34.5), size=(4.8, 3.5), net="SDA", net_number=74).size == (4.8, 3.5)
    assert kicad.KiCadLayer(141, "In104.Cu", "signal").name == "In104.Cu"
    assert kicad.Via(center=kicad.Point(39.5, -46.5), diameter_mm=5.25, net="SCL", net_number=73).net_number == 73
```
