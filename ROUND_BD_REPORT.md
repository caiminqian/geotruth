# GeoTruth Round BD Report

Baseline: `8771a58` (Add Round BC report)
Scope: tighten loose assertions in exactly two files:
`tests/test_report_html.py` (L158, L159, L186) and `tests/test_inject.py`
(L134). No `src/` or other test files touched.

## Baseline verification

Command:
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_report_html.py tests/test_inject.py -q`

Result: **30 passed in 51.56s, RC=0**.

Target assertions at baseline:
- `tests/test_report_html.py:158` — `assert checker.tags.get("circle") >= 1`
- `tests/test_report_html.py:159` — `assert checker.tags.get("polygon") >= 4`
- `tests/test_report_html.py:186` — `assert text.count("<polygon") >= 5`
- `tests/test_inject.py:134` — `assert len(record["artifacts"]) >= 1`

## Probe evidence (`/tmp/probe_bd.py`, observed, not guessed)

- `generate_report(DEMO)` structure tags via `_check_structure`:
  `circle = 1`, `polygon = 4`.
- `build_report(SIXLAYER)` HTML: `text.count("<polygon") == 49`
  (also 49 parsed `<polygon>` tags).
- `inject.inject_all(FIXTURES, tmpdir)` manifest artifact counts per category
  (25 cases, deterministic; unique values `[1, 2, 4]`):
  - `open_circuit-01..05`: 1 each (check1)
  - `foreign_short-01..05`: 1 each (check3)
  - `pin_swap-01..05`: 2 each (check2; `epcb2` + `esch2`)
  - `via_failure-01..05`: 1 each (check4)
  - `package_drift-01..05`: 4 each (check4; BOM/Gerber/PickAndPlace/README)

## Changes (commit `4eeb9f5`, author `caiminqian <caiminqian@gmail.com>`)

- `tests/test_report_html.py:158`:
  `assert checker.tags.get("circle") >= 1`
  -> `assert checker.tags.get("circle") == 1, checker.tags.get("circle")`.
- `tests/test_report_html.py:159`:
  `assert checker.tags.get("polygon") >= 4`
  -> `assert checker.tags.get("polygon") == 4, checker.tags.get("polygon")`.
- `tests/test_report_html.py:186`:
  `assert text.count("<polygon") >= 5  # 板框 + 4 POUR + 矩形焊盘`
  -> `assert text.count("<polygon") == 49, text.count("<polygon")  # 板框 + 4 POUR + 矩形焊盘`.
- `tests/test_inject.py:134`:
  `assert len(record["artifacts"]) >= 1`
  -> category-keyed exact expectation mapping
  (`open_circuit`/`foreign_short`/`via_failure`: 1, `pin_swap`: 2,
  `package_drift`: 4) with message
  `(record["case_id"], len(record["artifacts"]), expected_artifacts)`.

## Left as-is

None. All four assertions were genuinely loose existence/lower bounds and
were tightened. The inject assertion could not be a single integer because
artifact count legitimately depends on injection category; the exact
observed per-category counts are asserted instead of a `>= 1` floor.

## Verification after edits

Same command:
`/home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_report_html.py tests/test_inject.py -q`

Result: **30 passed in 208.01s (0:03:28), RC=0** (pass count unchanged;
longer wall time due to session load, no failures).

## Commits

- `4eeb9f5` — Tighten report_html and inject assertions to exact observed
  values (`tests/test_report_html.py`, `tests/test_inject.py` only;
  untracked workspace artifacts untouched).
- Report commit follows separately on `ROUND_BD_REPORT.md`.

## Propose next

Continue small scoped rounds probing remaining test files for `>=` / `.get(`
bounds and converting genuinely loose observed floors to exact values with
failure messages, while retaining bounds tied to configuration constants or
classification invariants as documented bounds.
