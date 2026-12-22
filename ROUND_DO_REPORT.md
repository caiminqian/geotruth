# Round DO Report

## Baseline

Starting HEAD observed at task start: `e1818fc` (docs: add Round DN report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.94s
```

Scope: only `tests/test_check2.py`; no production change.

## Probe

Each of the three target scenarios was probed via
`/dev/shm/geotruth-tmp/probe_do.py` in two separate Python processes. The probe
reused the exact scenario construction from each test and dumped only
`{findings, summary, coverage, matched, unmatched_pcb, unmatched_schematic}`
plus `reference_file_state` (`present` or `none`) as sorted JSON
(`sort_keys=True`, `ensure_ascii=False`), excluding `components` and absolute
path fields (`pcb`/`schematic`/`reference_file` values). Any temp path was
normalized to `<TMP>`; the `/dev/shm` and `/tmp` substring counts in the probe
outputs were both 0. It printed only file size, sha256, finding count/kinds.
Both process outputs per case were byte-identical (`cmp` exit 0):

- `test_pin_function_mismatch_detail_exact_kind_and_fields`
  (D1 Pin Name `A -> Z`): 1,103 B, sha256
  `e90ba68407f31a554101d9d26f4d7f87ac4157bc5fc93cceaae709e300262b1a`,
  findings count **1**, kinds/order `["PIN_FUNCTION_MISMATCH"]`,
  `cmp` IDENTICAL, `reference_file_state=present`. Summary `matched=2`,
  `error_findings=1`, `info_findings=0`, `no_reference=0`,
  `by_kind={"PIN_FUNCTION_MISMATCH": 1}`; coverage
  `schematic_instances=5`, `physical_components_matched=2`,
  `schematic_instances_without_pcb=3`, `pcb_components_without_schematic=0`,
  `reference_entries=4`, `matched_components_with_reference=2`;
  `unmatched_schematic` 3 baseline entries, `unmatched_pcb` 0.
- `test_pin_pad_number_mismatch_detail_exact_kind_and_fields`
  (D1 pad `e15` num `2 -> 3`): 1,191 B, sha256
  `2c059c050bed0dd478f0ba0d77e06b7a1e77df67952e099d3c45d8a64bcd7c40`,
  findings count **1**, kinds/order `["PIN_PAD_NUMBER_MISMATCH"]`,
  `cmp` IDENTICAL, `reference_file_state=present`. Summary `matched=2`,
  `error_findings=1`, `info_findings=0`, `no_reference=0`,
  `by_kind={"PIN_PAD_NUMBER_MISMATCH": 1}`; coverage same as baseline;
  `unmatched_schematic` 3 baseline entries, `unmatched_pcb` 0.
- `test_no_reference_detail_exact_kind_and_fields` (`references=[]`):
  1,394 B, sha256
  `63c1418baf7241272c1d19d66fe5a72c02b0a78cbd713cc2d0dd4cfc27209a21`,
  findings count **2**, kinds/order `["NO_REFERENCE", "NO_REFERENCE"]`,
  `cmp` IDENTICAL, `reference_file_state=none`. Summary `matched=2`,
  `error_findings=0`, `info_findings=2`, `no_reference=2`,
  `by_kind={"NO_REFERENCE": 2}`; coverage `schematic_instances=5`,
  `physical_components_matched=2`, `schematic_instances_without_pcb=3`,
  `pcb_components_without_schematic=0`, `reference_entries=0`,
  `matched_components_with_reference=0`; `unmatched_schematic` 3 baseline
  entries, `unmatched_pcb` 0.

## Change

Edited `tests/test_check2.py` only; no production code changed (183 insertions,
2 deletions). All existing assertions were kept; **no assertions were removed**.
The two deleted lines were the inline `check_pin_mapping(..., _write_tmp(...))`
calls in the function-mismatch and pad-number tests, replaced with a captured
`tmp = _write_tmp(...)` plus `check_pin_mapping(..., tmp)` so the expected full
result can use the dynamic temp path.

- Added shared constants:
  `_EXPECTED_FUNCTION_MISMATCH_SUMMARY`,
  `_EXPECTED_FUNCTION_MISMATCH_COVERAGE`,
  `_EXPECTED_NO_REFERENCE_SUMMARY`, `_EXPECTED_NO_REFERENCE_COVERAGE`.
- Added builders: `_expected_pin_function_mismatch_finding()`,
  `_expected_no_reference_findings()`,
  `_expected_function_mismatch_result(schematic_path)`,
  `_expected_no_reference_result()` (reusing `_expected_d1_component`,
  `_expected_r1_component`, `_D1_BASELINE_*`, `_UNMATCHED_SCHEMATIC_BASELINE`,
  `_reference_file_path` from DM/DN).
- `test_pin_function_mismatch_detail_exact_kind_and_fields`: added full
  finding-dict equality, ordered findings-list equality, summary/coverage
  equality, and full result closure `result ==
  _expected_function_mismatch_result(tmp)`.
- `test_pin_pad_number_mismatch_detail_exact_kind_and_fields`: added full
  finding-dict equality, ordered findings-list equality, summary/coverage
  equality, and full result closure `result == _expected_pad_num_result(tmp)`
  reusing the existing DM pad-number builders.
- `test_no_reference_detail_exact_kind_and_fields`: added per-finding equality
  (`d1`/`r1` against ordered builders), ordered findings-list equality,
  summary/coverage equality, `result["reference_file"] is None`, and full
  result closure `result == _expected_no_reference_result()` (both components
  have `reference_model=None`; coverage `reference_entries=0`,
  `matched_components_with_reference=0`).

## Verification

`tests/test_check2.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.59s
```

Pure Python runner also passed (`python tests/test_check2.py`:
`18 check2 tests passed`; the two usage lines before it are the expected CLI
usage output from `test_cli_check2_baseline_and_usage`).

## Commit

`7073a52` test(check2): pin mismatch and no-reference detail findings exactly
(code only, 1 file changed, 183 insertions / 2 deletions). The report is
committed separately as `docs: add Round DO report`.

## DP Proposal

### check2 full-pin audit (remaining)

Next tests in `tests/test_check2.py` still lacking full finding-dict / ordered
findings-list / full-result pins:

1. Mutation-summary tests:
   - `test_two_pad_component_with_both_pads_on_same_net_collapses`
     (currently checks hit count/severity/net/detail/error count only; could
     pin full `PIN_NET_COLLAPSE` finding, ordered findings list, summary,
     coverage, and full result closure via `_expected_collapse_result(tmp)`).
   - `test_missing_reference_is_info_not_error` (currently checks kinds and
     summary counts only; could pin ordered `NO_REFERENCE` findings, full
     summary/coverage, `reference_file is None`, and full result closure via
     `_expected_no_reference_result()`).
2. CLI/baseline wrappers:
   - `test_cli_check2_baseline_and_usage` (currently checks `matched`,
     error kinds, and CLI exit codes; could pin full baseline result closure
     against `_expected_baseline_result()` alongside the usage exit-code
     assertions).
   - `test_pin_number_name_and_net_fields_are_readable` (currently field-level
     checks on D1 pins/pads/models only; could additionally pin full baseline
     result closure via `_expected_baseline_result()` while keeping the
     readability assertions).

Proposed Round DP: probe the two mutation-summary scenarios in two separate
processes (trimmed outputs, same discipline as DN/DO), confirm byte-identical
outputs, then add full finding-dict, ordered findings-list, summary/coverage
and full-result closure pins for those two tests; handle the two CLI/baseline
wrappers afterward. Code commit first, report separate, no push.
