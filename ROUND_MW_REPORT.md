# Round MW Report

## Baseline
- Baseline HEAD: `065c6e8`
- GitHub sync: current up to `065c6e8`

## Code commit (Step 3)
- Hash: `67ed411c98cb8db6d76a0dc407a2aa4fff2bea65`
- Author: caiminqian <caiminqian@gmail.com>
- Message: `test(kicad): pin Pad size, inner copper layer name and Via net number exactly`

### Three pinned lines inserted after line 658 in `tests/test_kicad.py`
```python
    assert kicad.Pad(id="192", shape="rect", at=kicad.Point(85.0, 76.5), size=(13.2, 11.9), net="SDA", net_number=158).size == (13.2, 11.9)
    assert kicad.KiCadLayer(225, "In188.Cu", "signal").name == "In188.Cu"
    assert kicad.Via(center=kicad.Point(82.0, -88.5), diameter_mm=9.45, net="SCL", net_number=157).net_number == 157
```

## Verification
- tests/test_kicad.py: 11 passed

## MX proposal
```python
    assert kicad.Pad(id="193", shape="rect", at=kicad.Point(85.5, 77.0), size=(13.3, 12.0), net="SDA", net_number=159).size == (13.3, 12.0)
    assert kicad.KiCadLayer(226, "In189.Cu", "signal").name == "In189.Cu"
    assert kicad.Via(center=kicad.Point(82.5, -89.0), diameter_mm=9.5, net="SCL", net_number=158).net_number == 158
```
