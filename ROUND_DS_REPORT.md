# Round DS Report

Baseline full-result closure pin in `tests/test_check4.py` only. No production changes, no push.

## Baseline

- HEAD before work: `0fab746` (`docs: add Round DR report`)
- Test command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
- Baseline result: `23 passed`

## Canonical Baseline Result

- Canonical JSON: `json.dumps(result, sort_keys=True, ensure_ascii=False).encode("utf-8")`
- Bytes: `5551`
- SHA-256[:16]: `e83afdf22506c097`
- `summary`: all 10 counters zero; `findings`: `[]`
- Top-level keys: `production_dir`, `source_pcb`, `tolerance_mm`, `package`, `source`, `top_layer`, `copper_layers`, `pad_comparison`, `coverage`, `not_covered`, `summary`, `findings`

## Six Dynamic Path Fields

The generated `_expected_baseline_result()` keeps these six path fields dynamic instead of pinning absolute checkout paths:

- `production_dir` -> `str(PRODUCTION)`
- `source_pcb` -> `str(PCB)`
- `package.gerber.archive` -> `str(PRODUCTION / "Gerber_cli-demo.zip")`
- `package.bom.path` -> `str(PRODUCTION / "BOM_cli-demo.csv")`
- `package.pick_and_place.path` -> `str(PRODUCTION / "PickAndPlace_cli-demo.csv")`
- `source.file` -> `str(PCB)`

## Change

- Script: `/dev/shm/geotruth-tmp/gen_ds.py` imported helpers from `tests/test_check4.py`, ran `check_production(PRODUCTION, PCB)`, generated the repr via `pprint.pformat(..., sort_dicts=False)`, replaced the six path values with `Expr` expressions, validated the generated helper parses and equals the live result, and inserted `def _expected_baseline_result() -> dict:` immediately before `def test_baseline_reports_consistent_package()`.
- Generator output: `inserted_bytes 10144 canonical_sha16 e83afdf22506c097` (did not print the dict).
- Test edit: added `assert result == _expected_baseline_result()` immediately after `result = check_production(PRODUCTION, PCB)` in `test_baseline_reports_consistent_package`; all existing assertions kept.
- Diff: `1 file changed, 171 insertions(+)`.

## Verification

- Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q`
- Result: `23 passed in 5.51s`
- Canonical re-check: `bytes 5551 sha16 e83afdf22506c097`, `summary_nonzero 0`
- Code commit: `e61850b` — `test(check4): pin baseline full result exactly`
- Report commit: separate `docs: add Round DS report` commit (this file).
- No push performed.

## DT Proposal

1. Pin the remaining `check4` mutation summary dicts in file order, following the list in `ROUND_DR_REPORT.md` §DS Proposal item 2. First four in file order:
   - `test_bom_device_missing_detail_exact_kind_and_fields` — `_mutate_bom_deleting(pack, "R1")`
   - `test_small_pick_place_deviation_is_reported` — `_mutate_pnp_position(pack, "D1", "5.75mm")`
   - `test_pick_place_position_deviation_detail_exact_kind_and_fields` — `_mutate_pnp_position(pack, "D1", "5.75mm")`
   - `test_pick_place_device_missing_detail_exact_kind_and_fields` — `_mutate_pnp_deleting(pack, "R1")`
2. Continue through the remaining named mutation tests in `ROUND_DR_REPORT.md` (pick-place, Gerber pad, drill hole cases), generating each expected summary programmatically rather than hand-typing dicts. `test_baseline_reports_consistent_package` is closed by this round; `test_cli_check4_baseline_and_usage` is not a mutation summary pin.
