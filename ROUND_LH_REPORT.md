# Round LH Report

- Baseline: 595f1f2
- Code commit: 7b822f4

## Pinned values

    assert kicad.Pad(id="151", shape="rect", at=kicad.Point(64.5, 56.0), size=(9.1, 7.8), net="SDA", net_number=117).size == (9.1, 7.8)
    assert kicad.KiCadLayer(184, "In147.Cu", "signal").name == "In147.Cu"
    assert kicad.Via(center=kicad.Point(61.0, -68.0), diameter_mm=7.4, net="SCL", net_number=116).net_number == 116

## Verification

LH main process inserted the 3 lines then hit a transport socket
error before committing; the first tail run passed tests (11 passed)
but vanished without committing. Coordinator re-dispatched only the
unfinished tail (pack2): rc=0 head=7b822f4 on 2026-12-25 21:41 UTC.
Coordinator independently verified diff vs 595f1f2 is exactly the
3 LH lines verbatim vs ROUND_LG_REPORT.md proposal and reran
tests/test_kicad.py: 11 passed (2026-12-26 05:42 CST check).
This report was written by the coordinator.

## LI proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="152", shape="rect", at=kicad.Point(65.0, 56.5), size=(9.2, 7.9), net="SDA", net_number=118).size == (9.2, 7.9)
    assert kicad.KiCadLayer(185, "In148.Cu", "signal").name == "In148.Cu"
    assert kicad.Via(center=kicad.Point(61.5, -68.5), diameter_mm=7.45, net="SCL", net_number=117).net_number == 117
