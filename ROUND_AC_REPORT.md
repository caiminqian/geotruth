# Round AC Report — GERBER_PAD_MISSING exact regression

Baseline: commit 8692354. Scope: thin-kind mutation round for GERBER_PAD_MISSING only (emitter src/geotruth/check4.py:1106). No src change needed.

Step 1 — existing coverage
- Existing hits: tests/test_check4.py:346 (test_shifted_top_pad_endpoint_in_copied_zip_is_reported) and :419 (test_top_pad_findings_are_not_duplicated).
- Ran `python3 tests/test_check4.py`: 20 check4 tests passed, rc=0.

Step 2 — mutation check (temp copy only; fixtures/src untouched)
- Copied tests/fixtures/production to a temp dir; baseline temp copy -> 0 findings, 0 missing.
- Perturbed temp copy only, Gerber_TopLayer.GTL: replaced `X449956Y-582807D03*` with `X459956Y-582807D03*` (1 occurrence) -> 2 findings: 1 GERBER_PAD_MISSING (D1 pad 2, TOP, nearest distance 0.100001 mm) + 1 GERBER_PAD_EXTRA.
- Reverted the same perturbation in that temp copy -> 0 findings, 0 missing. Condition triggers exactly and disappears on removal; no defect found.

Step 3 — dedicated exact regression (coordinator-completed)
- `test_gerber_pad_missing_exact_kind_severity_detail_and_message` added to
  `tests/test_check4.py`: exact kind, no severity key, normalize_level HARD,
  net GND, x/y, exact detail dict (designator D1, pad 2, layer TOP:Top Layer,
  source_center_mm [4.499559,-5.828066], nearest endpoint [4.59956,-5.82807],
  nearest_distance_mm 0.100001, match_mode pad-stroke-endpoints), exact message.
- Original test commit ce1db9c was reset by a parallel AB-tail commit; identical
  test content landed in efb78bb (git diff ce1db9c efb78bb -- tests/test_check4.py empty).
- Coordinator verified 2026-12-21: all 18 test scripts rc=0; check4 20 -> 21 tests.

Step 4 — next queue
- Next thin kind lacking exact-kind regression: DRILL_HOLE_MISSING
  (src/geotruth/check4.py; existing tests check count/subfields only),
  then GERBER_PAD_EXTRA. Round AD dispatched for DRILL_HOLE_MISSING.
