# Round DM Report

## Baseline

Starting HEAD observed at task start: `4f4bce4` (docs: add Round DL report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.43s
```

Scope: only `tests/test_check2.py`; no production change.

## Probe

Each of the three target cases was probed via
`/dev/shm/geotruth-tmp/probe_dm.py` in two separate Python processes. The probe
dumped only `{findings, summary, coverage, matched, unmatched_pcb,
unmatched_schematic}` as sorted JSON (`sort_keys=True`, `ensure_ascii=False`),
excluding `components` and the absolute path fields (`pcb`/`schematic`/
`reference_file`); temp schematic paths were normalized. It printed only file
size, sha256, finding count and kinds. Both process outputs per case were
byte-identical (`cmp` exit 0):

- `test_swapping_d1_pin_numbers_is_found` (swap D1 Pin Number `1<->2`):
  1,638 B, sha256
  `fa668b61453729a215d28af8a65830f3aa4f332098849b1c9fad98671c4bd2ed`,
  findings count **3**, kinds/order
  `["PIN_FUNCTION_MISMATCH", "PIN_FUNCTION_MISMATCH", "POLARITY_NET_SUSPECT"]`,
  `cmp` IDENTICAL. Summary `matched=2`, `error_findings=3`, `info_findings=0`,
  `no_reference=0`, `by_kind={"PIN_FUNCTION_MISMATCH": 2,
  "POLARITY_NET_SUSPECT": 1}`; coverage `schematic_instances=5`,
  `physical_components_matched=2`, `schematic_instances_without_pcb=3`,
  `pcb_components_without_schematic=0`, `reference_entries=4`,
  `matched_components_with_reference=2`; `unmatched_schematic` 3 baseline
  entries, `unmatched_pcb` 0.
- `test_mutated_pad_number_breaks_number_set` (D1 PAD `e15` num `2 -> 3`):
  1,156 B, sha256
  `b32f03bfed0bd6838cd239f978842a4221a1cdcc14419a9ced60655e466db0a2`,
  findings count **1**, kinds/order `["PIN_PAD_NUMBER_MISMATCH"]`, `cmp`
  IDENTICAL. Summary `matched=2`, `error_findings=1`, `info_findings=0`,
  `no_reference=0`, `by_kind={"PIN_PAD_NUMBER_MISMATCH": 1}`; coverage same as
  baseline; `unmatched_schematic` 3 baseline entries, `unmatched_pcb` 0.
- `test_symmetric_resistor_number_swap_is_not_an_error` (swap R1 Pin Number
  `1<->2`): 781 B, sha256
  `9d5ce9916593004f93c929d5024e9c7dbe7185be93ad071df00378eb9de1a339`,
  findings count **0**, kinds/order `[]`, `cmp` IDENTICAL. Summary `matched=2`,
  `error_findings=0`, `info_findings=0`, `no_reference=0`, `by_kind={}`;
  coverage same as baseline; `unmatched_schematic` 3 baseline entries,
  `unmatched_pcb` 0.

## Change

Edited `tests/test_check2.py` only; no production code changed (333 insertions,
3 deletions). All existing assertions were kept; **no assertions were removed**.
The three deleted lines were the inline `check_pin_mapping(_write_tmp(...), ...)`
calls in the three target tests, replaced with a captured `tmp = _write_tmp(...)`
plus `check_pin_mapping(tmp, ...)` so the expected full result can use the
dynamic temp path.

- Added shared helpers/constants: `_UNMATCHED_SCHEMATIC_BASELINE`,
  `_EXPECTED_SWAP_D1_SUMMARY`, `_EXPECTED_SWAP_D1_COVERAGE`,
  `_EXPECTED_PAD_NUM_SUMMARY`, `_EXPECTED_PAD_NUM_COVERAGE`,
  `_EXPECTED_SYM_R1_SUMMARY`, `_EXPECTED_SYM_R1_COVERAGE`,
  `_reference_file_path`, `_D1_BASELINE_SYMBOL_PINS`,
  `_D1_BASELINE_PCB_PADS`, `_expected_d1_component`,
  `_expected_r1_component`.
- Added `_expected_swap_d1_findings()`, `_expected_pad_num_finding()`,
  `_expected_swap_d1_result(schematic_path)`, `_expected_pad_num_result(pcb_path)`
  and `_expected_sym_r1_result(schematic_path)` builders pinning complete result
  dicts (findings, components/pins/pads, summaries, coverage, unmatched lists,
  dynamic fixture/reference paths).
- `test_swapping_d1_pin_numbers_is_found`: kept the filtered error-kinds
  assertion; added filtered full-dict equality per kind (two
  `PIN_FUNCTION_MISMATCH` findings and one `POLARITY_NET_SUSPECT` finding),
  ordered full-findings-list equality, summary/coverage equality, and full
  result closure `result == _expected_swap_d1_result(tmp)`.
- `test_mutated_pad_number_breaks_number_set`: kept the filtered error-kinds
  assertion and detail check; added full finding-dict equality
  (`hits[0] == expected_finding`), ordered findings-list equality, summary/
  coverage equality, and full result closure
  `result == _expected_pad_num_result(tmp)`.
- `test_symmetric_resistor_number_swap_is_not_an_error`: kept `_error_kinds
  == []`; added `_all_kinds(result) == []`, exact `result["findings"] == []`,
  summary/coverage equality, and full result closure
  `result == _expected_sym_r1_result(tmp)`.
- Tuple/list nuance: production returns 2-tuples for symbol pin `position` in
  memory (JSON probe renders arrays), so expected dicts use tuples for
  `position` while pads/centers remain lists.

## Verification

`tests/test_check2.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.43s
```

Pure Python runner also passed (`python tests/test_check2.py`:
`18 check2 tests passed`).

## Commit

`d38e85d` test(check2): pin pin-swap and pad-number findings exactly
(code only, 1 file changed, 333 insertions / 3 deletions). The report is
committed separately as `docs: add Round DM report`.

## DN Proposal

### check2 full-pin audit (remaining)

Next tests in `tests/test_check2.py` still lacking full finding-dict / ordered
findings-list / full-result pins:

1. Exact-kind detail tests (they assert kind/severity/detail/message subsets
   but not full dicts or ordered findings lists):
   - `test_pin_net_collapse_detail_exact_kind_and_fields`
   - `test_polarity_cathode_on_supply_detail_exact_kind_and_fields`
   - `test_polarity_net_suspect_detail_exact_kind_and_fields`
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

Proposed Round DN: probe the full serialized `check_pin_mapping` outputs for
the six exact-kind detail tests in two separate processes, confirm
byte-identical trimmed outputs, then add full finding-dict, ordered
findings-list and full-result closure pins while keeping existing assertions.
Code commit first, report separate, no push.
