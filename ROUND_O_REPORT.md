# Round O Report (baseline d9a81db)

## Scope
Thin-kind mutation round for `DUPLICATE_DESIGNATOR` in check2.

## Step 1: existing hit and emitter
- Emitter: `src/geotruth/check2.py` pairing loop (Finding kind
  `DUPLICATE_DESIGNATOR`, detail designator/schematic_count/pcb_count/
  schematic_component_ids/pcb_component_ids), triggered when
  `set(symbol_by_designator) & set(pcb_by_designator)` key has a side
  count != 1.
- Existing test: `tests/test_check2.py::test_duplicate_designator_is_reported_not_silently_skipped`
  clones D1 component + Designator ATTR via `_duplicate_designator`; asserts
  membership, severity, counts, summary, but not exact detail ids/message.
- `python3 tests/test_check2.py` pre-change: 16/16 PASS, rc=0.

## Step 2: mutation check (temp copies only)
- Copied both fixtures to `/tmp/opencode/muto/`; never edited fixtures/src
  to mutate. Drive script `/tmp/opencode/mut_o.py`.
- Control: temp schematic with cloned D1 (`e9900001`, Designator still D1)
  yields exactly 1 `DUPLICATE_DESIGNATOR`:
  `{"designator":"d1","schematic_count":2,"pcb_count":1,
  "schematic_component_ids":["24945e43db35f4d7","e9900001"],
  "pcb_component_ids":["8052bcab54d49116"]}`.
- Perturbation: change cloned ATTR Designator D1 -> X9 so duplicate
  condition no longer holds; `DUPLICATE_DESIGNATOR` disappears (0 hits,
  findings `[]`). Baseline unmutated fixtures: 0 hits.
- MUTATION_OK; no src defect, no src edit needed.

## Step 3: dedicated regression test
- Added `test_duplicate_designator_detail_exact_kind_and_fields` in
  `tests/test_check2.py`: asserts exact error kinds
  `["DUPLICATE_DESIGNATOR"]`, kind, severity `error`, exact detail dict
  incl. both id lists, exact message, by_kind and error_findings == 1.
- Runner lists new test; count updated 16 -> 17.
- Touched script rerun: 17/17 PASS, rc=0. Full suite not run.
- Commit (test only, no src change): `557f11d`
  author `caiminqian <caiminqian@gmail.com>`. No push.

## Step 4: report commit
- This report committed separately.

## Next queue
- `NO_REFERENCE` (check2 info kind; existing
  `test_missing_reference_is_info_not_error` asserts only kinds/counts, no
  exact detail fields or message regression).
