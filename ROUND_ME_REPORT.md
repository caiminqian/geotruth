# Round ME Report

- Baseline: 6b09d63
- Code commit: a773355

## Pinned values

    assert kicad.Pad(id="174", shape="rect", at=kicad.Point(76.0, 67.5), size=(11.4, 10.1), net="SDA", net_number=140).size == (11.4, 10.1)
    assert kicad.KiCadLayer(207, "In170.Cu", "signal").name == "In170.Cu"
    assert kicad.Via(center=kicad.Point(72.5, -79.5), diameter_mm=8.55, net="SCL", net_number=139).net_number == 139

## Verification

tests/test_kicad.py: 11 passed. GitHub sync restored 2026-12-26:
push_github.py 8542c93 done ok=10 fail=0 (up to a773355);
this report file pending sync, retry push_github.py a773355.

## MF proposal (copy verbatim, do not apply)

    assert kicad.Pad(id="175", shape="rect", at=kicad.Point(76.5, 68.0), size=(11.5, 10.2), net="SDA", net_number=141).size == (11.5, 10.2)
    assert kicad.KiCadLayer(208, "In171.Cu", "signal").name == "In171.Cu"
    assert kicad.Via(center=kicad.Point(73.0, -80.0), diameter_mm=8.6, net="SCL", net_number=140).net_number == 140
