# Round IY Report

- Baseline: `28607b6`
- Code commit: `69bd842fbbed206afb8a374ac23c91d135b8dfe5`

## Pinned values

- Pad: id `89` at `Point(-36.5, 28.5)`
- KiCadLayer: `122` `In85.Cu` kind `signal`
- Via: center `Point(33.0, 38.0)` diameter_mm `4.35`

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`

Note: the first session died after edit+test, and the tail session died after the code commit; therefore this report-only session only wrote and committed this report.

## IZ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="90", shape="rect", at=kicad.Point(37.0, -29.0), size=(3.8, 2.5), net="SCL", net_number=65).size == (3.8, 2.5)
assert kicad.KiCadLayer(123, "In86.Cu", "signal").id == 123
assert kicad.Via(center=kicad.Point(-33.5, 38.5), diameter_mm=4.4, net="SDA", net_number=66).net == "SDA"
```
