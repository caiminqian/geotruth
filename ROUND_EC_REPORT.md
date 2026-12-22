# Round EC Report

## Baseline
- Repo: `~/workspace/jlceda-ai-competition/geotruth`
- Baseline HEAD: `ee72994` (`docs: add Round DZ report`)
- Scope: tests only (`tests/test_report_html.py`); no production change, no push, no existing `ROUND_*_REPORT.md` edited.

## What was pinned (2 tests)
- `test_cli_report_sixlayer_summary` (L329): kept all existing assertions and added an exact full summary dict assertion for the `--min-spacing 10` CLI report: `file`, `output`, `bytes` (`132293`), `findings` (`64`), `hard` (`0`), `warn` (`64`), `info` (`0`). Also pinned `path.stat().st_size == 132293`, which matches the summary `bytes` field derived by running the code.
- `test_collect_board_outline_and_widths` (L299): kept all existing assertions and added exact pins for both `collect_board(SIXLAYER)` and `collect_board(DEMO)`:
  - All non-`elements` fields pinned as exact dicts: `outline`, `line_widths`, full `layer_names`, `copper_ids`, `unit`, plus exact top-level key set (including `elements`).
  - `SIXLAYER`: `outline == ((0.0, 0.0), (0.0, 3543.309), (3543.309, 3543.309), (3543.309, 0.0))`, `line_widths == {}`, `layer_names` 23 entries exact, `copper_ids == (1, 2, 15, 16, 17, 18)`, `unit == "mm"`.
  - `DEMO`: `outline is None`, `line_widths` exact 7-entry dict, `layer_names` 60 entries exact, `copper_ids == (1, 2, 15..46)` exact tuple, `unit == "mil"`.
  - Truncation rationale for `elements`: the element object lists are long dataclass lists (68 objects for SIXLAYER, 12 for DEMO); those full lists were not inlined. Instead, pinned exact `len(elements)` (`68` and `12`) and exact first/last elements using the `Polygon`/`Segment` dataclasses (`SIXLAYER` first POUR `e33`, last PAD `e2`; `DEMO` first LINE `aea348dcead51a73`, last PAD `e8`), while all scalar/summary fields are pinned exactly.

## Verification
- Command run: `TMPDIR=/dev/shm/geotruth-tmp ~/workspace/.venvs/srs-server/bin/python -m pytest tests/test_report_html.py -q`
- Result: `19 passed in 50.48s` (all existing assertions retained; all tests pass).
- Code commit (tests only): `d8d1f97` — `test(report_html): pin summary and collect_board results exactly`.
- Report commit: separate `docs: add Round EC report` (this file only). No push.

## ED proposal (next round, proposal only)
- Next file/test area from EB audit table: `tests/test_pad_hole_geometry.py` (9 tests, 0 exact-dict pins in EB table).
- At most 2 specific tests to pin next:
  1. `test_line_crossing_annular_copper_is_a_short` (L89): currently pins count and `kind` only; add exact full finding/dict pins (`message`, `x`/`y`, full `detail`) for the annular-copper short.
  2. `test_line_in_hole_close_to_copper_is_spacing_not_short` (L99): currently pins count, `kind`, and `detail["clearance"]` only; add exact full finding/dict pins for the spacing violation.
- No code change for ED in this round.
