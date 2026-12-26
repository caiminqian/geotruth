# Round MO Report

- Baseline: `7a5a770` (`7a5a7700b26998225b5888c09a1d502d96b6e170`)
- Code commit (Step 3): `8c7c2e10d673a6d6edd4fa1722afe5a9bb49b5ac`
- Message: `test(kicad): pin Pad size, inner copper layer name and Via net number exactly`
- Author: caiminqian <caiminqian@gmail.com>

## Pinned lines added to `tests/test_kicad.py`

Inserted immediately after line 634 (the Via `net_number=148` assert):

```python
    assert kicad.Pad(id="184", shape="rect", at=kicad.Point(81.0, 72.5), size=(12.4, 11.1), net="SDA", net_number=150).size == (12.4, 11.1)
    assert kicad.KiCadLayer(217, "In180.Cu", "signal").name == "In180.Cu"
    assert kicad.Via(center=kicad.Point(78.0, -84.5), diameter_mm=9.05, net="SCL", net_number=149).net_number == 149
```

## Verification

- `python3 tests/test_kicad.py`: 11 passed (`11 KiCad parser/geometry tests passed`)

## GitHub sync

- Current up to `7a5a770` (`push_github.py` `ab5b3c4` ok=2 fail=0). No push performed this round.

## MP proposal

```python
    assert kicad.Pad(id="185", shape="rect", at=kicad.Point(81.5, 73.0), size=(12.5, 11.2), net="SDA", net_number=151).size == (12.5, 11.2)
    assert kicad.KiCadLayer(218, "In181.Cu", "signal").name == "In181.Cu"
    assert kicad.Via(center=kicad.Point(78.5, -85.0), diameter_mm=9.1, net="SCL", net_number=150).net_number == 150
```
