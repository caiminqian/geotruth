# Round KV Report

Code commit 5fedf53 pins three exact values in tests/test_kicad.py
(Pad id 139 size, In135.Cu layer name, Via net_number 104), matching
the KV proposal in ROUND_KU_REPORT.md verbatim. Coordinator verified
tests/test_kicad.py 11 passed and committed after the KV process died
post-edit; report completed by coordinator.

## KW proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="140", shape="rect", at=kicad.Point(59.0, 50.5), size=(8.0, 6.7), net="SDA", net_number=106).size == (8.0, 6.7)
    assert kicad.KiCadLayer(173, "In136.Cu", "signal").name == "In136.Cu"
    assert kicad.Via(center=kicad.Point(55.5, -62.5), diameter_mm=6.85, net="SCL", net_number=105).net_number == 105
