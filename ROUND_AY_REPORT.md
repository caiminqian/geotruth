# Round AY Report (baseline db16213)

## Baseline
- `python3 tests/test_kicad.py`: 11 passed, rc=0.
- Read ranges via sed: tests/test_kicad.py L150-240 (plus L1-70, L150-230 keyed).
- Loose assertions identified: L169 `assert any(f.detail["kind_a"] == "PAD" and f.detail["kind_b"] == "LINE" for f in crossing)`; L225 `assert any(f.kind == "FOREIGN_NET_SHORT" for f in accident)`.

## Probe evidence (/tmp/ay_probe.py)
Reused `tests/test_kicad.py` module (tk.kicad, tk.ACCIDENT) directly.
- ACCIDENT default: count=2.
  - [0] kind='SPACING_VIOLATION', level='HARD', kind_a='PAD', kind_b='LINE', primitive_id_a='pad:C-0603:1', primitive_id_b='segment:4', clearance=3.937.
  - [1] kind='FOREIGN_NET_SHORT', level='HARD', kind_a='PAD', kind_b='LINE', primitive_id_a='pad:J1-4P-TH-2.54:1', primitive_id_b='segment:4', net_a='3V3', net_b='GND', clearance=-15.748.
- ACCIDENT min_spacing=6.0: count=2.
  - [0] kind='SPACING_VIOLATION', level='HARD', kind_a='PAD', kind_b='LINE', primitive_id_a='pad:C-0603:1', primitive_id_b='segment:4', threshold=6.0.
  - [1] kind='FOREIGN_NET_SHORT', level='HARD', kind_a='PAD', kind_b='LINE', primitive_id_a='pad:J1-4P-TH-2.54:1', primitive_id_b='segment:4', net_a='3V3', net_b='GND', threshold=6.0.
- Conclusion: both scenarios report exactly one FOREIGN_NET_SHORT with kind_a='PAD', kind_b='LINE'; default also has one SPACING_VIOLATION and crossing filter matches exactly one finding.

## Tightened assertions (tests/test_kicad.py only)
- L169 area: `assert len(crossing) == 1`; `assert crossing[0].detail["kind_a"] == "PAD"`; `assert crossing[0].detail["kind_b"] == "LINE"`.
- L225 area: `assert len(accident) == 2`; `shorts = [f for f in accident if f.kind == "FOREIGN_NET_SHORT"]`; `assert len(shorts) == 1`; `assert shorts[0].kind == "FOREIGN_NET_SHORT"`; `assert shorts[0].detail["kind_a"] == "PAD"`; `assert shorts[0].detail["kind_b"] == "LINE"`.

## Verification greps/runs
- `grep -n 'any(' tests/test_kicad.py`: 0 matches (grep rc=1).
- Test count unchanged: 11 (`python3 tests/test_kicad.py` -> "11 KiCad parser/geometry tests passed", rc=0).
- Diff scope: tests/test_kicad.py only, 9 insertions(+), 4 deletions(-).
- No src/fixture changes; no full suite run; no push.

## Commits
- `b823e62` Tighten loose any() assertions in test_kicad.py (author caiminqian/caiminqian@gmail.com).
- ROUND_AY_REPORT.md committed separately (author caiminqian/caiminqian@gmail.com).

## Propose next
- Review remaining tests for similar `any()`/existence-only assertions and tighten in a separate scoped round; do not expand scope beyond explicitly named files/assertions without approval.
