# Round KC Report

- Baseline: `bebfb18`
- Code commit: `9bb7578`

## Pinned values

```
    assert kicad.Pad(id="120", shape="rect", at=kicad.Point(49.0, 40.5), size=(6.0, 4.7), net="SDA", net_number=86).size == (6.0, 4.7)
    assert kicad.KiCadLayer(153, "In116.Cu", "signal").name == "In116.Cu"
    assert kicad.Via(center=kicad.Point(45.5, -52.5), diameter_mm=5.85, net="SCL", net_number=85).net_number == 85
```

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`

## KD proposal (copy verbatim, do not apply)

```
    assert kicad.Pad(id="121", shape="rect", at=kicad.Point(49.5, 41.0), size=(6.1, 4.8), net="SDA", net_number=87).size == (6.1, 4.8)
    assert kicad.KiCadLayer(154, "In117.Cu", "signal").name == "In117.Cu"
    assert kicad.Via(center=kicad.Point(46.0, -53.0), diameter_mm=5.9, net="SCL", net_number=86).net_number == 86
```
