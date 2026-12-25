# Round JI Report

- Baseline: 48e569d
- Code commit: 2112e36

## Pinned values

Inserted immediately after the Round JH Via assert in `tests/test_kicad.py`:

```python
    assert kicad.Pad(id="100", shape="rect", at=kicad.Point(39.0, 30.5), size=(4.0, 2.7), net="SDA", net_number=66).size == (4.0, 2.7)
    assert kicad.KiCadLayer(133, "In96.Cu", "signal").name == "In96.Cu"
    assert kicad.Via(center=kicad.Point(35.5, -42.5), diameter_mm=4.85, net="SCL", net_number=65).net_number == 65
```

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed in 0.65s

## JJ proposal (not applied)

Three new analogous assert lines with incremented values, proposed for Round JJ and not applied in this round:

```python
    assert kicad.Pad(id="101", shape="rect", at=kicad.Point(39.5, 31.0), size=(4.1, 2.8), net="SDA", net_number=67).size == (4.1, 2.8)
    assert kicad.KiCadLayer(134, "In97.Cu", "signal").name == "In97.Cu"
    assert kicad.Via(center=kicad.Point(36.0, -43.0), diameter_mm=4.9, net="SCL", net_number=66).net_number == 66
```
