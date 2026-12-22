# Round DQ Report

## Baseline

Starting HEAD observed at task start: `2a6c220` (docs: add Round DP
report), confirmed via `git log --oneline -3`.

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 0.61s
```

Scope: `tests/test_check2.py` only, two CLI/baseline wrapper tests
(`test_cli_check2_baseline_and_usage`,
`test_pin_number_name_and_net_fields_are_readable`); no production change.

## Probe

Probe script `/dev/shm/geotruth-tmp/probe_dq.py` reused each test's exact
scenario construction (`cli.check2(str(SCHEMATIC), str(PCB))` for the CLI test
and `check_pin_mapping(SCHEMATIC, PCB)` for the readability test), imported
the existing `tests/test_check2.py` helpers/constants, and was run in two
separate Python processes per scenario. Each process wrote sorted JSON
(`sort_keys=True`, `ensure_ascii=False`) of only
`{findings, summary, coverage, matched, unmatched_pcb, unmatched_schematic}`
to `/dev/shm/geotruth-tmp/`; `components` and absolute path fields were
excluded. Printed only byte size, sha256, cmp result, finding count/kinds,
matched, and whether the full result equals `_expected_baseline_result()`.

- CLI scenario (`dq_cli_a.json` / `dq_cli_b.json`): 781 B, sha256
  `9d5ce9916593004f93c929d5024e9c7dbe7185be93ad071df00378eb9de1a339`,
  findings count **0**, kinds `[]`, matched `2`,
  `closure_equals_helper=true`, `cmp` IDENTICAL.
- Readability scenario (`dq_readable_a.json` / `dq_readable_b.json`): 781 B,
  sha256 `9d5ce9916593004f93c929d5024e9c7dbe7185be93ad071df00378eb9de1a339`,
  findings count **0**, kinds `[]`, matched `2`,
  `closure_equals_helper=true`, `cmp` IDENTICAL.
- Cross-scenario: CLI and readability outputs share the same 781 B / same
  sha256 (both are the baseline result subset).

## Change

Edited `tests/test_check2.py` only (2 insertions, 0 deletions); no production
code changed. All existing assertions were kept; **no assertions were
removed** (existing `matched`/`_error_kinds` checks, readability field checks,
and CLI exit-code assertions are retained even though the closure subsumes
some of them).

- `test_pin_number_name_and_net_fields_are_readable`: appended
  `assert result == _expected_baseline_result()` after the existing
  field-level readability assertions.
- `test_cli_check2_baseline_and_usage`: added
  `assert result == _expected_baseline_result()` after the existing
  `matched`/`_error_kinds` assertions, keeping both CLI usage exit-code checks
  (`cli.main(["check2"]) == 2` and missing-PCB usage `== 2`).

## Verification

`tests/test_check2.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check2.py -q
18 passed in 1.00s
```

## Commit

`309c55f` test(check2): pin CLI and readability baseline results exactly
(code only, 1 file changed, 2 insertions). The report is committed separately
as `docs: add Round DQ report`. No push.

## DR Proposal

### Remaining-pin audit across `tests/`

Full-result closure pins (`assert result == ...` / `_expected_*_result()`) are
currently present only in `tests/test_check2.py`; a grep across `tests/*.py`
found no full-result closure pins in any other test file. After DQ,
`tests/test_check2.py` has full-output pins on all result-producing tests;
the two remaining tests there are structural/fixture metadata checks
(`test_symbol_pins_are_not_shared_between_instances`,
`test_pin_refs_every_entry_matches_fixture_symbol_attr`), not result-pin
candidates.

Per-file test counts from `^def test_` (total 188):

| File | Tests | Notes |
| --- | ---: | --- |
| `tests/test_check4.py` | 23 | all call `check_production` (22 direct + 1 CLI wrapper); field-level pins only |
| `tests/test_report_html.py` | 19 | HTML rendering/CLI, not check-result closure |
| `tests/test_check2.py` | 18 | full-result pins complete after DQ |
| `tests/test_check3.py` | 17 | `check_spacing` findings lists; no full-result closure pin |
| `tests/test_disposition.py` | 16 | disposition/level helpers, not a single result dict |
| `tests/test_attribute.py` | 16 | attribution helper tests |
| `tests/test_inject.py` | 11 | mutation injection tests |
| `tests/test_kicad.py` | 11 | parser/geometry tests |
| `tests/test_check1.py` | 10 | check1 findings; no full-result closure pin |
| `tests/test_pad_hole_geometry.py` | 9 | geometry helpers |
| `tests/test_sixlayer_v2.py` | 8 | six-layer loader/findings |
| `tests/test_pour_semantics.py` | 6 | pour geometry |
| `tests/test_pad_zero_copper.py` | 5 | geometry helpers |
| `tests/test_transform_matrix.py` | 5 | transform matrices |
| `tests/test_arc_polyline.py` | 5 | arc/polyline parsing |
| `tests/test_golden.py` | 4 | count-level golden checks for check1–check4 |
| `tests/test_pad_geometry.py` | 3 | pad transform helpers |
| `tests/test_demo_fixture.py` | 2 | fixture parse/placement |

No `tests/test_pin_refs.py` exists; `pin_refs.json` metadata/fixture
consistency is already pinned by
`test_pin_refs_every_entry_matches_fixture_symbol_attr` in `test_check2.py`.

### Proposed next queue item

**Round DR: full-output pins for `tests/test_check4.py`** (largest unpinned
check-result file: 23 tests, all returning/using structured `check_production`
results, currently only field-level assertions). Follow with `test_check3.py`
(17 tests, `check_spacing` findings lists) and `test_check1.py` (10 tests) in
that order. `pin_refs` needs no separate queue item (already covered by the
check2 metadata cross-check). Rationale: prioritize production check-result
APIs that return rich result dicts and are currently only partially pinned,
starting with check4 by unpinned test count; report_html/disposition/attribute
etc. are rendering or helper suites, not full-result closure candidates.
