# Round AZ Report (baseline d698c8b)

## Baseline
- `python3 tests/test_pad_hole_geometry.py`: 8 passed, rc=0.
- `python3 tests/test_pad_zero_copper.py`: 5 passed, rc=0.
- Loose assertions targeted (grep `any(` in the two files):
  - tests/test_pad_hole_geometry.py:136 `assert any(f.kind == "SPACING_VIOLATION" for f in findings)`
  - tests/test_pad_zero_copper.py:115 `assert any(f.kind == "FOREIGN_NET_SHORT" for f in findings)`

## Probe evidence (/tmp/az_probe.py)
Imported both test modules via importlib (fixtures/helpers) and dumped exact findings.
- hole_geometry scenario (test_polygon_wholly_inside_drill_hole_is_not_a_short):
  `scan_elements([pad, foreign], 6, 6)` -> count=1.
  - [0] kind='SPACING_VIOLATION', level='HARD', kind_a='PAD', kind_b='PAD',
    primitive_id_a='pad', primitive_id_b='foreign', clearance=2.929, threshold=6.0.
  - SPACING_VIOLATION filtered count=1; FOREIGN_NET_SHORT count=0.
- zero_copper scenario (test_partially_covered_circle_keeps_the_wedge_of_copper):
  `check_spacing(path)` -> count=1.
  - [0] kind='FOREIGN_NET_SHORT', level='HARD', kind_a='LINE', kind_b='PAD',
    primitive_id_a='line0', primitive_id_b='p0', clearance=-1.0, threshold=6.0.
  - FOREIGN_NET_SHORT filtered count=1.
- Multiplicity was 1 in both probes; no unexpected multiplicity.

## Tightened assertions
- tests/test_pad_hole_geometry.py (test_polygon_wholly_inside_drill_hole_is_not_a_short):
  added `assert len(findings) == 1`; replaced `any()` with filtered
  `spacings = [f for f in findings if f.kind == "SPACING_VIOLATION"]`,
  `assert len(spacings) == 1`, and exact checks on kind, level == "HARD",
  detail kind_a/kind_b == "PAD"/"PAD", primitive_id_a/primitive_id_b ==
  "pad"/"foreign", clearance == 2.929.
- tests/test_pad_zero_copper.py (test_partially_covered_circle_keeps_the_wedge_of_copper):
  added `assert len(findings) == 1`; replaced `any()` with filtered
  `shorts = [f for f in findings if f.kind == "FOREIGN_NET_SHORT"]`,
  `assert len(shorts) == 1`, and exact checks on kind, level == "HARD",
  detail kind_a/kind_b == "LINE"/"PAD", primitive_id_a/primitive_id_b ==
  "line0"/"p0", clearance == -1.0.

## Verification
- `python3 tests/test_pad_hole_geometry.py`: 8 passed, rc=0 (unchanged).
- `python3 tests/test_pad_zero_copper.py`: 5 passed, rc=0 (unchanged).
- `grep -n "any(" tests/test_pad_hole_geometry.py tests/test_pad_zero_copper.py`: 0 matches (rc=1).
- Diff scope: only the two named test files (20 insertions, 2 deletions); no src/ or other tests touched; no push.

## Commits
- `01e6110` Tighten loose any() assertions in pad geometry tests
  (author caiminqian <caiminqian@gmail.com>; two test files only).
- ROUND_AZ_REPORT.md committed separately (author caiminqian <caiminqian@gmail.com>).

## Propose next
- Continue tightening remaining loose `any()`/existence-only assertions in
  other test files in small scoped rounds, with probe-based exact values;
  no changes outside explicitly named files/assertions without approval.
