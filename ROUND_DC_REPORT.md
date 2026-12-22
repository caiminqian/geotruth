# Round DC Report

## Baseline

Starting commit: `d5117a2` (docs: add Round DB report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.44s
```

## Probe

Ran `/tmp/opencode/probe_dc.py` in two separate processes per scenario. It
copies the fixture pack, applies the exact rewrite used by each scenario test,
then dumps the full `result["findings"]` list as sorted JSON
(`sort_keys=True, indent=2, ensure_ascii=False, allow_nan=True`).

- BOM missing (`_mutate_bom_deleting(pack, "R1")`): both process outputs
  byte-identical (`cmp` exit 0; both sha256
  `ab1eff3eb03dd2305e3f05722a3ed1b41a26f72bd9c58a69ce64062ce3e77a2c`).
  Exactly one finding: `BOM_DEVICE_MISSING`, `net` `None`, `x` `None`, `y`
  `None`; `detail`: `designator` `R1`, `source` `pcb`; `message`:
  `BOM 中没有源工程器件 R1 的位号`.
- BOM extra (`_mutate_bom_add_fake(pack, "U99")`): both process outputs
  byte-identical (`cmp` exit 0; both sha256
  `314aa4ac532e70c5a0139f96932ec38076018fe3837ed2c0e132e18691c0dd35`).
  Exactly one finding: `BOM_DEVICE_EXTRA`, `net` `None`, `x` `None`, `y`
  `None`; `detail`: `designator` `U99`, `source` `bom`; `message`:
  `BOM 中有 U99，但源工程 PCB 没有该器件`.

## Change

Edited `tests/test_check4.py` only; no production code changed. Both scenarios
produce exactly one finding total, so each test pins both the full dict and the
full list.

- `test_bom_device_missing_detail_exact_kind_and_fields` (now L264-294): added
  `assert hit == {...}` with the complete `BOM_DEVICE_MISSING` dict and
  `assert result["findings"] == [hit]`, keeping all existing individual-field
  assertions.
- `test_bom_device_extra_detail_exact_kind_and_fields` (now L296-325): added
  `assert hit == {...}` with the complete `BOM_DEVICE_EXTRA` dict and
  `assert result["findings"] == [hit]`, keeping all existing individual-field
  assertions.

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.41s
```

## Commit

`135371e` test(check4): pin BOM missing and extra findings exactly (code only).

## Audit for Round DD

Remaining weaker/partial pins in `tests/test_check4.py` after Round DC:

- PnP dedicated exact-field tests lacking full-dict equality:
  - `test_pick_place_position_deviation_detail_exact_kind_and_fields`
    (L348-377)
  - `test_pick_place_device_missing_detail_exact_kind_and_fields` (L380-399)
  - `test_pick_place_device_extra_detail_exact_kind_and_fields` (L416-435)
  Each pins individual fields (`kind`, absence of `severity`,
  `normalize_level`, `net`, `x`, `y`, `detail`, `message`) but has no
  `hit == {...}` / `result["findings"] == [hit]` pin.
- Gerber exact-field tests lacking full-dict equality:
  - `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (L597-637)
    has `summary["total_findings"] == 1` and individual field pins, but no
    `hit == {...}` / `result["findings"] == [hit]` pin.
  - `test_gerber_pad_missing_exact_kind_severity_detail_and_message`
    (L843-875) pins individual fields only; note its mutation (shifting the
    top pad endpoint) actually yields two findings (`GERBER_PAD_MISSING` plus
    a matching `GERBER_PAD_EXTRA`), as already pinned in
    `test_top_pad_findings_are_not_duplicated` (L549-594).
- BOM/PnP scenario detail-only tests:
  - `test_deleting_bom_line_reports_missing_device` (L250-261) pins only
    `detail` plus missing/extra counts.
  - `test_small_pick_place_deviation_is_reported` (L327-345) pins only
    `detail` (with a redundant duplicate `deviation_mm` assert).
  - `test_extra_pick_place_designator_is_reported` (L402-413) pins only
    `detail` plus missing/extra counts.
- Additional partial scenario pin: `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`
  (L438-476) pins full-dict equality for the `GERBER_PAD_EXTRA` only, while
  `GERBER_PAD_MISSING` is pinned via `detail` only; full missing/extra dicts
  are already covered by `test_top_pad_findings_are_not_duplicated`.

Completed in earlier rounds / Round DC (not remaining):
`test_bom_device_missing_detail_exact_kind_and_fields` and
`test_bom_device_extra_detail_exact_kind_and_fields` now pin full dicts and
lists (Round DC); `test_moved_drill_holes_reports_missing_and_extra` pins both
full dicts (Round DA); `test_extra_drill_hole_exact_kind_severity_detail_and_message`
(L797-840) and `test_missing_drill_hole_exact_kind_severity_detail_and_message`
(L878-921) already pin `result["findings"] == [hit]` and `hit == {...}` (Round
CZ); `test_deleted_drill_holes_reports_missing` and
`test_extra_drill_hole_is_reported` now pin full lists (Round DB).

### Round DD Proposal

1. Probe the three PnP exact-field mutations
   (`_mutate_pnp_position(pack, "D1", "5.75mm")`,
   `_mutate_pnp_deleting(pack, "R1")`, `_mutate_pnp_add_fake(pack, "U99")`)
   and the two Gerber exact-field mutations (extra top pad injection, shifted
   top pad endpoint) in two separate processes each with sorted JSON dumps,
   confirming byte-identical outputs. Check finding counts explicitly:
   the Gerber missing mutation is expected to yield two findings.
2. Add full-dict pins to the three PnP exact-field tests: `hit == {...}` and,
   where the mutation yields exactly one finding total,
   `result["findings"] == [hit]`; keep all existing individual-field
   assertions.
3. Add full-dict pins to the two Gerber exact-field tests. For
   `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (expected one
   finding) pin `hit == {...}` and `result["findings"] == [hit]`. For
   `test_gerber_pad_missing_exact_kind_severity_detail_and_message` pin
   `hit == {...}` and pin the full two-element `result["findings"]` list
   exactly (ordering included, or explicitly explained) because the same
   mutation produces the additional `GERBER_PAD_EXTRA`; do not assert
   `result["findings"] == [hit]` there.
4. Keep the BOM/PnP scenario detail-only tests as count/detail checks unless
   they cover a field set not owned by a dedicated exact-field test; avoid
   duplicating full-dict pins already owned by the dedicated tests. Optionally
   promote the `GERBER_PAD_MISSING` branch of the shifted-top-pad scenario
   test if a scenario-level full pin is desired.
