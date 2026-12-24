# Round IX Report

- Baseline: `88bcf64`
- Code commit: `f4beb2d6b03f868d9280c00d279c526e11d26d08` (`f4beb2d`)

## Pinned values (tests/test_kicad.py)

Added three assertions in `test_parse_inventory_counts` immediately after the Round IW Via assertion:

```python
assert kicad.Pad(id="88", shape="rect", at=kicad.Point(36.0, -28.0), size=(3.7, 2.4), net="SCL", net_number=65).shape == "rect"
assert kicad.KiCadLayer(121, "In84.Cu", "signal").name == "In84.Cu"
assert kicad.Via(center=kicad.Point(-32.5, 37.5), diameter_mm=4.3, net="SDA", net_number=66).center == kicad.Point(-32.5, 37.5)
```

Pinned schema values:

- Pad `id="88"`: `shape == "rect"` (at `(36.0, -28.0)`, size `(3.7, 2.4)`, net `"SCL"`, net_number `65`)
- KiCadLayer `(121, "In84.Cu", "signal")`: `.name == "In84.Cu"`
- Via at `(-32.5, 37.5)` with `diameter_mm=4.3`, net `"SDA"`, net_number `66`: `.center == Point(-32.5, 37.5)`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.70s`

## IY proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="89", shape="circle", at=kicad.Point(-36.5, 28.5), size=(3.8, 2.5), net="SDA", net_number=66).at == kicad.Point(-36.5, 28.5)
assert kicad.KiCadLayer(122, "In85.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(33.0, 38.0), diameter_mm=4.35, net="SCL", net_number=65).diameter_mm == 4.35
```
