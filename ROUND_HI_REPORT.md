# Round HI Report

- Baseline: `96ecea8`
- Code commit: `39e845c` — test(kicad): pin Pad shape, inner copper layer name and Via diameter exactly
- Scope: `tests/test_kicad.py`, inside `test_parse_inventory_counts`, immediately after the Round HH Via assert (line 294).

## Pinned values

Exactly three assert lines were added after the Round HH Via assert:

- `kicad.Pad(id="47", shape="circle", at=kicad.Point(-20.5, 14.5), size=(1.0, 1.0), net="CS", net_number=44).shape == "circle"` — pins `Pad.shape`.
- `kicad.KiCadLayer(80, "In43.Cu", "signal").name == "In43.Cu"` — pins `KiCadLayer.name`.
- `kicad.Via(center=kicad.Point(16.5, -20.5), diameter_mm=2.25, net="CS", net_number=44).diameter_mm == 2.25` — pins `Via.diameter_mm`.

No other lines were changed.

## Verification

Command:

```bash
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.45s`.

## HJ proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="48", shape="oval", at=kicad.Point(21.0, -14.5), size=(1.3, 0.7), net="ACK", net_number=45).net == "ACK"
assert kicad.KiCadLayer(81, "In44.Cu", "signal").id == 81
assert kicad.Via(center=kicad.Point(-16.5, 20.0), diameter_mm=2.3, net="ACK", net_number=45).net == "ACK"
```

These three lines are proposed only and have not been applied to the repository.
