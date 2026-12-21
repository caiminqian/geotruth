# Round BW Report

Baseline HEAD: f12dbc2 (Add Round BV report).

## Baseline
- `pytest tests/test_inject.py -q` (TMPDIR=/dev/shm/geotruth-tmp): 11 passed.

## Probe (two separate python processes)
- Same filters as the tests, `inject.inject_all` into temp workspaces.
- Run 1 == Run 2 (diff empty):
  - short_cases: len 5, ids foreign_short-01..05.
  - pad_cases: len 4, ids pin_swap-01..04.
- Both counts deterministic, so both sites pinned.

## Changes
- `tests/test_inject.py` `test_foreign_short_cases_keep_net_name_and_relocate_one_segment`:
  added `assert len(short_cases) == 5` with actual count and case ids in the failure message.
- `tests/test_inject.py` `test_pin_swap_cases_do_not_swap_symmetric_part_ends`:
  added `assert len(pad_cases) == 4` with actual count and case ids in the failure message.
- Counts now cannot silently drop to zero or a subset and pass the per-case loops vacuously.

## Verification
- Post-edit pytest (same command): `11 passed in 0.94s` (count unchanged, all pass).

## Commits
- `5b07857` — `test(inject): pin filtered case counts exactly`
  (author `caiminqian <caiminqian@gmail.com>`; only `tests/test_inject.py`, 4 insertions).
- Report committed separately; no push. Unrelated untracked files left unstaged.

## New Audit (Step 4)
- AST-scanned `tests/test_*.py` for `for` loops over filtered/derived lists
  (comprehension/filter/sorted/subscript/zip) containing asserts, checking for a
  preceding non-empty or exact-count guard in the same test.
- Fixed / guarded sites excluded: BW's two new pins (short_cases=5, pad_cases=4),
  BV manifest pin (len(manifest["cases"])==25), and prior sites in
  `test_disposition.py`, `test_inject.py` (open/swap/via/drift), `test_sixlayer_v2.py`.
- Remaining unguarded candidates:
  - `tests/test_inject.py` L117 `test_same_seed_manifest_and_artifacts_are_deterministic`:
    loops `zip(cases_a, cases_b)` asserting target/magnitude/artifacts/sha equality;
    if `inject_all` returned empty lists, both sides compare equal and the test passes vacuously.
  - `tests/test_inject.py` L178 `test_different_seed_is_recorded_without_changing_artifacts`:
    same `zip(cases_a, cases_b)` pattern for seed/artifact equality.
  - Lower priority: `tests/test_report_html.py` L210 loops `range(len(result["findings"]))`
    asserting per-row attribution markers; relies on SIXLAYER having findings.
