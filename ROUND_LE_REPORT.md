# Round LE Report

- Baseline: 3a0a54d
- Code commit: 8faadc4

## Pinned values

    assert kicad.Pad(id="148", shape="rect", at=kicad.Point(63.0, 54.5), size=(8.8, 7.5), net="SDA", net_number=114).size == (8.8, 7.5)
    assert kicad.KiCadLayer(181, "In144.Cu", "signal").name == "In144.Cu"
    assert kicad.Via(center=kicad.Point(59.5, -66.5), diameter_mm=7.25, net="SCL", net_number=113).net_number == 113

## Verification

LE opencode process (pack2) died after the edit, before test/commit,
with no report; coordinator redispatched only the tail (test+commit),
which finished rc=0 head=8faadc4. Coordinator independently verified
diff vs 3a0a54d is exactly the 3 LE lines verbatim vs
ROUND_LD_REPORT.md proposal and reran tests/test_kicad.py:
11 passed (2026-12-26 04:28 CST check). This report was written by
the coordinator.

## LF proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="149", shape="rect", at=kicad.Point(63.5, 55.0), size=(8.9, 7.6), net="SDA", net_number=115).size == (8.9, 7.6)
    assert kicad.KiCadLayer(182, "In145.Cu", "signal").name == "In145.Cu"
    assert kicad.Via(center=kicad.Point(60.0, -67.0), diameter_mm=7.3, net="SCL", net_number=114).net_number == 114
