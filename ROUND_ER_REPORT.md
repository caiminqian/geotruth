# Round ER Report — pin exact kicad.Pad dataclasses

## Summary
- Baseline HEAD: `0e95053` (`0e9505396cf23ab4d0faa17323b0899f6afc2c3d`).
- Original ER died (Transport socket closed) after inserting the 4 pins and its
  own `11 passed` run, before commit/report.
- Coordinator independently verified on 2026-12-23:
  `pytest tests/test_kicad.py -q` -> `11 passed`.
- No pins were re-inserted or edited in this round; no production code changed;
  no push; existing `ROUND_*_REPORT.md` untouched.

## What was pinned
Four exact `kicad.Pad(...)` equality assertions added to
`tests/test_kicad.py::test_pad_position_net_layer_and_drill`:

1. Accident `U1` pad `1` (SHT40-DFN-4): shape `rect`, at `(5.5, 5.5)`,
   size `(0.4, 0.5)`, drill `None`, net `SDA`/3, layers
   `('F.Cu', 'F.Paste', 'F.Mask')`, copper `(0,)`, footprint_at `(6.0, 6.0)`.
2. Accident `J1` pad `1` (J1-4P-TH-2.54): shape `circle`, at `(30.0, 6.0)`,
   size `(1.8, 1.8)`, drill `1.0`, net `3V3`/2, layers `('*.Cu', '*.Mask')`,
   copper `(0, 31)`, footprint_at `(33.81, 6.0)`.
3. Fixed module pad `1` (SHT40-MOD-4P-2.54): shape `circle`, at `(29.0, 4.19)`,
   size `(1.8, 1.8)`, drill `1.0`, net `3V3`/2, layers `('*.Cu', '*.Mask')`,
   copper `(0, 31)`, footprint_at `(0.0, 0.0)`.
4. Fixed `J1` pad `1` (J1-4P-TH-2.54): shape `circle`, at `(44.0, 8.0)`,
   size `(1.8, 1.8)`, drill `1.0`, net `GND`/1, layers `('*.Cu', '*.Mask')`,
   copper `(0, 31)`, footprint_at `(0.0, 0.0)`.

For all four, `footprint_angle=0.0` and `pad_angle=0.0`.

## Verification
Command:
`TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q`
Result: `11 passed in 0.19s`.

## Code commit
`e60fbba` (`e60fbbaf0956cfc608a8d1afe4a53dad9c40822b`)
- `test(kicad): pin pad dataclasses exactly in position/net/drill test`
- Diff: only `tests/test_kicad.py`, `4 insertions(+)`.

## ES proposal (not applied)
Extend `tests/test_kicad.py::test_trace_geometry_width_and_net` with exact
`kicad.Trace` equality pins for its 3 traces, using literals taken from each
trace `repr`, while keeping all existing assertions unchanged. Proposed lines:

- accident GND trace:
  `assert gnd == kicad.Trace(start=kicad.Point(x=6.5, y=5.5), end=kicad.Point(x=32.54, y=5.5), width_mm=0.3, net='GND', net_number=1, layer='F.Cu', layer_id=0, identifier='segment:4')`
- accident SDA trace:
  `assert sda == kicad.Trace(start=kicad.Point(x=35.08, y=4.0), end=kicad.Point(x=35.08, y=6.0), width_mm=0.25, net='SDA', net_number=3, layer='F.Cu', layer_id=0, identifier='segment:3')`
- fixed GND trace:
  `assert gnd == kicad.Trace(start=kicad.Point(x=29.0, y=6.73), end=kicad.Point(x=44.0, y=6.73), width_mm=0.3, net='GND', net_number=1, layer='F.Cu', layer_id=0, identifier='segment:3')`

Existing assertions to keep: accident GND width/layer/layer_id, accident SDA
width, fixed GND width/layer_id.
