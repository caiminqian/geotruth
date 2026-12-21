# GeoTruth Round BE Report

Baseline: `3a3c320` (Add Round BD report)
Scope: tighten loose membership/inequality assertions, one per file:
- `tests/test_arc_polyline.py:68` (`assert points[-1] != points[0]`)
- `tests/test_inject.py:156` (`assert record["check"] in {"check1","check2","check3","check4"}`)
- `tests/test_sixlayer_v2.py:141` (`assert "PAD" in {kind_a, kind_b}`)
- `tests/test_disposition.py:190` (`assert findings[0].detail["disposition"] != check3.DISPOSITION_POUR_ASSUMED_WARN`)

No `src/` or other test files touched.

## Baseline verification

Command (per file, sequential; no parallel rerun):
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest <file> -q`

- `tests/test_arc_polyline.py`: **5 passed**, RC=0
- `tests/test_inject.py`: **11 passed**, RC=0
- `tests/test_sixlayer_v2.py`: **8 passed**, RC=0
- `tests/test_disposition.py`: **16 passed**, RC=0

Total: **40 passed**, RC=0 on all four files.

## Probe evidence (`/tmp/probe_be.py`, observed, not guessed)

- `test_arc_polyline.py` path (`_parse_polyline`):
  `len(points) == 53`, `points[0] == (-351.694, 300.3537)`,
  `points[-1] == (-352.7233964775926, 300.3087555791616)`.
  The declared closing ARC endpoint equals `points[0]` and is popped by the
  closing-vertex dedupe in `check3._parse_polyline`, so the observed last
  point is the preceding arc sample; `points[-1] != points[0]` was non-exact
  and passed for any non-start value.
- `inject.inject_all(FIXTURES, tmpdir)` manifest `check` per case category
  (25 cases, deterministic; all 5 cases in each category agree):
  - `open_circuit-01..05`: `check1`
  - `pin_swap-01..05`: `check2`
  - `foreign_short-01..05`: `check3`
  - `via_failure-01..05`: `check4`
  - `package_drift-01..05`: `check4`
- `check_spacing(FIXTURE)` six-layer findings: 64 findings,
  `Counter({('POUR', 'PAD'): 64})`; exact observed pair set over all
  findings is `{("POUR", "PAD")}`.
- `test_disposition.py` `just_below` finding (margin 5.999, level HARD):
  observed `disposition == "multi_label_island_review"`
  (`check3.DISPOSITION_MULTI_LABEL_REVIEW`).

## Changes (commit `e2f7f27`, author `caiminqian <caiminqian@gmail.com>`)

All four assertions were judged genuinely loose and tightened to exact
observed values with failure messages:

1. `tests/test_arc_polyline.py:68`:
   `assert points[-1] != points[0]`
   -> `assert points[-1] == (-352.7233964775926, 300.3087555791616), points[-1]`.
2. `tests/test_inject.py:156`:
   `assert record["check"] in {"check1","check2","check3","check4"}`
   -> category-keyed exact `expected_check` mapping
   (`open_circuit`->`check1`, `pin_swap`->`check2`, `foreign_short`->`check3`,
   `via_failure`->`check4`, `package_drift`->`check4`) with message
   `(record["case_id"], record["check"], expected_check)`.
3. `tests/test_sixlayer_v2.py:141`:
   `assert "PAD" in {finding.detail["kind_a"], finding.detail["kind_b"]}`
   -> `Counter` of `(kind_a, kind_b)` pairs over all findings, with
   `assert set(kind_pairs) == {("POUR", "PAD")}, kind_pairs`.
4. `tests/test_disposition.py:190`:
   `assert findings[0].detail["disposition"] != check3.DISPOSITION_POUR_ASSUMED_WARN`
   -> `assert findings[0].detail["disposition"] == (check3.DISPOSITION_MULTI_LABEL_REVIEW), findings[0].detail["disposition"]`.

Left as-is: none. The disposition inequality was judged genuinely loose
because it accepted any non-WARN disposition; the observed constant
`DISPOSITION_MULTI_LABEL_REVIEW` is a documented disposition class already
pinned by other tests in this file, so equality is part of the contract here,
not an incidental value.

## Verification after edits

Same sequential per-file command:
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest <file> -q`

- `tests/test_arc_polyline.py`: **5 passed**, RC=0
- `tests/test_inject.py`: **11 passed**, RC=0
- `tests/test_sixlayer_v2.py`: **8 passed**, RC=0
- `tests/test_disposition.py`: **16 passed**, RC=0

Total: **40 passed**, RC=0 (pass counts unchanged, no failures).

## Commits

- `e2f7f27` — Tighten arc_polyline, inject, sixlayer_v2, disposition
  assertions to exact observed values (those four test files only; no
  unrelated untracked files staged).
- Report commit follows separately on `ROUND_BE_REPORT.md`.

## Propose next

Continue small scoped rounds: audit remaining tests for loose `in {...}` /
`!=` / `>=` assertions and tighten only those whose exact observed value is
part of the test's contract, documenting semantic-invariant exclusions. Also
note `tests/test_arc_polyline.py:30` has a typo-like failure message (`posts`)
that would raise NameError only on failure; handle in a dedicated fix round.
