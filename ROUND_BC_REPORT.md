# GeoTruth Round BC Report

Baseline: `86d616b` (Add Round BB report)
Scope: tighten loose assertions (`assert ... >= N` / `assert ... .get(...)`)
in exactly five test files (9 grep matches total):
`tests/test_check3.py` (3), `tests/test_check1.py` (2),
`tests/test_arc_polyline.py` (2), `tests/test_sixlayer_v2.py` (1),
`tests/test_check2.py` (1).

## Baseline verification

Command:
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py tests/test_check1.py tests/test_arc_polyline.py tests/test_sixlayer_v2.py tests/test_check2.py -q`

Result: **58 passed in 30.42s, RC=0**.

Grep `assert .*>=\|assert .*\.get(` on the five files returned 9 lines:
1. `tests/test_check3.py:85` — `assert counts.get("LINE") == 7, counts`
2. `tests/test_check3.py:86` — `assert counts.get("VIA") == 1, counts`
3. `tests/test_check3.py:87` — `assert counts.get("PAD") == 4, counts`
4. `tests/test_check1.py:108` — `assert extra and n_attr >= 1`
5. `tests/test_check1.py:133` — `assert extra and n_attr >= 1`
6. `tests/test_arc_polyline.py:66` — `assert len(points) >= 50, len(points)`
7. `tests/test_arc_polyline.py:113` — `assert len(pour.points) >= 50`
8. `tests/test_sixlayer_v2.py:148` — `assert margin is not None and margin >= DEFAULT_POUR_CLEARANCE - 1e-9`
9. `tests/test_check2.py:486` — `assert "KT-0603R" in {row["model"] for row in parts if row.get("polarity_sensitive")}`

## Probe evidence (`/tmp/probe_bc.py`, observed, not guessed)

- `test_check1` VCC-flag clone loops (both tests): `n_attr=15`,
  `len(extra)=16` (1 cloned COMPONENT + 15 cloned ATTR records).
- `test_arc_polyline` consecutive-arc path: `_parse_polyline` returns
  exactly `53` points.
- skystar corpus available: `e1995` pour count `1`, `len(pour.points)=53`
  (net `AGND`, layer 2).
- `test_sixlayer_v2` `check_spacing(FIXTURE)`: 64 findings, all margins
  non-None, `DEFAULT_POUR_CLEARANCE=6.0`; observed margins span 23 distinct
  values from `11.417` to `865.749` (min `11.417 >= 6.0 - 1e-9`).
- `test_check2` `pin_refs.json` parts: `polarity_sensitive` truthy models
  set is exactly `{"KT-0603R"}` (other rows False); no-LCSC models are
  `{"Power-5V", "Ground-GND"}`.
- `test_check3` `load_elements(FIXTURE)` kind counts: exactly
  `{"LINE": 7, "VIA": 1, "PAD": 4}`.

## Changes (commit `3c34c3c`, author `caiminqian <caiminqian@gmail.com>`)

- `tests/test_check1.py:108` and `:133`:
  `assert extra and n_attr >= 1`
  -> `assert len(extra) == 16 and n_attr == 15, (len(extra), n_attr)`.
- `tests/test_arc_polyline.py:66`:
  `assert len(points) >= 50, len(points)`
  -> `assert len(points) == 53, len(points)`.
- `tests/test_arc_polyline.py:113`:
  `assert len(pour.points) >= 50`
  -> `assert len(pour.points) == 53, len(pour.points)`.
- `tests/test_check3.py:85-87`:
  three `counts.get(...) == N` checks -> single exact whole-container check
  `assert counts == {"LINE": 7, "VIA": 1, "PAD": 4}, counts` (enforces exact
  counts and rejects unexpected kinds).
- `tests/test_check2.py:486`:
  `assert "KT-0603R" in {...}`
  -> `assert {row["model"] for row in parts if row.get("polarity_sensitive")} == {"KT-0603R"}`.

## Left as-is (legitimate bound)

- `tests/test_sixlayer_v2.py:148`: `margin is not None and margin >=
  DEFAULT_POUR_CLEARANCE - 1e-9`. This is a classification invariant tied to
  `DEFAULT_POUR_CLEARANCE` (6.0), not a loose observed floor: the 64 findings
  have 23 distinct containment margins ranging 11.417 to 865.749. Pinning a
  single observed value/set would be brittle and semantically wrong.

## Verification after edits

Same five-file pytest command:
**58 passed in 29.30s, RC=0** (pass count unchanged; rc=0).

## Commits

- `3c34c3c` — Tighten loose assertion bounds to exact observed values
  (tests/test_check1.py, test_check2.py, test_check3.py,
  test_arc_polyline.py only; untracked workspace artifacts untouched).
- Report commit follows separately on `ROUND_BC_REPORT.md`.

## Propose next

Probe remaining test files for `>=` / `.get(` bounds in small scoped batches,
converting genuinely loose existence/low-bound assertions to exact observed
values with failure messages while preserving semantic invariants (clearance
thresholds, timing lower bounds) as documented bounds.
