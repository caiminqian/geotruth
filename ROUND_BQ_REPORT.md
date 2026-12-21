# Round BQ Report

## Baseline

- HEAD at start: `0843ae0` (Add Round BP report), confirmed via `git log -1 --oneline`.
- Target: `tests/test_check2.py` line 490 (`test_pin_refs_every_entry_matches_fixture_symbol_attr`).
- `parts` comes from `src/geotruth/pin_refs.json` (`raw["parts"]`, 4 entries).
- Baseline command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q`
- Baseline result: **18 passed** in 0.41s (rc=0).

## Probe evidence

- Ran the exact model-set probe twice in separate python processes:
  `sorted({row["model"] for row in raw["parts"] if row.get("lcsc_number") is None})`
- Run 1: `["Ground-GND", "Power-5V"]`
- Run 2: `["Ground-GND", "Power-5V"]`
- Diff: **IDENTICAL** across both processes. Exact equality is safe.

## Changes

- File touched: `tests/test_check2.py` only.
- Before:
  - Comment said later expansion was allowed.
  - `assert {"Power-5V", "Ground-GND"} <= {row["model"] for row in parts if row.get("lcsc_number") is None}`
- After:
  - Comment now states the `lcsc_number`-empty set is pinned exactly and future expansion must update this test together with the fixture.
  - Computes `lcsc_none_models = {row["model"] for row in parts if row.get("lcsc_number") is None}`
  - `assert lcsc_none_models == {"Power-5V", "Ground-GND"}, lcsc_none_models`
- Failure message still shows the actual set.

## Verification

- Same pytest command after edit: **18 passed** in 0.38s (count unchanged, all pass).

## Commits

- Code: `d96bbac` — `test(check2): tighten lcsc_number-none models subset to exact equality` (author caiminqian <caiminqian@gmail.com>), only `tests/test_check2.py`.
- Report: this file, committed separately as `Add Round BQ report`.
- No push performed; unrelated untracked files left unstaged.

## Next (Round BR)

- Remaining loose-assertion grep in `tests/` (`issubset`, `<= {`, presence-only key checks, `len(...) >=`):
  - Parsing guards (`len(fields) >= 4` in `test_check4.py:50`, `test_check2.py:64`, `test_sixlayer_v2.py:123`) are not loose collection assertions.
  - `tests/test_kicad.py:164` uses `{"3V3", "GND"} <= {...}` as a filter inside a list comprehension, not as a standalone assertion.
  - Next concrete site: `tests/test_disposition.py:88` — `assert "pour_outline_unresolved" in detail["evidence_tags"]` pins only membership; the adjacent `disposition in (...)` also allows two values. Round BR should probe the exact `evidence_tags` list/order and pin disposition via exact equality if deterministic.
