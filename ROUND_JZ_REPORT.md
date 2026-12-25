# Round JZ Report

- Baseline: 6e03b96
- Code commit: d241829

## Pinned values

- `kicad.Pad(id="117", ...).size == (5.7, 4.4)`
- `kicad.KiCadLayer(150, "In113.Cu", "signal").name == "In113.Cu"`
- `kicad.Via(center=kicad.Point(44.0, -51.0), diameter_mm=5.7, net="SCL", net_number=82).net_number == 82`

## Verification

- Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`
- Result: 11 passed

## KA proposal (copy verbatim, do not apply)

assert kicad.Pad(id="118", shape="rect", at=kicad.Point(48.0, 39.5), size=(5.8, 4.5), net="SDA", net_number=84).size == (5.8, 4.5)
assert kicad.KiCadLayer(151, "In114.Cu", "signal").name == "In114.Cu"
assert kicad.Via(center=kicad.Point(44.5, -51.5), diameter_mm=5.75, net="SCL", net_number=83).net_number == 83
