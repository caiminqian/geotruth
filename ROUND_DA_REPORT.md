# Round DA Report

## Baseline

Starting commit: `1043f52` (docs: add Round CZ report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.38s
```

## Probe

Ran `/tmp/opencode/probe_da.py` in two separate processes. It copies the
fixture pack, applies the exact rewrite used by
`test_moved_drill_holes_reports_missing_and_extra` (replace `X5.08Y-4.699`
with `X15.08Y-4.699` in both `Drill_PTH_Through.DRL` and
`Drill_PTH_Through_Via.DRL`), then dumps the full `result["findings"]` list as
sorted JSON (`sort_keys=True, indent=2, ensure_ascii=False, allow_nan=True`).

- Both process outputs byte-identical (`cmp` exit 0; both stdout sha256
  `47ece83791edc1eb998d337a9d703ea89d4f0f7b35a867665070412dbf98730a`,
  hash over JSON text plus trailing newline).
- Findings order: `DRILL_HOLE_MISSING`, then `DRILL_HOLE_EXTRA`.
- `DRILL_HOLE_MISSING`: `net` `None`, `x` `5.08`, `y` `-4.699`;
  `detail`: `designator` `None`, `pad` `None`,
  `source_center_mm` `[5.08, -4.699]`, `nearest_drill_distance_mm` `10.0`;
  `message`: `源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）`.
- `DRILL_HOLE_EXTRA`: `net` `None`, `x` `None`, `y` `None`;
  `detail`: `source` `drill`, `center_mm` `[15.08, -4.699]`,
  `diameter_mm` `0.508`, `nearest_source_distance_mm` `10.0`;
  `message`: `钻孔文件中 (x=15.080, y=-4.699 mm) 在源工程没有对应孔`.

## Change

Edited `tests/test_check4.py` only; no production code changed.

- `test_moved_drill_holes_reports_missing_and_extra` (now L663-708):
  kept the ordered `kinds == ["DRILL_HOLE_MISSING", "DRILL_HOLE_EXTRA"]`
  assertion and added a full-list equality pin
  `assert result["findings"] == [...]` containing both complete finding dicts
  exactly as captured by the probe (missing first, extra second).

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.41s
```

## Commit

`8c403b2` test(check4): pin moved drill-hole findings exactly (code only).

## Audit for Round DB

Remaining weaker/partial pins in `tests/test_check4.py` after Round DA:

- `test_deleted_drill_holes_reports_missing` (L637-660) pins only two
  `detail` fields (`source_center_mm`, `nearest_drill_distance_mm is None`)
  plus package/summary fields; it lacks full-dict equality for the single
  `DRILL_HOLE_MISSING` finding.
- `test_extra_drill_hole_is_reported` (L730-747) pins only
  `detail["center_mm"] == [1.0, 1.0]` plus hit/missing counts; no full-dict
  equality.
- BOM/PnP scenario tests pin only `detail` and/or counts:
  `test_deleting_bom_line_reports_missing_device` (L250-261) and
  `test_extra_pick_place_designator_is_reported` (L384-395) assert only the
  `detail` dict (plus counts); `test_small_pick_place_deviation_is_reported`
  (L309-327) asserts only `detail` (with a redundant duplicate
  `deviation_mm` assert).
- Their dedicated exact-field tests
  (`test_bom_device_missing_detail_exact_kind_and_fields` L264-284,
  `test_bom_device_extra_detail_exact_kind_and_fields` L287-306,
  `test_pick_place_position_deviation_detail_exact_kind_and_fields` L330-359,
  `test_pick_place_device_missing_detail_exact_kind_and_fields` L362-381,
  `test_pick_place_device_extra_detail_exact_kind_and_fields` L398-417)
  pin every field individually (`kind`, absence of `severity`,
  `normalize_level`, `net`, `x`, `y`, `detail`, `message`) but none has a
  single full-dict equality `hit == {...}` or `result["findings"] == [hit]`.
- Note: the extra-drill (L749-793) and missing-drill (L830-873) exact tests
  already carry full-dict equality pins from Round CZ, and the moved-holes
  test now pins both full dicts. The two Gerber exact tests
  (`test_gerber_pad_extra_exact_kind_severity_detail_and_message` L579-618
  and `test_gerber_pad_missing_exact_kind_severity_detail_and_message`
  L795-828) still assert fields individually and lack full-dict equality.

## DB Proposal

1. Probe `test_deleted_drill_holes_reports_missing` and
   `test_extra_drill_hole_is_reported` in two separate processes (same sorted
   JSON dump) and promote each to a full finding-dict equality pin, keeping
   existing count/package/summary assertions.
2. Probe the BOM/PnP scenarios (`test_deleting_bom_line_reports_missing_device`,
   `test_small_pick_place_deviation_is_reported`,
   `test_extra_pick_place_designator_is_reported`) in two separate processes,
   then add a single full-dict pin `hit == {...}` (and, where the mutation
   yields exactly one finding total, `result["findings"] == [hit]`) to each
   dedicated exact-field test, preserving the existing individual field
   asserts.
3. Decide whether scenario-only smoke tests should remain count/detail checks
   or also pin full dicts (avoid duplicating exact-field tests unless the
   scenario produces multiple findings); optionally run the same probe+full-dict
   treatment for the Gerber exact tests in a follow-up round.
