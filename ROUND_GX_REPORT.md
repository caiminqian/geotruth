# Round GX Report

Baseline: 5ddd6b0
Code commit: 60d5d96 (test(kicad): pin Pad net, inner copper layer id and Via net exactly)

## Pinned values

- Pad id="36", shape="roundrect": `.net == "SWDIO"`
- KiCadLayer(69, "In32.Cu", "signal"): `.id == 69`
- Via at (-11.0, 15.0), diameter_mm=1.7: `.net == "SWDIO"`

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: 11 passed

## GY proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="37", shape="circle", at=kicad.Point(-15.5, 11.5), size=(1.0, 1.0), net="SWCLK", net_number=34).net_number == 34
assert kicad.KiCadLayer(70, "In33.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(11.5, -15.5), diameter_mm=1.75, net="SWCLK", net_number=34).net_number == 34
```
