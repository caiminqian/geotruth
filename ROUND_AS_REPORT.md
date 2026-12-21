# Round AS Report

Baseline: 5f32a83. Scope: tests/test_kicad.py only; no src/fixture changes; no full suite.

## Baseline
- `python3 tests/test_kicad.py` -> 11 passed, rc=0.
- Targeted tests: L180 `test_accident_board_also_reports_near_pad_edge_spacing`, L194 `test_copper_envelope_finds_pad_overlap_not_only_thin_line_gap`; both used `detail.get(...)` plus abs tolerance.
## Probe evidence (/tmp/as_probe.py)
Default model on ACCIDENT: total=2; kinds SPACING_VIOLATION=1, FOREIGN_NET_SHORT=1; both HARD.
- SPACING clearance=3.937 (3.937 mil = 0.1 mm rounded), nets 3V3/GND, ids pad:C-0603:1 / segment:4, kinds PAD/LINE.
- FOREIGN_NET_SHORT clearance=-15.748, nets 3V3/GND, ids pad:J1-4P-TH-2.54:1 / segment:4.
Copper model on ACCIDENT: total=2; FOREIGN_NET_SHORT=2; both HARD.
- clearances 0.0 and -21.654; both nets 3V3/GND; zero-clearance ids pad:C-0603:1 / segment:4; negative ids pad:J1-4P-TH-2.54:1 / segment:4.
FIXED: default 0, copper 0.
Comment check: 0.1 mm comment matches actual 3.937 mil (old tolerance compared against 0.1*MIL_PER_MM=3.937007874...).
## Assertions added
- Both tests: exact total `len(findings) == 2`, exact `Counter` kind multiset, all HARD retained, exact bracket-indexed detail fields (no `detail.get`).
- Spacing test: single finding; exact `clearance == 3.937`; exact net pair `("3V3", "GND")`; exact primitive ids `("pad:C-0603:1", "segment:4")`; exact kinds `("PAD", "LINE")`.
- Copper test: exact list of `(net_a, net_b, primitive_id_a, primitive_id_b, clearance)` for both shorts: `0.0` and `-21.654`; exact totals/kinds.
- `test_fixed_board_is_clean_in_both_track_models` unchanged (both models == []).
- Verification: `grep -c "detail.get" tests/test_kicad.py` = 0; `python3 tests/test_kicad.py` = 11 passed, rc=0; test count unchanged 11.
- Test commit: 7aff68c (author caiminqian).
## Remaining detail.get queue across tests
grep -rn "detail.get" tests/:
- tests/test_check1.py: 79, 149, 235 (3)
- tests/test_sixlayer_v2.py: 116, 117, 146, 171, 172, 190 (6)
- tests/test_pour_semantics.py: 42, 45, 55, 56, 65, 66, 74, 77, 78, 79 (10)
- tests/test_disposition.py: 109 (1)
- tests/test_kicad.py: 0

## Propose next
Round AT: tighten test_pour_semantics.py first (highest count, mixed `==` and `is None`/`is True` checks; convert to bracket indexing and exact assertions), then test_sixlayer_v2.py, then test_check1.py / test_disposition.py. Keep commits small, tests-only, no src/fixture changes.
