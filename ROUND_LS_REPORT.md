# Round LS Report

- Baseline: 5ba630d
- Code commit: 668ac0e

## Pinned values

    assert kicad.Pad(id="162", shape="rect", at=kicad.Point(70.0, 61.5), size=(10.2, 8.9), net="SDA", net_number=128).size == (10.2, 8.9)
    assert kicad.KiCadLayer(195, "In158.Cu", "signal").name == "In158.Cu"
    assert kicad.Via(center=kicad.Point(66.5, -73.5), diameter_mm=7.95, net="SCL", net_number=127).net_number == 127

## Verification

LS opencode process died after inserting the 3 lines (log ends
after Edit, no rc in wrapper log). Coordinator independently
checked the uncommitted diff is exactly the 3 LS lines verbatim
vs ROUND_LR_REPORT.md proposal and reran tests/test_kicad.py:
11 passed. Two tail redispatches (ls-tail 240s, ls-tail2 180s)
both timed out rc=124 with empty logs; bohrium pack2 API probe
returned 200 and pack1 402 plan_exhausted, so the chain is
alive and opencode serve startup is hanging. Coordinator
committed the verified lines as 668ac0e and wrote this report.

## LT proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="163", shape="rect", at=kicad.Point(70.5, 62.0), size=(10.3, 9.0), net="SDA", net_number=129).size == (10.3, 9.0)
    assert kicad.KiCadLayer(196, "In159.Cu", "signal").name == "In159.Cu"
    assert kicad.Via(center=kicad.Point(67.0, -74.0), diameter_mm=8.0, net="SCL", net_number=128).net_number == 128
