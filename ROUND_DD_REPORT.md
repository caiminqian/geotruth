# Round DD Report

## Baseline

Starting commit: `5f746d1` (docs: add Round DC report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.35s
```

## Probe

Ran `/dev/shm/geotruth-tmp/probe_dd.py` in two separate processes over the three
PnP exact-field mutation scenarios, dumping the full `result["findings"]` list
with `json.dumps(..., sort_keys=True, ensure_ascii=False)`. Both process outputs
were byte-identical (`cmp` exit 0; both sha256
`73edebbac62285c036cbb654d581f3a35d6df64da739e84f71112b8091adabaf`).

- Position deviation (`_mutate_pnp_position(pack, "D1", "5.75mm")`): exactly
  **1** finding total — `PICKPLACE_POSITION_DEVIATION`, `net` `None`,
  `x` `5.2495704`, `y` `-5.828014759999999`; `detail`: `designator` `D1`,
  `source_mm` `[5.24957, -5.828015]`, `file_mm` `[5.75, -5.828]`,
  `delta_x_mm` `0.50043`, `delta_y_mm` `1.5e-05`, `deviation_mm` `0.50043`,
  `tolerance_mm` `0.01`; `message`:
  `坐标文件中 D1 的位置偏离源工程（5.250,-5.828 mm → 5.750,-5.828 mm）`.
- Device missing (`_mutate_pnp_deleting(pack, "R1")`): exactly **1** finding
  total — `PICKPLACE_DEVICE_MISSING`, `net` `None`, `x` `None`, `y` `None`;
  `detail`: `designator` `R1`, `source` `pcb`; `message`:
  `坐标文件中没有源工程器件 R1 的装配位置`.
- Device extra (`_mutate_pnp_add_fake(pack, "U99")`): exactly **1** finding
  total — `PICKPLACE_DEVICE_EXTRA`, `net` `None`, `x` `None`, `y` `None`;
  `detail`: `designator` `U99`, `source` `pick_and_place`; `message`:
  `坐标文件中存在 U99，但源工程 PCB 没有该器件`.

All three scenarios produce exactly one finding total, so each test pins both
the full hit dict and the full findings list (`result["findings"] == [hit]`).

## Change

Edited `tests/test_check4.py` only; no production code changed. All existing
individual-field assertions were kept.

- `test_pick_place_position_deviation_detail_exact_kind_and_fields` (L348-397):
  added `assert hit == {...}` with the complete
  `PICKPLACE_POSITION_DEVIATION` dict and `assert result["findings"] == [hit]`.
- `test_pick_place_device_missing_detail_exact_kind_and_fields` (L399-428):
  added `assert hit == {...}` with the complete `PICKPLACE_DEVICE_MISSING` dict
  and `assert result["findings"] == [hit]`.
- `test_pick_place_device_extra_detail_exact_kind_and_fields` (L444-473):
  added `assert hit == {...}` with the complete `PICKPLACE_DEVICE_EXTRA` dict
  and `assert result["findings"] == [hit]`.

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.41s
```

## Commit

`101aef4` test(check4): pin PnP findings exactly (code only). The report is
committed separately as `docs: add Round DD report`.

## Audit for Round DE

Remaining weaker/partial pins in `tests/test_check4.py` after Round DD:

- Gerber exact-field tests lacking full-dict equality (the two Round DE
  targets):
  - `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (L634-673)
    has `summary["total_findings"] == 1` and individual field pins, but no
    `hit == {...}` / `result["findings"] == [hit]` pin.
  - `test_gerber_pad_missing_exact_kind_severity_detail_and_message`
    (L880-912) pins individual fields only. Its mutation (shifting the top pad
    endpoint) yields **two** findings: `GERBER_PAD_MISSING` plus a matching
    `GERBER_PAD_EXTRA`, as already pinned in
    `test_top_pad_findings_are_not_duplicated` (L586-631).
- BOM/PnP scenario detail-only tests:
  - `test_deleting_bom_line_reports_missing_device` (L250-261) pins only
    `detail` plus missing/extra counts.
  - `test_small_pick_place_deviation_is_reported` (L327-345) pins only
    `detail` (with a redundant duplicate `deviation_mm` assert).
  - `test_extra_pick_place_designator_is_reported` (L430-441) pins only
    `detail` plus missing/extra counts.
- Shifted-top-pad scenario missing branch:
  - `test_shifted_top_pad_endpoint_in_copied_zip_is_reported` (L475-514) pins
    full-dict equality for the `GERBER_PAD_EXTRA` finding, while the
    `GERBER_PAD_MISSING` finding is pinned via `detail` only; full
    missing/extra dicts are already covered by
    `test_top_pad_findings_are_not_duplicated`.

### Round DE Proposal

Next small step: handle only the two Gerber exact-field tests, leaving the
scenario detail-only tests as count/detail checks and not duplicating full-dict
pins already owned by dedicated tests.

1. Probe both Gerber exact-field mutations (extra top pad injection, shifted
   top pad endpoint) in two separate processes each with sorted JSON dumps,
   confirm byte-identical output, and explicitly record finding counts: the
   extra-pad mutation should yield exactly one finding; the shifted-endpoint
   mutation is expected to yield two (`GERBER_PAD_MISSING` +
   `GERBER_PAD_EXTRA`) and its list order must be confirmed deterministic.
2. In `test_gerber_pad_extra_exact_kind_severity_detail_and_message`, add
   `hit == {...}` and `result["findings"] == [hit]`, keeping existing checks.
3. In `test_gerber_pad_missing_exact_kind_severity_detail_and_message`, pin
   `hit == {...}` and pin the complete two-element `result["findings"]` list
   exactly (including order, or explicitly explaining the order) rather than
   asserting `result["findings"] == [hit]`.
4. Optionally promote the `GERBER_PAD_MISSING` branch of
   `test_shifted_top_pad_endpoint_in_copied_zip_is_reported` if a
   scenario-level full pin is desired; otherwise leave it as detail-only since
   the dedicated tests will own both full dicts.
