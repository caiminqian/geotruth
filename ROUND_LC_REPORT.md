# Round LC Report

- Baseline: 8db39ad
- Code commit: 695a545

## Pinned values

    assert kicad.Pad(id="146", shape="rect", at=kicad.Point(62.0, 53.5), size=(8.6, 7.3), net="SDA", net_number=112).size == (8.6, 7.3)
    assert kicad.KiCadLayer(179, "In142.Cu", "signal").name == "In142.Cu"
    assert kicad.Via(center=kicad.Point(58.5, -65.5), diameter_mm=7.15, net="SCL", net_number=111).net_number == 111

## Verification

Coordinator independently verified diff vs 8db39ad is exactly the
3 LC lines verbatim vs ROUND_LB_REPORT.md proposal and reran
tests/test_kicad.py: 11 passed (2026-12-26 03:55 CST check).
LC opencode process (pack2) finished rc=0 head=695a545 with no
report, per its code-only prompt; this report was written by the
coordinator.

## LD proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="147", shape="rect", at=kicad.Point(62.5, 54.0), size=(8.7, 7.4), net="SDA", net_number=113).size == (8.7, 7.4)
    assert kicad.KiCadLayer(180, "In143.Cu", "signal").name == "In143.Cu"
    assert kicad.Via(center=kicad.Point(59.0, -66.0), diameter_mm=7.2, net="SCL", net_number=112).net_number == 112
