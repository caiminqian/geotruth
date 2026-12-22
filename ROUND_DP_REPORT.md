# Round DP Report

## Baseline

Starting HEAD observed at task start: `74333ec` (docs: add Round DO report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 1.17s
```

Scope: only `tests/test_check2.py` (two mutation-summary tests); no production
change. CLI/baseline wrappers deferred to Round DQ.

## Probe

Each of the two target scenarios was probed via
`/dev/shm/geotruth-tmp/probe_dp.py` in two separate Python processes, reusing
the exact scenario construction from each test (importing `tests/test_check2.py`
helpers `_replace_pad_net` / `_write_tmp` and constants). The probe dumped only
`{findings, summary, coverage, matched, unmatched_pcb, unmatched_schematic}`
plus `reference_file_present` (bool) as sorted JSON (`sort_keys=True`,
`ensure_ascii=False`), excluding `components` and absolute path fields. Any
temp path was normalized to `<TMP>` and any `/dev/shm` or `/tmp` substring to
`<TMPROOT>`; the probe printed only file size, sha256, finding count/kinds, and
substring counts in the outputs were 0. Both process outputs per case were
byte-identical (`cmp` exit 0):

- `test_two_pad_component_with_both_pads_on_same_net_collapses`
  (D1 pads 1/2 both on `$1N1`): 1,078 B, sha256
  `c76e662142a578d3d2c34c971d41b7be01c3909e06fe546e6dfe6105c59452eb`,
  findings count **1**, kinds/order `["PIN_NET_COLLAPSE"]`, `cmp` IDENTICAL,
  `reference_file_present=true`. Summary `matched=2`, `error_findings=1`,
  `info_findings=0`, `no_reference=0`, `by_kind={"PIN_NET_COLLAPSE": 1}`;
  coverage `schematic_instances=5`, `physical_components_matched=2`,
  `schematic_instances_without_pcb=3`, `pcb_components_without_schematic=0`,
  `reference_entries=4`, `matched_components_with_reference=2`;
  `unmatched_schematic` 3 baseline entries, `unmatched_pcb` 0.
- `test_missing_reference_is_info_not_error` (`references=[]`): 1,395 B,
  sha256 `90beb2db832a6070b80b266f062c600f31c1b52506ac8a34404c679a37c55ed9`,
  findings count **2**, kinds/order `["NO_REFERENCE", "NO_REFERENCE"]`, `cmp`
  IDENTICAL, `reference_file_present=false`. Summary `matched=2`,
  `error_findings=0`, `info_findings=2`, `no_reference=2`,
  `by_kind={"NO_REFERENCE": 2}`; coverage `schematic_instances=5`,
  `physical_components_matched=2`, `schematic_instances_without_pcb=3`,
  `pcb_components_without_schematic=0`, `reference_entries=0`,
  `matched_components_with_reference=0`; `unmatched_schematic` 3 baseline
  entries, `unmatched_pcb` 0.

## Change

Edited `tests/test_check2.py` only; no production code changed (18 insertions,
1 deletion). All existing assertions were kept; **no assertions were removed**.
The one deleted line was the inline `check_pin_mapping(SCHEMATIC,
_write_tmp(lines, ".epcb2"))` call in the collapse test, replaced with a
captured `tmp = _write_tmp(...)` plus `check_pin_mapping(SCHEMATIC, tmp)` so the
expected full result can use the dynamic temp path.

- `test_two_pad_component_with_both_pads_on_same_net_collapses`: added full
  finding-dict equality via `_expected_pin_net_collapse_finding()`, ordered
  findings-list equality, summary/coverage equality, and full-result closure
  `result == _expected_collapse_result(tmp)` (reusing existing DP helpers and
  `_D1_BASELINE_*` / `_UNMATCHED_SCHEMATIC_BASELINE`).
- `test_missing_reference_is_info_not_error`: added ordered findings-list
  equality via `_expected_no_reference_findings()`, full summary/coverage
  equality, `result["reference_file"] is None`, and full-result closure
  `result == _expected_no_reference_result()`.

## Verification

`tests/test_check2.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.43s
```

## Commit

`1dabbf6` test(check2): pin collapse and missing-reference mutation findings exactly
(code only, 1 file changed, 18 insertions / 1 deletion). The report is committed
separately as `docs: add Round DP report`.

## DQ Proposal

### Next targets: CLI/baseline wrappers

1. `test_cli_check2_baseline_and_usage`: currently checks `matched`, error
   kinds, and CLI exit codes; add full baseline result closure
   `result == _expected_baseline_result()` alongside the usage exit-code
   assertions (no temp paths involved).
2. `test_pin_number_name_and_net_fields_are_readable`: currently field-level
   readability checks on D1 pins/pads/models only; add full baseline result
   closure `result == _expected_baseline_result()` while keeping the readability
   assertions.

### check2 remaining-pin audit

After DP, result-level full pins are present for all finding-producing tests:
baseline, duplicate designator (both), swap D1, pad number, symmetric resistor,
collapse (both), cathode supply, polarity-net-suspect, function mismatch, pad
number mismatch, missing reference (both). Remaining non-full-pin tests in
`tests/test_check2.py` are:

- `test_cli_check2_baseline_and_usage` (target 1 above, result returned by
  `cli.check2` only partially asserted);
- `test_pin_number_name_and_net_fields_are_readable` (target 2 above);
- `test_symbol_pins_are_not_shared_between_instances` (structural check on
  `_load_schematic` pins objects; not a `check_pin_mapping` result, so not a
  full-result pin candidate);
- `test_pin_refs_every_entry_matches_fixture_symbol_attr` (metadata/fixture
  cross-check on `pin_refs.json`; not a result pin).

After handling the two wrappers in DQ, no result-level full-output pins remain
in `tests/test_check2.py`; the next queue item after DQ can move to the next
unpinned test file/queue item as directed.
