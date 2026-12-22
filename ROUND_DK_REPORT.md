# Round DK Report

## Baseline

Starting HEAD observed at task start: `d7f7a70` (docs: add Round DJ report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.26s
```

Scope: only `tests/test_check3.py`; no production change.

## Probe

Each of the three DK-named CLI tests was probed via
`/dev/shm/geotruth-tmp/probe_dk.py` in two separate Python processes, dumping
the full `cli.check3` output plus `cli.main` exit code/stdout/stderr as sorted
JSON (`sort_keys=True`, `ensure_ascii=False`). Both process outputs per test
were byte-identical (`cmp` exit 0):

- `test_cli_check3_returns_findings_and_summary` (1,838 B, sha256
  `d0fb17147719bbb276c7994006965b42b673d35c5c2ccf06e9162b394c4420cd`):
  count **1**, kinds `["SPACING_VIOLATION"]`, order single finding; level
  `HARD`, net `$1N1`, x `200.0`, y `-185.0`, clearance `9.569`, threshold
  `10.0`, pour_clearance `6.0`, disposition `foreign_net_hard`; summary
  `elements=12`, `element_counts={"LINE": 7, "VIA": 1, "PAD": 4}`,
  `raw_hard=1`, `dispositioned_hard=1`, `hard_downgrades=0`,
  `disposition_counts={"foreign_net_hard": 1}`; `spacing_bands`
  `foreign_total=1`, `foreign_short=0`, `lt_4_mil=0`, `4_to_6_mil=0`,
  `over_6_mil=1`.
- `test_cli_check3_accepts_pour_clearance_option` (4,964 B, sha256
  `cb2e862a976234f77172f93257c5ded79766e35a9112c2592ca0d1d14cd212a9`):
  same finding/count/order/bands, with `pour_clearance=8.0` propagated to both
  `detail["pour_clearance"]` and `detail["disposition_predicate"]["pour_keepout"]`.
  CLI `main(["check3", fixture, "--min-spacing", "10", "--pour-clearance",
  "8"])` gives rc **0**, stderr `""`, stdout the exact indented JSON dump of
  the full result plus trailing newline; `main(["check3", fixture,
  "--pour-clearance=-1"])` gives rc **2**, stdout `""`, stderr the usage line
  `usage: geotruth check3 <file.epcb2> [--min-spacing N] [--pour-clearance N]\n`.
- `test_cli_rejects_missing_spacing_value` (324 B, sha256
  `c1dd283fdf3cbbc63f10c45a0415c81e5d6850403cd96fe458ba8411e8f7310e`):
  both `main(["check3"])` and `main(["check3", fixture, "--min-spacing",
  "abc"])` give rc **2**, stdout `""`, stderr exactly the same usage line as
  above.

## Change

Edited `tests/test_check3.py` only; no production code changed (131
insertions, 0 deletions). Existing assertions were kept; **no assertions were
removed**.

- Added `_capture_cli(argv)` helper capturing rc/stdout/stderr around
  `cli.main`; added `_expected_cli_spacing_detail(pour_clearance)` and
  `_expected_cli_check3_output(pour_clearance)` builders pinning the complete
  result dict (including every finding/detail/predicate field, element counts,
  disposition summary and spacing bands).
- `test_cli_check3_returns_findings_and_summary`: added exact
  `spacing_bands` equality, exact `out["findings"] == expected["findings"]`,
  and full `out == expected_output` equality.
- `test_cli_check3_accepts_pour_clearance_option`: added exact
  `spacing_bands`/`findings`/full-output equality for `pour_clearance=8.0`,
  plus exact `main` capture assertions for the valid invocation (rc 0, exact
  indented JSON stdout with trailing newline, empty stderr) and the
  `--pour-clearance=-1` rejection (rc 2, empty stdout, exact usage stderr).
- `test_cli_rejects_missing_spacing_value`: added exact `main` capture
  assertions (rc 2, empty stdout, exact usage stderr) for both missing-value
  and non-numeric `--min-spacing abc` invocations.

Path note: the result's `"file"` field is the fixture's absolute path. It is
pinned dynamically as `str(FIXTURE)` (and expected stdout is generated from
that expected dict), so no hardcoded absolute path is baked in.

## Verification

`tests/test_check3.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check3.py -q
17 passed in 0.34s
```

## Commit

`4ca5684` test(check3): pin CLI findings summary and rejection exactly (code
only, 1 file, 131 insertions / 0 deletions). The report is committed
separately as `docs: add Round DK report`.

## DL Proposal

### check3 pin-axis audit

`tests/test_check3.py` (17 tests) finding/CLI-output pinning is exhausted:
all finding-producing tests now pin full `to_dict()` finding dicts and the
ordered findings list (`[hit]`, `[expected_other, expected_near]`,
`[expected_below, expected_band]`), the clean-fixture test pins
`findings == []`, and the three CLI tests pin full `cli.check3` results,
exact pretty-JSON stdout and exact rejection rc/stdout/stderr. Minor residual
(not finding/CLI-pin gap): `test_clean_fixture_models_expected_elements` pins
element counts and net set only, not full serialized element details; and
`test_cli_check3_returns_findings_and_summary` pins the `cli.check3` dict
without capturing `main` stdout (the pour-clearance test already covers that
serialization path).

### Next queue item: `tests/test_check2.py`

Per the Round DF queue, move to `tests/test_check2.py` (current pins are
mostly filtered kind lists / per-field detail dicts rather than full finding
dicts and ordered findings-list closure). First three tests:

1. `test_baseline_is_handoff_clean` — pins `matched`, empty error-kind list
   (severity-filtered), summary `no_reference` and coverage fields; does not
   pin the complete `result["findings"]` list (could hide non-error findings)
   or full result closure.
2. `test_duplicate_designator_is_reported_not_silently_skipped` — pins one
   filtered `DUPLICATE_DESIGNATOR` hit's severity/count fields plus summaries;
   no full finding-dict equality or full findings-list closure.
3. `test_duplicate_designator_detail_exact_kind_and_fields` — pins detail and
   message exactly but not full `finding == {...}` equality (any extra fields
   outside detail/message/kind/severity would slip through) nor complete
   findings-list equality.

Proposed Round DL: probe the full serialized `check_pin_mapping` findings
(and any non-finding summary fields worth pinning) for these three tests in
two separate processes, confirm byte-identical output, then add full
finding-dict and ordered findings-list equality pins while keeping existing
assertions. Code commit first, report separate, no push.
