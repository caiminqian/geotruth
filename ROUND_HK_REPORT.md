# Round HK Report

- Baseline: `75cb37d`
- Code commit: `db97acfee5e298d9771729a69413cfd21232354b`

## Pinned assertions added to `tests/test_kicad.py`

1. Pad `id="49"`, `shape="rect"`, at `Point(-21.0, 15.0)`, size `(1.3, 0.9)`,
   `net="SCLK"`, `net_number=46` — pinned `.net_number == 46`.
2. `KiCadLayer(82, "In45.Cu", "signal")` — pinned `.kind == "signal"`.
3. Via center `Point(17.5, -21.0)`, `diameter_mm=2.35`, `net="SCLK"`,
   `net_number=46` — pinned `.diameter_mm == 2.35`.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`.

## HL proposal (copy verbatim, do not apply)

These three assertions continue the same increment pattern. They are proposed only and have NOT been applied.

```python
assert kicad.Pad(id="50", shape="oval", at=kicad.Point(22.0, 16.0), size=(1.4, 0.7), net="MISO", net_number=47).shape == "oval"
assert kicad.KiCadLayer(83, "In46.Cu", "signal").name == "In46.Cu"
assert kicad.Via(center=kicad.Point(-18.0, 22.0), diameter_mm=2.4, net="MISO", net_number=47).net == "MISO"
```
