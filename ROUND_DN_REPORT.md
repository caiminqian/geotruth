# Round DN Report

## Baseline

Starting HEAD observed at task start: `394856f` (docs: add Round DM report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.41s
```

Scope: only `tests/test_check2.py`; no production change.

## Probe

Each of the three target scenarios was probed via
`/dev/shm/geotruth-tmp/probe_dn.py` in two separate Python processes. The probe
reused the exact scenario construction from each test and dumped only
`{findings, summary, coverage, matched, unmatched_pcb, unmatched_schematic}` as
sorted JSON (`sort_keys=True`, `ensure_ascii=False`), excluding `components` and
absolute path fields (`pcb`/`schematic`/`reference_file`). No temp paths
appeared in the trimmed output (`/dev/shm` and `/tmp` substring counts were 0).
It printed only file size, sha256, finding count and kinds. Both process outputs
per case were byte-identical (`cmp` exit 0):

- `test_pin_net_collapse_detail_exact_kind_and_fields` (D1 pad 2 net `GND -> $1N1`):
  1,046 B, sha256
  `411538ab3fa1a2fc6a1554386ce84e64aa19861aedfeb5baad3f3452cd4e4f3d`,
  findings count **1**, kinds/order `["PIN_NET_COLLAPSE"]`, `cmp` IDENTICAL.
  Summary `matched=2`, `error_findings=1`, `info_findings=0`,
  `no_reference=0`, `by_kind={"PIN_NET_COLLAPSE": 1}`; coverage
  `schematic_instances=5`, `physical_components_matched=2`,
  `schematic_instances_without_pcb=3`, `pcb_components_without_schematic=0`,
  `reference_entries=4`, `matched_components_with_reference=2`;
  `unmatched_schematic` 3 baseline entries, `unmatched_pcb` 0.
- `test_polarity_cathode_on_supply_detail_exact_kind_and_fields`
  (D1 pad 2 net `GND -> VCC`): 1,087 B, sha256
  `8cd2966a79b73827ff8bf292bedee32357db1b385cfd1ae91aa2bc49f2ab4d08`,
  findings count **1**, kinds/order `["POLARITY_NET_SUSPECT"]`, `cmp` IDENTICAL.
  Summary `matched=2`, `error_findings=1`, `info_findings=0`,
  `no_reference=0`, `by_kind={"POLARITY_NET_SUSPECT": 1}`; coverage same as
  baseline; `unmatched_schematic` 3 baseline entries, `unmatched_pcb` 0.
- `test_polarity_net_suspect_detail_exact_kind_and_fields`
  (swap D1 Pin Number `1<->2`): 1,638 B, sha256
  `fa668b61453729a215d28af8a65830f3aa4f332098849b1c9fad98671c4bd2ed`,
  findings count **3**, kinds/order
  `["PIN_FUNCTION_MISMATCH", "PIN_FUNCTION_MISMATCH",
  "POLARITY_NET_SUSPECT"]`, `cmp` IDENTICAL. Summary `matched=2`,
  `error_findings=3`, `info_findings=0`, `no_reference=0`,
  `by_kind={"PIN_FUNCTION_MISMATCH": 2, "POLARITY_NET_SUSPECT": 1}`;
  coverage same as baseline; `unmatched_schematic` 3 baseline entries,
  `unmatched_pcb` 0.

## Change

Edited `tests/test_check2.py` only; no production code changed (155 insertions,
3 deletions). All existing assertions were kept; **no assertions were removed**.
The three deleted lines were the inline `check_pin_mapping(..., _write_tmp(...))`
calls in the three target tests, replaced with a captured `tmp = _write_tmp(...)`
plus `check_pin_mapping(..., tmp)` so the expected full result can use the
dynamic temp path.

- Added shared constants/helpers: `_EXPECTED_COLLAPSE_SUMMARY`,
  `_EXPECTED_COLLAPSE_COVERAGE`, `_EXPECTED_CATHODE_SUPPLY_SUMMARY`,
  `_EXPECTED_CATHODE_SUPPLY_COVERAGE`,
  `_expected_pin_net_collapse_finding()`,
  `_expected_cathode_supply_finding()`, `_expected_collapse_result(pcb_path)`,
  `_expected_cathode_supply_result(pcb_path)`.
- `test_pin_net_collapse_detail_exact_kind_and_fields`: added full finding-dict
  equality, ordered findings-list equality, summary/coverage equality, and full
  result closure `result == _expected_collapse_result(tmp)`.
- `test_polarity_cathode_on_supply_detail_exact_kind_and_fields`: added full
  finding-dict equality, ordered findings-list equality, summary/coverage
  equality, and full result closure
  `result == _expected_cathode_supply_result(tmp)`.
- `test_polarity_net_suspect_detail_exact_kind_and_fields`: added full
  polarity-finding equality (`finding == expected_findings[2]`), ordered
  findings-list equality, summary/coverage equality, and full result closure
  `result == _expected_swap_d1_result(tmp)` reusing the DM swap-D1 builders.

## Verification

`tests/test_check2.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.41s
```

Pure Python runner also passed (`python tests/test_check2.py`:
`18 check2 tests passed`).

## Commit

`17469af` test(check2): pin collapse and polarity detail findings exactly
(code only, 1 file changed, 155 insertions / 3 deletions). The report is
committed separately as `docs: add Round DN report`.

## DO Proposal

### check2 full-pin audit (remaining)

Next tests in `tests/test_check2.py` still lacking full finding-dict / ordered
findings-list / full-result pins:

1. Exact-kind detail tests:
   - `test_pin_function_mismatch_detail_exact_kind_and_fields`
   - `test_pin_pad_number_mismatch_detail_exact_kind_and_fields`
   - `test_no_reference_detail_exact_kind_and_fields` (also pins `references=[]`
     where `reference_file` is `None`)
2. Mutation-summary tests:
   - `test_two_pad_component_with_both_pads_on_same_net_collapses`
   - `test_missing_reference_is_info_not_error`
3. CLI/baseline wrappers:
   - `test_cli_check2_baseline_and_usage`
   - `test_pin_number_name_and_net_fields_are_readable` (currently field-level
     checks only; could pin full baseline result closure)

Proposed Round DO: probe the full serialized `check_pin_mapping` outputs for
the remaining three exact-kind detail tests in two separate processes, confirm
byte-identical trimmed outputs, then add full finding-dict, ordered
findings-list and full-result closure pins while keeping existing assertions;
after that handle the mutation-summary tests and CLI/baseline wrappers. Code
commit first, report separate, no push.

