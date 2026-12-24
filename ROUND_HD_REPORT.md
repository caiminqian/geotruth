# Round HD Report

- Baseline: `bfd3647`
- Code commit: `ca6f87c5cffba120605ebc367d9a8595e021c8ee`

## Pinned values

Added to `tests/test_kicad.py::test_parse_inventory_counts` (Round HC Via assert followed by):
- `Pad(id="42", shape="oval", at=Point(18.0, -12.5), size=(1.2, 0.7), net="INT", net_number=39).net == "INT"`
- `KiCadLayer(75, "In38.Cu", "signal").id == 75`
- `Via(center=Point(-13.5, 18.0), diameter_mm=2.0, net="INT", net_number=39).net == "INT"`

## Verification

`TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q` → `11 passed in 0.46s`

## HE proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="43", shape="circle", at=kicad.Point(-18.5, 13.0), size=(1.0, 1.0), net="RST", net_number=40).net_number == 40
assert kicad.KiCadLayer(76, "In39.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(14.0, -18.0), diameter_mm=2.05, net="RST", net_number=40).net_number == 40
```
