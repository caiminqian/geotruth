# Round JX Report

Baseline: a31fd6b

Code commit: 7ac56f7

## Pinned values

- Pad id 115 size `(5.5, 4.2)`
- KiCadLayer 148 `In111.Cu`
- Via center `(43.0, -50.0)` net_number `80`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

## JY proposal (copy verbatim, do not apply)

```
    assert kicad.Pad(id="116", shape="rect", at=kicad.Point(47.0, 38.5), size=(5.6, 4.3), net="SDA", net_number=82).size == (5.6, 4.3)
    assert kicad.KiCadLayer(149, "In112.Cu", "signal").name == "In112.Cu"
    assert kicad.Via(center=kicad.Point(43.5, -50.5), diameter_mm=5.65, net="SCL", net_number=81).net_number == 81
```
