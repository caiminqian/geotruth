# Round HE Report

- Baseline: `2ac7558`
- Code commit: `5328018` — `test(kicad): pin Pad net number, inner copper layer kind and Via net number exactly`
- Changed file: `tests/test_kicad.py` (3-line edit)

## Pinned values
- Pad `id="43"`, `shape="circle"` at `Point(-18.5, 13.0)`, size `(1.0, 1.0)`, `net="RST"`, `net_number=40` — pinned `.net_number == 40`.
- `KiCadLayer(76, "In39.Cu", "signal")` — pinned `.kind == "signal"`.
- Via center `Point(14.0, -18.0)`, `diameter_mm=2.05`, `net="RST"`, `net_number=40` — pinned `.net_number == 40`.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`.

## HF proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="44", shape="rect", at=kicad.Point(19.0, -13.0), size=(1.1, 0.9), net="CLK", net_number=41).shape == "rect"
assert kicad.KiCadLayer(77, "In40.Cu", "signal").name == "In40.Cu"
assert kicad.Via(center=kicad.Point(-14.5, 18.5), diameter_mm=2.1, net="CLK", net_number=41).diameter_mm == 2.1
```
