# Round JY Report

Baseline: `3b83ef2`
Code commit: `1b74ff26a754471d074747a50126e5f3ea0597c7`

## Pinned values

- Pad id 116 size: `(5.6, 4.3)`
- KiCadLayer 149 name: `In112.Cu`
- Via center `(43.5, -50.5)` `net_number`: `81`

## Verification

Command:

```
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.20s` (11 passed).

## JZ proposal (copy verbatim, do not apply)

```
assert kicad.Pad(id="117", shape="rect", at=kicad.Point(47.5, 39.0), size=(5.7, 4.4), net="SDA", net_number=83).size == (5.7, 4.4)
assert kicad.KiCadLayer(150, "In113.Cu", "signal").name == "In113.Cu"
assert kicad.Via(center=kicad.Point(44.0, -51.0), diameter_mm=5.7, net="SCL", net_number=82).net_number == 82
```
