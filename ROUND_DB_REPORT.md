# Round DB Report

## Baseline

Starting commit: `f46f618` (docs: add Round DA report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.35s
```

## Probe

Ran `/tmp/opencode/probe_db.py` in two separate processes per scenario. It
copies the fixture pack, applies the exact rewrite used by each scenario test,
then dumps the full `result["findings"]` list as sorted JSON
(`sort_keys=True, indent=2, ensure_ascii=False, allow_nan=True`).

- Deleted drill holes (`test_deleted_drill_holes_reports_missing`): removes
  `X5.08Y-4.699\n` from both `Drill_PTH_Through.DRL` and
  `Drill_PTH_Through_Via.DRL`.
  - Both process outputs byte-identical (`cmp` exit 0; both sha256
    `cca5bacde5f345d6ad3ea2e42ed58bede3df9e20968bb545c7680c7baf228a09`).
  - One finding: `DRILL_HOLE_MISSING`, `net` `None`, `x` `5.08`, `y`
    `-4.699`; `detail`: `designator` `None`, `nearest_drill_distance_mm`
    `None`, `pad` `None`, `source_center_mm` `[5.08, -4.699]`; `message`:
    `源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）`.
- Extra drill hole (`test_extra_drill_hole_is_reported`): inserts
  `X1.0Y1.0\n` before `M30` in `Drill_PTH_Through.DRL`.
  - Both process outputs byte-identical (`cmp` exit 0; both sha256
    `0a38f2688c3254ec91cea3fa9764e162bebb98816fb037c2177717e89d4703d2`).
  - One finding: `DRILL_HOLE_EXTRA`, `net` `None`, `x` `None`, `y` `None`;
    `detail`: `center_mm` `[1.0, 1.0]`, `diameter_mm` `0.508`,
    `nearest_source_distance_mm` `7.008923`, `source` `drill`; `message`:
    `钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔`.

## Change

Edited `tests/test_check4.py` only; no production code changed.

- `test_deleted_drill_holes_reports_missing` (now L637-675): added full-list
  equality pin `assert result["findings"] == [...]` with the complete
  `DRILL_HOLE_MISSING` finding dict, while keeping the existing count,
  `detail["source_center_mm"]`, `detail["nearest_drill_distance_mm"] is None`,
  `extras == []`, package drill files/holes, and `summary["drill_hole_missing"]`
  assertions.
- `test_extra_drill_hole_is_reported` (now L745-776): added full-list equality
  pin `assert result["findings"] == [...]` with the complete `DRILL_HOLE_EXTRA`
  finding dict, while keeping the existing count, `detail["center_mm"]`, and
  missing-count assertions.

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.40s
```

## Commit

`eb4cb29` test(check4): pin deleted and extra drill-hole findings exactly
(code only).

## Audit for Round DC

Remaining weaker/partial pins in `tests/test_check4.py` after Round DB:

- BOM/PnP scenario detail-only tests:
  - `test_deleting_bom_line_reports_missing_device` (L250-261) pins only the
    `detail` dict plus missing/extra counts; no full finding-dict equality.
  - `test_small_pick_place_deviation_is_reported` (L309-327) pins only the
    `detail` dict (with a redundant duplicate `deviation_mm` assert); no full
    finding-dict equality.
  - `test_extra_pick_place_designator_is_reported` (L384-395) pins only the
    `detail` dict plus missing/extra counts; no full finding-dict equality.
- BOM/PnP dedicated exact-field tests lacking full-dict equality:
  - `test_bom_device_missing_detail_exact_kind_and_fields` (L264-284)
  - `test_bom_device_extra_detail_exact_kind_and_fields` (L287-306)
  - `test_pick_place_position_deviation_detail_exact_kind_and_fields` (L330-359)
  - `test_pick_place_device_missing_detail_exact_kind_and_fields` (L362-381)
  - `test_pick_place_device_extra_detail_exact_kind_and_fields` (L398-417)
  Each pins individual fields (`kind`, absence of `severity`,
  `normalize_level`, `net`, `x`, `y`, `detail`, `message`) but has no single
  full-dict equality `hit == {...}` or `result["findings"] == [hit]`.
- Gerber exact tests lacking full-dict equality:
  - `test_gerber_pad_extra_exact_kind_severity_detail_and_message` (L579-618)
    pins `summary["total_findings"] == 1` and each field individually, but no
    `hit == {...}` / `result["findings"] == [hit]` pin.
  - `test_gerber_pad_missing_exact_kind_severity_detail_and_message` (L825-858)
    pins each field individually, but no full-dict equality pin.
- Additional partial scenario pin: `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`
  (L420-458) pins full-dict equality for the `GERBER_PAD_EXTRA` only, while
  `GERBER_PAD_MISSING` is pinned via `detail` only; full missing/extra dicts
  are already covered by `test_top_pad_findings_are_not_duplicated` (L531-577).

Completed in earlier rounds (not remaining): `test_moved_drill_holes_reports_missing_and_extra`
pins both full dicts (Round DA); `test_extra_drill_hole_exact_kind_severity_detail_and_message`
(L779-823) and `test_missing_drill_hole_exact_kind_severity_detail_and_message`
(L860-903) already pin `result["findings"] == [hit]` and `hit == {...}` (Round CZ);
`test_deleted_drill_holes_reports_missing` and `test_extra_drill_hole_is_reported`
now pin full lists (Round DB).

### Round DC Proposal

1. Probe the three BOM/PnP mutation scenarios (`_mutate_bom_deleting("R1")`,
   `_mutate_pnp_position("D1", "5.75mm")`, `_mutate_pnp_add_fake("U99")`) in two
   separate processes each with sorted JSON dumps and confirm byte-identical
   outputs.
2. Add a full finding-dict equality pin to each of the five BOM/PnP exact-field
   tests (`hit == {...}` and, where the mutation yields exactly one finding
   total, `result["findings"] == [hit]`), keeping all existing individual-field
   assertions and adjusting only tests where extra findings exist.
3. Probe the two Gerber exact-test mutations (extra top pad injection and
   shifted top pad endpoint) in two separate processes each, then add
   `hit == {...}` / `result["findings"] == [hit]` pins to
   `test_gerber_pad_extra_exact_kind_severity_detail_and_message` and
   `test_gerber_pad_missing_exact_kind_severity_detail_and_message`, keeping
   existing field and summary assertions.
4. Keep BOM/PnP scenario tests as count/detail checks unless a scenario yields
   multiple findings or is the only coverage for a field set; avoid duplicating
   full-dict pins already owned by the dedicated exact-field tests. Optionally
   promote the `GERBER_PAD_MISSING` branch of the shifted-top-pad scenario test
   if a scenario-level full pin is desired.
