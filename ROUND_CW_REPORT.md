# Round CW Report

## Baseline

Commit: `67ce801` (docs: add Round CV report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 2.28s
```

## Probe

Small script run in two separate processes over the baseline pack
(PRODUCTION, PCB2 from tests/test_check4.py), dumping
`result["copper_layers"]` (full list) and `result["package"]["gerber"]`
as sorted JSON (sort_keys=True, indent=2).

Both outputs were byte-identical:
sha256 `724bd3e277ccc3c1f1716c6998de0da91720c300c6197416aacc819f59d90a98`.

Key values:
- `copper_layers` order: `Gerber_TopLayer.GTL`, `Gerber_BottomLayer.GBL`;
  full layer dicts are stable, including `file`
  `"Gerber_cli-demo.zip::Gerber_TopLayer.GTL"` / `...::Gerber_BottomLayer.GBL`,
  `bbox_mm`, `counts`, `pad_comparison` (including the note), and
  `unmapped_reason: null`.
- `package.gerber`: `archive` is the absolute fixture zip path,
  `copper_files` ordered `["Gerber_TopLayer.GTL", "Gerber_BottomLayer.GBL"]`,
  `top_layer_file` is the zip-prefixed top member path.

Directory-package probe (extracted zip, 3 separate runs): member and
`copper_files` order is `Gerber_BottomLayer.GBL`, `Gerber_TopLayer.GTL`
(sorted filenames, opposite of zip member order); full layer dicts differ
in `file` (temporary absolute path) and `archive` is null, so only the
ordered member list is pinned there.

## Change

Edited `tests/test_check4.py` only; no production code changed.
Replaced the four `set(` asserts with exact pins:

- `test_baseline_reports_consistent_package` (line 151): replaced
  `set(copper)` with exact full `result["copper_layers"] == [...]` pin
  (both full layer dicts in order, including `file`, `bbox_mm`,
  `counts`, `pad_comparison`, `source_layer_type`, `unmapped_reason`).
- `test_directory_package_includes_bottom_copper_layer` (lines 497 and
  503): replaced `set(copper)` with ordered member list
  `["Gerber_BottomLayer.GBL", "Gerber_TopLayer.GTL"]`, and
  `set(copper_files)` with the exact ordered list of the same pair.
- `test_zip_non_gerber_binary_members_are_ignored` (line 609):
  replaced `set(copper_files)` with exact ordered list
  `["Gerber_TopLayer.GTL", "Gerber_BottomLayer.GBL"]`.

All surrounding asserts were kept.

## Verification

`tests/test_check4.py` full file: 23 passed in 1.71s.
`grep -n "set(" tests/test_check4.py` returns nothing.

## Commit

`0dfea89` test(check4): pin copper layer sets exactly (code only).

## Audit for Round CX

- No `set(`, `any(`, `all(`, or `issubset` grouping asserts remain in
  `tests/test_check4.py`. The remaining `in text` / marker checks
  (lines 459, 571, 621, 687, 706, 773) are fixture-mutation sanity
  checks on raw fixture text, not result subset asserts.
- Remaining weaker/partial result pins:
  - Lines 752-753 in `test_gerber_pad_missing_exact_kind_severity_detail_and_message`:
    `abs(hit["x"] - 4.499559) < 1e-6` and
    `abs(hit["y"] + 5.828066) < 1e-6` are tolerance pins, while the
    same finding is pinned exactly in `test_top_pad_findings_are_not_duplicated`
    (x=4.499559199999999, y=-5.82806556).
  - Line 443 `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`:
    `extras[0]["detail"]["layer"]` only; full `extras[0]` finding dict
    is pinned in `test_top_pad_findings_are_not_duplicated` (L541).
  - Line 694 `test_extra_drill_hole_is_reported`: only
    `extras[0]["detail"]["center_mm"]` plus missing count.
  - Lines 390-393 `test_extra_pick_place_designator_is_reported`: only
    detail dict and missing count (no exact full finding dict).
  - Lines 315-325 `test_small_pick_place_deviation_is_reported`: only
    detail dict (no full finding fields).

## CX Proposal

Next exact pin: replace the two tolerance asserts at lines 752-753 with
exact values (`hit["x"] == 4.499559199999999`,
`hit["y"] == -5.82806556`) or a full exact finding dict pin matching
`test_top_pad_findings_are_not_duplicated`; then promote `extras[0]` at
line 443 to a full finding dict pin. Both are already confirmed stable
by the full-dict pins from Round CV.




