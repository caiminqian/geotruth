# Round FU Report

- Baseline: 3afe6d5
- Code commit: a3537d7

## Pinned values

- Pad id 3 empty net: connected False
- KiCadLayer 37 F.SilkS power: is_copper False
- Via net SCL: net_number 4

## Verification

Command: `mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`

Result: 11 passed

## FV proposal (copy verbatim, do not apply)
FV: in test_parse_inventory_counts add assert kicad.Pad(id="4", shape="circle", at=kicad.Point(5.0, -1.0), size=(1.0, 1.0), net="VCC", net_number=5).number == "4"; assert kicad.KiCadLayer(38, "In1.Cu", "power").is_copper is True; assert kicad.Via(center=kicad.Point(6.0, -2.0), diameter_mm=0.9, net="VCC", net_number=5).drill_mm is None.
