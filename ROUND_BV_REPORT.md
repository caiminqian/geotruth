# Round BV Report

## Baseline
- HEAD at start: `866a8e2` (`Add Round BU report`).
- Baseline pytest: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q` -> `11 passed`.

## Target
- `tests/test_inject.py` `test_manifest_artifact_records_match_bytes_and_stay_inside_workspace` loops `manifest["cases"]` at L132 and L152 with asserts but had no non-empty/exact-count guard inside that test; an empty manifest would pass vacuously (L76 pins `len(cases) == 25` in another test).

## Probe Evidence
Ran `inject_all` twice in separate Python processes against fresh temp workspaces and diffed structured output:
- Both runs identical (`diff` empty): `len(manifest["cases"]) == 25`;
  sorted case ids 5 each of `foreign_short-01..05`, `open_circuit-01..05`,
  `package_drift-01..05`, `pin_swap-01..05`, `via_failure-01..05`;
  artifact counts open_circuit=1, foreign_short=1, pin_swap=2, via_failure=1,
  package_drift=4; `sample_counts` 5 per class.
- Deterministic across processes, so pinning exactly 25 is justified.

## Changes
- Added one line before the first loop in `test_manifest_artifact_records_match_bytes_and_stay_inside_workspace`:
  `assert len(manifest["cases"]) == 25, len(manifest["cases"])`
- Failure message reports the actual count. Only `tests/test_inject.py` was modified; L76 still pins `len(cases) == 25` in `test_sample_counts_and_unique_ids`.

## Verification
- Post-edit same pytest command: `11 passed in 0.93s` (count unchanged, all pass).

## Commits
- `d2d2ec0` — `test(inject): pin manifest case count exactly` (author caiminqian <caiminqian@gmail.com>; only `tests/test_inject.py`).
- Report committed separately; no push. Unrelated untracked files left unstaged.

## New Audit (Step 7)
- AST-scanned `tests/test_*.py` for loops over filtered/derived lists containing asserts and checked for a preceding non-empty or exact-count guard.
- Already guarded sites: `test_disposition.py` L310-313 (`len(shorts)==5`); `test_inject.py` L192-199 (mechanism list equality pins 5), L261-264 (`len==5`), L331-334 (`len==1`, `len==4`), L366-374 (`len==5`); `test_sixlayer_v2.py` L241-244 (`len(pours)==2`).
- Remaining sites without a guard/pin:
  - `tests/test_inject.py` L232-235 `short_cases` (`test_foreign_short_cases_keep_net_name_and_relocate_one_segment`): no `len(short_cases) == 5` guard before loop.
  - `tests/test_inject.py` L308-311 `pad_cases` (`test_pin_swap_cases_do_not_swap_symmetric_part_ends`): no non-empty guard or exact-count pin before loop.

## Proposal for Round BW
- Next concrete site: `tests/test_inject.py` `test_foreign_short_cases_keep_net_name_and_relocate_one_segment`; pin `len(short_cases) == 5` before its loop. Then handle `pad_cases` in `test_pin_swap_cases_do_not_swap_symmetric_part_ends` if probing confirms its deterministic count.
