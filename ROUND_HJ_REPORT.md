# Round HJ Report

- Baseline: `ea736b9`
- Code commit: `aabd994` (test(kicad): pin Pad net, inner copper layer id and Via net exactly)
- File changed in code commit: `tests/test_kicad.py` only.

## Pinned values

Added 3 assert lines inside `test_parse_inventory_counts` immediately after the Round HI Via assert (`Via(center=Point(16.5, -20.5), ...)`):

- `Pad(id="48", shape="oval", at=Point(21.0, -15.0), size=(1.1, 0.7), net="MOSI", net_number=45).net == "MOSI"`
- `KiCadLayer(81, "In44.Cu", "signal").id == 81`
- `Via(center=Point(-17.0, 21.0), diameter_mm=2.3, net="MOSI", net_number=45).net == "MOSI"`

## Verification

```sh
mkdir -p /dev/shm/geotruth-tmp && TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_kicad.py -q
```

Result: `11 passed in 0.89s`.

## HK proposal (copy verbatim, do not apply)

```python
assert kicad.Pad(id="49", shape="rect", at=kicad.Point(-21.0, 15.0), size=(1.3, 0.9), net="SCLK", net_number=46).net_number == 46
assert kicad.KiCadLayer(82, "In45.Cu", "signal").kind == "signal"
assert kicad.Via(center=kicad.Point(17.5, -21.0), diameter_mm=2.35, net="SCLK", net_number=46).diameter_mm == 2.35
```
