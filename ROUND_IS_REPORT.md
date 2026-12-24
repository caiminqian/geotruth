# Round IS Report

- Baseline: d02a2bc
- Code commit: 95dee46

## Pinned values (tests/test_kicad.py)

- Pad id 83 at Point(-33.5, 26.5)
- KiCadLayer 116 (`In79.Cu`) kind `signal`
- Via center Point(30.5, 35.5) net `SCL`

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: 11 passed.

Note: the first session died on transport (socket closed) after editing tests/test_kicad.py, before testing or committing. This tail session only verified, committed, and reported; the 3 assert lines were already present and were not re-inserted.

## IT proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="84", shape="rect", at=kicad.Point(34.0, -26.5), size=(3.5, 2.2), net="SCL", net_number=65).size == (3.5, 2.2)
assert kicad.KiCadLayer(117, "In80.Cu", "signal").id == 117
assert kicad.Via(center=kicad.Point(-31.0, 36.0), diameter_mm=4.1, net="SDA", net_number=66).net_number == 66
```
