# Round LD Report

- Baseline: 56592d8
- Code commit: a7d9e5c

## Pinned values

    assert kicad.Pad(id="147", shape="rect", at=kicad.Point(62.5, 54.0), size=(8.7, 7.4), net="SDA", net_number=113).size == (8.7, 7.4)
    assert kicad.KiCadLayer(180, "In143.Cu", "signal").name == "In143.Cu"
    assert kicad.Via(center=kicad.Point(59.0, -66.0), diameter_mm=7.2, net="SCL", net_number=112).net_number == 112

## Verification

LD opencode process (pack2) died after the edit, before test/commit,
with no report; coordinator redispatched only the tail (test+commit),
which finished rc=0 head=a7d9e5c. Coordinator independently verified
diff vs 56592d8 is exactly the 3 LD lines verbatim vs
ROUND_LC_REPORT.md proposal and reran tests/test_kicad.py:
11 passed (2026-12-26 04:12 CST check). This report was written by
the coordinator.

## LE proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="148", shape="rect", at=kicad.Point(63.0, 54.5), size=(8.8, 7.5), net="SDA", net_number=114).size == (8.8, 7.5)
    assert kicad.KiCadLayer(181, "In144.Cu", "signal").name == "In144.Cu"
    assert kicad.Via(center=kicad.Point(59.5, -66.5), diameter_mm=7.25, net="SCL", net_number=113).net_number == 113
