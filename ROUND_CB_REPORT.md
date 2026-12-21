# Round CB Report — GeoTruth

## Baseline
- `git log -1` before work: `a30dff0 Add Round CA report`.
- Target test: `tests/test_disposition.py::test_seeded_foreign_short_is_still_hard`
  (L305-323). It pinned `len(shorts) == 5`, then inside the loop only asserted
  `relevant` was non-empty, plus all-level HARD and all-disposition-not-WARN checks.
- Baseline pytest (`TMPDIR=/dev/shm/geotruth-tmp`,
  `/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_disposition.py -q`):
  **16 passed in 0.21s**.

## Probe
- Probe script replicated the test's `inject.inject_all(FixtureSet.from_repo(ROOT), workspace)`
  and `check3.check_spacing` relevant-finding computation, printing per-case
  `len(relevant)` and `(kind, level, disposition)` tuples.
- Ran twice in separate Python processes; `diff` of outputs: identical.
- Per-case `len(relevant)` (total 13): `foreign_short-01: 4`, `foreign_short-02: 2`,
  `foreign_short-03: 3`, `foreign_short-04: 2`, `foreign_short-05: 2`.
- All 13 tuples: `("FOREIGN_NET_SHORT", "HARD", "multi_label_island_review")`.
  Matches the Round CA probe exactly, and is deterministic across processes.

## Changes
- Edited only `tests/test_disposition.py`: added `expected_counts` dict keyed by
  `case.case_id` with the probed exact counts, and after the existing
  `assert relevant, case.case_id` added:
  `assert len(relevant) == expected_counts[case.case_id]` with a failure message
  reporting the actual count and expected count. Existing `len(shorts) == 5`,
  all-HARD and disposition assertions are kept unchanged.

## Verification
- Re-ran the same pytest command after edit: **16 passed in 0.27s** (count unchanged,
  all pass). `git diff --stat`: `tests/test_disposition.py | 10 ++++++++++`.

## Commits
- `bc1ad9c` — `test(disposition): pin seeded foreign-short relevant counts exactly`
  (author caiminqian <caiminqian@gmail.com>; code only, only
  `tests/test_disposition.py` staged; no push).

## New Audit (assertion-strength axis)
- Listed `tests/`; excluded previously swept `test_kicad`, `test_attribute`,
  `test_report`, `test_inject`, `test_disposition`, `test_report_html`.
  Remaining files: `test_arc_polyline.py`, `test_check1.py`, `test_check2.py`,
  `test_check3.py`, `test_check4.py`, `test_demo_fixture.py`, `test_golden.py`,
  `test_pad_geometry.py`, `test_pad_hole_geometry.py`, `test_pad_zero_copper.py`,
  `test_pour_semantics.py`, `test_sixlayer_v2.py`, `test_transform_matrix.py`.
- Most remaining asserts already pin exact counts or detail dicts. Weak
  filtered-list sites found:
  - `tests/test_sixlayer_v2.py::test_sixlayer_pad_lanes_cover_the_full_copper_stack`
    (L77-78): `all_layer_pads` and `surface_pads` filtered PAD lists asserted
    only non-empty via truthiness, then guarded by `all(...)` checks (which
    vacuously pass on empty lists).
  - `tests/test_check4.py` L156/L169: `mapping_evidence` asserted truthy only.
  - `tests/test_sixlayer_v2.py` L153: `(a, b) in EXPECTED_NET_PAIRS` membership
    per finding (overall count 64 is already pinned).
- Probe of top candidate (`load_elements(FIXTURE)` on `tests/fixtures/sixlayer/fixed-node-6l.epru`)
  ran twice in separate Python processes: outputs identical.
  Exact values: `len(all_layer_pads) == 27`, `len(surface_pads) == 37`
  (27 + 37 = 64 matches the already-pinned PAD total).

## Proposal for Round CC
- Concrete site: `tests/test_sixlayer_v2.py`,
  `test_sixlayer_pad_lanes_cover_the_full_copper_stack`, current asserts
  `assert all_layer_pads, "expected the plated through-hole pads"` and
  `assert surface_pads, "expected the surface pads"` (L77-78).
- Probed exact values: `all_layer_pads == 27`, `surface_pads == 37`.
- Suggested change: pin `len(all_layer_pads) == 27` and `len(surface_pads) == 37`
  (keeping existing asserts/guards), which removes the vacuous-pass risk on the
  subsequent `all(...)` checks.
