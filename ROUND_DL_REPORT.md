# Round DL Report

## Baseline

Starting HEAD observed at task start: `add4d36` (docs: add Round DK report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.35s
```

Scope: only `tests/test_check2.py`; no production change.

## Probe

Each target case was probed via `/dev/shm/geotruth-tmp/probe_dl.py` in two
separate Python processes, dumping the full `check_pin_mapping` result as sorted
JSON (`sort_keys=True`, `ensure_ascii=False`). Both process outputs per case
were byte-identical (`cmp` exit 0):

- baseline (`check_pin_mapping(SCHEMATIC, PCB)`, 2,266 B, sha256
  `478f4128325ebc78673a266316b367b4830912ec77ede5f04493e2fa562ffa96`):
  findings count **0**, kinds/order `[]`; `matched=2`; `components` designators
  `["D1", "R1"]`; `unmatched_schematic` 3 entries (null-designator
  `3faece34a69a1152`, `Power-5V`, `Ground-GND`), `unmatched_pcb` 0; summary
  `matched=2`, `error_findings=0`, `info_findings=0`, `no_reference=0`,
  `by_kind={}`; coverage `schematic_instances=5`,
  `physical_components_matched=2`, `schematic_instances_without_pcb=3`,
  `pcb_components_without_schematic=0`, `reference_entries=4`,
  `matched_components_with_reference=2`.
- duplicate designator (clone `D1_COMPONENT_ID` as `e9900001`; 2,435 B, sha256
  `b1d6fa04bcd20667a7f7ee97f831f6d8da92c6684893f9020ae558a77b4f23c6` after
  normalizing the unstable temp schematic path to `<TMPDIR>/<variant>.esch2`):
  findings count **1**, kinds/order `["DUPLICATE_DESIGNATOR"]`, severity
  `error`; full finding dict keys `kind`, `severity`, `message`, `net`, `x`,
  `y`, `detail`, with `net=x=y=None` and detail `designator="d1"`,
  `schematic_count=2`, `pcb_count=1`,
  `schematic_component_ids=["24945e43db35f4d7", "e9900001"]`,
  `pcb_component_ids=["8052bcab54d49116"]`; `matched=1`; `components`
  designators `["R1"]`; `unmatched_schematic` 5 entries (null 3 plus D1 twice),
  `unmatched_pcb` 1 entry (D1 `8052bcab54d49116`); summary `matched=1`,
  `error_findings=1`, `info_findings=0`, `no_reference=0`,
  `by_kind={"DUPLICATE_DESIGNATOR": 1}`; coverage
  `schematic_instances=6`, `physical_components_matched=1`,
  `schematic_instances_without_pcb=5`, `pcb_components_without_schematic=1`,
  `reference_entries=4`, `matched_components_with_reference=1`.

Both duplicate tests produce the same result apart from the `schematic` temp
path. That path is the only unstable field; the findings themselves are
byte-identical across processes and contain no path/timestamp. Fixture and
reference paths are deterministic (`SCHEMATIC`, `PCB`, repo `pin_refs.json`) and
are pinned dynamically rather than hardcoded.

## Change

Edited `tests/test_check2.py` only; no production code changed (322 insertions,
2 deletions). All existing assertions were kept; **no assertions were removed**.
The two deleted lines were the inline `check_pin_mapping(_write_tmp(lines,
".esch2"), PCB)` calls in the two duplicate tests, replaced with a captured
`tmp = _write_tmp(...)` plus `check_pin_mapping(tmp, PCB)` so the expected full
result can use the dynamic temp path.

- Added `_expected_baseline_result()`, `_expected_duplicate_finding()` and
  `_expected_duplicate_result(schematic_path)` builders pinning the complete
  result dicts (findings, components/pins/pads, summaries, coverage, unmatched
  lists, dynamic fixture/reference paths).
- `test_baseline_is_handoff_clean`: added `result["findings"] == []` and
  `result == _expected_baseline_result()` full closure.
- `test_duplicate_designator_is_reported_not_silently_skipped`: added
  `hit == expected_finding` full finding-dict equality, ordered
  `result["findings"] == [expected_finding]`, and full result closure
  `result == _expected_duplicate_result(tmp)`.
- `test_duplicate_designator_detail_exact_kind_and_fields`: added
  `finding == expected_finding`, ordered `result["findings"] ==
  [expected_finding]`, and full result closure
  `result == _expected_duplicate_result(tmp)`.
- Stable-subset note: only the duplicate tests' `schematic` temp path is
  unstable; it is pinned dynamically from the `tmp` path actually passed to
  `check_pin_mapping`, not baked in as a fixed temp name. No timestamps or
  other unstable fields were pinned.
- Tuple/list nuance: the JSON probe renders symbol pin `position` as arrays,
  but production returns 2-tuples in memory; expected dicts use tuples for
  `position` (pads/centers remain lists) so in-memory full-result equality is
  exact.

## Verification

`tests/test_check2.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.42s
```

## Commit

`945dc91` test(check2): pin baseline and duplicate-designator findings exactly
(code only, 1 file changed, 322 insertions / 2 deletions). The report is
committed separately as `docs: add Round DL report`.

## DM Proposal

### check2 pin-axis audit (remaining)

Next three finding-producing tests in file order still lacking full
finding-dict / ordered findings-list pins (the two intervening tests,
`test_symbol_pins_are_not_shared_between_instances` and
`test_pin_number_name_and_net_fields_are_readable`, do not assert
`check_pin_mapping` findings):

1. `test_swapping_d1_pin_numbers_is_found` — pins only the filtered
   `_error_kinds` list (`PIN_FUNCTION_MISMATCH`, `PIN_FUNCTION_MISMATCH`,
   `POLARITY_NET_SUSPECT`); no full finding-dict equality, no ordered
   full-findings-list closure, no full result closure.
2. `test_mutated_pad_number_breaks_number_set` — pins filtered error kinds plus
   one filtered hit's `detail` only; no full finding-dict equality (message /
   severity / net / x / y could vary), no ordered findings-list closure, no
   full result closure.
3. `test_symmetric_resistor_number_swap_is_not_an_error` — pins only
   `_error_kinds(result) == []`; could hide info findings. Needs
   `result["findings"] == []` (or exact full list) and full result closure.

Beyond these three, remaining pin gaps include the exact-kind detail tests
(`PIN_NET_COLLAPSE`, `POLARITY_NET_SUSPECT`, `PIN_FUNCTION_MISMATCH`,
`PIN_PAD_NUMBER_MISMATCH`, `NO_REFERENCE`), the mutation-summary tests
(`test_two_pad_component_with_both_pads_on_same_net_collapses`,
`test_missing_reference_is_info_not_error`) and `test_cli_check2_baseline_and_usage`.

Proposed Round DM: probe the full serialized `check_pin_mapping` outputs for
these three tests in two separate processes, confirm byte-identical output,
then add full finding-dict and ordered findings-list equality pins (plus full
result closure where stable) while keeping existing assertions. Code commit
first, report separate, no push.
