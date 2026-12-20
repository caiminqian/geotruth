# Round G — Convergent Review Fixes Report

Baseline: `62b2ebe` (Round F verified). Fix commit: `5546bb7`.
Review input: `round-g-review.out` (2 FAIL, 6 NEEDS_WORK, 2 UNKNOWN), left untracked and uncommitted.
No thresholds or corpus numbers changed.

## Findings verified and fixed

### 1. Directory branch missed bottom/inner copper — REAL
Evidence: `_read_gerber_package` non-zip branch filtered files with `_top_gerber_rank(p.name) is not None`; `_top_gerber_rank` recognizes `.gtl`, top+layer, and `.gbr`, but not `.GBL`. Zip branch parsed all non-excluded members and used `_is_copper_layer_file`, so the same package yielded different copper layers as zip vs directory.
Fix: directory branch now enumerates `_is_gerber_candidate` files and applies the same `_is_copper_layer_file` check as zip.
Test: `test_directory_package_includes_bottom_copper_layer` extracts the fixture zip to a directory and asserts both GTL/GBL are parsed, GBL maps to source layer id `2`, and findings stay empty.

### 2. Top pad findings double-reported — REAL
Evidence: zip branch parsed `top` separately from the `copper_layers` entry (directory branch likewise); `layer is top` was therefore always False. `top_pad_notes` stayed None whenever `top` existed, and the end fallback re-ran `_match_pad_endpoints(model, top, tolerance)` over all pads. Pre-fix reproduction on the shifted-top fixture produced 4 findings: 2× `GERBER_PAD_EXTRA` + 2× `GERBER_PAD_MISSING` (once `TOP:Top Layer`, once `Gerber_cli-demo.zip::Gerber_TopLayer.GTL`).
Fix: identify the top entry by `entry["file"] == package["top_source"]`, cache its pad notes, track `top_handled`, and suppress the legacy fallback whenever the top file was processed in `copper_layers`. An unmapped top entry now records its unmapped status instead of falling back to all-pad matching. `layerType` fallback comparison is casefolded.
Test: `test_top_pad_findings_are_not_duplicated` asserts exactly one missing and one extra finding, both labeled `TOP:`.

### 3. Zip branch parsed every non-excluded member — REAL
Evidence: zip branch decoded all members into `texts` and called `parse_gerber` on every member not ending `.drl/.json/.txt/.7z` (including silkscreen, mask, paste, outline, document, and arbitrary resources) before `_is_copper_layer_file`.
Fix: added `_is_gerber_candidate` coarse filter (exclusions + Gerber-like extensions/names), read zip members lazily, and isolated per-member parse exceptions in both zip and directory loops.
Test: `test_zip_non_gerber_binary_members_are_ignored` appends binary `assets/logo.png` bytes to the fixture zip; findings remain empty and copper files stay GTL+GBL.

### 4. `pin_refs.json` Power-5V / Ground-GND shared partId — FALSE (source matches fixture)
Evidence: `tests/fixtures/demo/P1.esch2` symbol `Power-5V` (DOCHEAD uuid `789f56b30f4c9422`) ATTR records use `partId`/`parentId` = `pid8a0e77bacb214e`; symbol `Ground-GND` (DOCHEAD uuid `d2318552ee630bfb`) ATTR records also use `pid8a0e77bacb214e`. The two `pin_refs.json` source statements accurately quote the fixture. This is not a copy-paste error; whether the upstream library intentionally shares that partId is outside the fixture, so it is recorded as unverifiable at library level and no data was invented or changed.

### 5. `tests/test_check2.py` hard-coded `len(parts) == 4` — REAL (brittle)
Fix: relaxed to `len(parts) >= 4` plus unique-model assertion; retained per-entry fixture pin-set, fixture model presence, and fixture source-path checks. Replaced exact polarity/lcsc model-set equality with membership checks (`KT-0603R` present, `Power-5V`/`Ground-GND` present), so future compliant additions do not fail.
Test: `tests/test_check2.py` still passes 11 tests.

## Other review findings assessed
- Agnes HIGH `check2.py` / `check3.py` mirror y-negation: FALSE. Round F commit `ff51b4a` intentionally unified mirror to x-flip only (y unchanged); `test_transform_matrix.py` 5 tests enforce this convention. No change.
- Agnes LOW test function name `test_pin_refs_...`: FALSE; a `test_` name is the normal pytest-collected test.
- Case-sensitive `layerType == "TOP"` low findings: fixed via casefold comparison in the fallback.
- Other low/style items (`_match_pad_endpoints` unused `model` with explicit pads, `.gbr` heuristic breadth, `layer_key` raw casing/schema, zip rewrite metadata) were not changed to avoid schema/behavior churn outside the convergent fixes.

## Verification
All 18 `tests/test_*.py` scripts run individually with `PYTHONPATH=src python3 tests/test_X.py`, every exit code `0`. `test_check4.py` gained a `__main__` runner: 10 check4 tests passed; `test_check2.py`: 11 passed; `test_transform_matrix.py`: 5 passed.
