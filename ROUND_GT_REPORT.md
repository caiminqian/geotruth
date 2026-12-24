# Round GT Report

- Baseline commit: `0d7897a`
- Code commit: `94156e9` — `test(kicad): pin Pad shape, inner copper layer name and Via diameter exactly`

## Pinned values

- Pad: `32`, shape `rect`, at `(13.0, -10.0)`, size `(1.5, 0.7)`, net `SCK`, net_number `29`; pinned `.shape == "rect"`.
- KiCadLayer: `65`, name `In28.Cu`, type `signal`; pinned `.name == "In28.Cu"`.
- Via: center `(-10.0, 13.0)`, `diameter_mm` `1.5`, net `SCK`, net_number `29`; pinned `.diameter_mm == 1.5`.

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed`.

## GU proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="33", shape="circle", at=kicad.Point(-13.5, 10.5), size=(0.9, 0.9), net="MOSI", net_number=30).net == "MOSI"
assert kicad.KiCadLayer(66, "In29.Cu", "signal").id == 66
assert kicad.Via(center=kicad.Point(10.5, -13.5), diameter_mm=1.55, net="MOSI", net_number=30).net == "MOSI"
```
