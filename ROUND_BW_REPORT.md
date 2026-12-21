# Round BW Report

## Baseline
- Baseline commit before Round BW: `f12dbc2` (`Add Round BV report`).
- HEAD at audit: `5b07857` (`test(inject): pin filtered case counts exactly`).
- Baseline `pytest tests/test_inject.py -q` (`TMPDIR=/dev/shm/geotruth-tmp`): 11 passed.

## Probe Evidence
Two independent Python processes ran `inject.inject_all(FIXTURES, workspace)` and
filtered as the tests do; both runs were identical:
- `short_cases` (`FAILURE_FOREIGN_SHORT`): len 5, ids `foreign_short-01..05`.
- `pad_cases` (`FAILURE_PIN_SWAP` + `exchange_pad_net`): len 4, ids `pin_swap-01..04`.
- Counts are deterministic across processes, so exact-count pins are justified.

## Changes (commit 5b07857)
- `tests/test_inject.py` `test_foreign_short_cases_keep_net_name_and_relocate_one_segment`:
  added `assert len(short_cases) == 5` (failure message includes actual count and case ids).
- `tests/test_inject.py` `test_pin_swap_cases_do_not_swap_symmetric_part_ends`:
  added `assert len(pad_cases) == 4` (failure message includes actual count and case ids).
- Only `tests/test_inject.py` was modified in `5b07857` (+4 lines); no code changes in Round BW.

## Verification
- Post-edit `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_inject.py -q`: `11 passed in 1.44s` (count unchanged, all pass).

## Audit Findings (Step 2)
- AST-scanned `tests/test_*.py` for `for` loops over filtered/derived lists
  (comp/filter/sorted/subscript/etc.) containing asserts, checking for a preceding
  non-empty or exact-count guard in the same test.
- All such loop sites now have guards: `test_disposition.py` L313 (`len(shorts)==5`),
  `test_inject.py` L199 (mechanism list equality pins 5), L237 (`len(short_cases)==5`),
  L266 (`len(swap_cases)==5`), L315 (`len(pad_cases)==4`), L339 (`len(delete_cases)==1`),
  L346 (`len(drift_cases)==4`), L378 (`len(drift_cases)==5`),
  `test_sixlayer_v2.py` L243 (`len(pours)==2`).
- Earlier BV manifest pin (`len(manifest["cases"])==25`) and zip-loop pins
  (`len(cases_a)==25`, `len(cases_b)==25` in `test_same_seed_manifest_and_artifacts_are_deterministic`
  and `test_different_seed_is_recorded_without_changing_artifacts`) are present and excluded.
- Vacuous-pass scan:
  - Conditional asserts: `tests/test_inject.py` L319-323 (`test_pin_swap_cases_do_not_swap_symmetric_part_ends`)
    has `if case.target["a"]["designator"] == "R1": assert ...b == "D1"` and the symmetric
    `if b == "R1": assert a == "D1"`. Probe showed `pin_swap-01` is D1/D1, so both
    conditional asserts are skipped for that case; only `not (R1 and R1)` runs. This is a
    concrete remaining vacuous-conditional site.
  - Other conditional asserts checked: `test_check4.py` L79 is guarded by
    `assert removed is not None`; `test_check1.py` L150/181 guarded by downstream exact
    `kinds`/`len==1`; `test_sixlayer_v2.py` L163 always true after
    `assert set(kind_pairs) == {("POUR", "PAD")}`; inject L276 guarded by `len(changed)==2`.
  - `try/except-pass`: none; all `except Exception` occurrences are `__main__` runners
    counting failures or JSON helper fallbacks, not silent passes.
  - Subset assertions: no `<=` asserts and no `issubset`/`superset` uses found.
    `test_sixlayer_v2.py` L165 uses a lower bound `margin >= DEFAULT_POUR_CLEARANCE - 1e-9`
    (valid); string `in` checks are content-presence, not collection subset vacuity.
    Lower-priority loop `test_report_html.py` L210 (`range(len(result["findings"]))`) has no
    explicit non-empty pin (relies on fixture findings being non-empty and downstream
    text asserts; `test_marker_and_row_share_idx` also indexes findings 0, 31, 63).

## Proposal for Round BX
- Next concrete site: `tests/test_inject.py` `test_pin_swap_cases_do_not_swap_symmetric_part_ends`
  (L307-323). Probe twice the 4 `pad_cases` target designator pairs (observed D1/D1, D1/R1,
  D1/R1, D1/R1), then replace the conditional asserts with an unconditional exact pin of
  the ordered `(a.designator, b.designator)` list (or unconditional allowed-pair equality),
  so every case is actually checked. After that, optionally pin non-empty findings count in
  `test_report_html.py::test_findings_table_exposes_attribution_candidates_evidence_and_action`
  or open a new axis beyond vacuous-pass patterns.
