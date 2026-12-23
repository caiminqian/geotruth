# Round FT Report

- Baseline: 5eda860
- Code commit: 88094b2 (test(kicad): pin Trace length/width, signal silk layer and Pad connected exactly)

## Pinned values

- `Trace(...).length_mm == 2.0`, `Trace(...).width_mm == 0.5` for a zero-length-X trace from (0.0, 0.0) to (0.0, 2.0), width_mm=0.5, net "3V3"/2, layer "B.Cu"/31
- `KiCadLayer(36, "B.SilkS", "signal").is_copper is True`
- `Pad(id="2", shape="oval", at=(3.0, 4.0), size=(0.8, 0.8), net "SDA"/3).connected is True`

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: 11 passed in 0.32s

## FU proposal (copy verbatim, do not apply)
FU: in test_parse_inventory_counts add assert kicad.Pad(id="3", shape="rect", at=kicad.Point(-1.0, 2.0), size=(2.0, 1.0), net="").connected is False; assert kicad.KiCadLayer(37, "F.SilkS", "power").is_copper is False; assert (kicad.Via(center=kicad.Point(-2.0, 3.0), diameter_mm=0.8, net="SCL", net_number=4).net, kicad.Via(center=kicad.Point(-2.0, 3.0), diameter_mm=0.8, net="SCL", net_number=4).net_number) == ("SCL", 4).
