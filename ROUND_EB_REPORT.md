# Round EB Report

## Baseline and prior commit
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `fcbc6fe` (`docs: add Round DZ report`)
- EA report commit: `6c9f768` (`docs: add Round EA report`)
- Scope: audit only. No production or test code change; no push; no existing `ROUND_*_REPORT.md` edited.

## Audit table (`tests/`)

Sampled via `grep -c "def test_" tests/*.py` and `grep -c "== {" tests/*.py`.

| File | Tests | Exact-dict (`== {`) |
| --- | ---: | ---: |
| test_arc_polyline.py | 5 | 0 |
| test_attribute.py | 16 | 6 |
| test_check1.py | 10 | 14 |
| test_check2.py | 18 | 11 |
| test_check3.py | 17 | 3 |
| test_check4.py | 23 | 52 |
| test_demo_fixture.py | 2 | 0 |
| test_disposition.py | 16 | 18 |
| test_golden.py | 4 | 4 |
| test_inject.py | 11 | 2 |
| test_kicad.py | 11 | 5 |
| test_pad_geometry.py | 3 | 0 |
| test_pad_hole_geometry.py | 9 | 0 |
| test_pad_zero_copper.py | 5 | 0 |
| test_pour_semantics.py | 6 | 4 |
| test_report_html.py | 19 | 1 |
| test_sixlayer_v2.py | 8 | 5 |
| test_transform_matrix.py | 5 | 0 |

- File with the most tests lacking exact-dict/full-result pins: `tests/test_report_html.py` (19 tests, 1 `== {` occurrence; ~18 tests without an exact-dict/full-result pin).

## EC proposal (proposal only, no code change)
- Target file: `tests/test_report_html.py`
- At most 2 specific tests to pin next:
  1. `test_cli_report_sixlayer_summary` (L329): currently asserts `rc`, `summary["findings"]`, `summary["warn"]`, and `summary["hard"]` individually; add an exact full summary dict assertion (`assert summary == {...}` including `bytes`) matching the CLI report contract.
  2. `test_collect_board_outline_and_widths` (L299): currently asserts individual board fields (`outline`, `copper_ids`, `layer_names[15]`, `line_widths` count/all); add an exact-dict/full-result pin for the `collect_board(SIXLAYER)` and `collect_board(DEMO)` outputs.

## Verification
- Audit was read-only; test files unchanged by EB.
- EA report commit: `6c9f768`.
- Report commit: separate `docs: add Round EB report` (this file only).
