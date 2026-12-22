# Round CZ Report

## Baseline

Starting commit: `504eb91` (docs: add Round CY report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.56s
```

## Probe

Ran `/tmp/opencode/probe_cz.py` in two separate processes. It copies the
fixture pack per scenario, applies the same rewrite as each target test
(add `X1.0Y1.0` to `Drill_PTH_Through.DRL`; strip `X5.08Y-4.699` from both
through-hole and via drill files), then dumps the single resulting finding
dict as sorted JSON (`sort_keys=True, indent=2, ensure_ascii=False,
allow_nan=True`).

- Both process outputs byte-identical (`cmp` exit 0, whole stdout sha256
  `4c13e57ad4aeec9084cecabb32d10516e44954d1f7d7074ce30686627974483e`).
- `DRILL_HOLE_EXTRA` dict sha256
  `53fcccf25e03649a455f738102cf8044e697017474a05ba8e58c35e740e27063`
  (hash over JSON text plus trailing newline):
  - `kind` `DRILL_HOLE_EXTRA`, `net` `None`, `x` `None`, `y` `None`.
  - `detail`: `source` `drill`, `center_mm` `[1.0, 1.0]`,
    `diameter_mm` `0.508`, `nearest_source_distance_mm` `7.008923`.
  - `message`: `钻孔文件中 (x=1.000, y=1.000 mm) 在源工程没有对应孔`.
- `DRILL_HOLE_MISSING` dict sha256
  `2be708d14c1a14494d9c31d774ad7f8401d69e0639f2c185f993f327b8196116`
  (same hash rule):
  - `kind` `DRILL_HOLE_MISSING`, `net` `None`, `x` `5.08`, `y` `-4.699`.
  - `detail`: `designator` `None`, `pad` `None`,
    `source_center_mm` `[5.08, -4.699]`, `nearest_drill_distance_mm` `None`.
  - `message`: `源工程孔 via/TH hole 在钻孔文件中没有对应坐标（中心 5.080,-4.699 mm）`.

## Change

Edited `tests/test_check4.py` only; no production code changed.

- `test_extra_drill_hole_exact_kind_severity_detail_and_message` (now
  L721-765): added a full single-finding dict equality pin
  `assert hit == {...}` for `DRILL_HOLE_EXTRA`, keeping the existing
  `result["findings"] == [hit]` assertion and all existing field asserts.
- `test_missing_drill_hole_exact_kind_severity_detail_and_message` (now
  L802-846): added the matching full dict equality pin
  `assert hit == {...}` for `DRILL_HOLE_MISSING`, likewise preserving
  `result["findings"] == [hit]` and all existing field asserts.

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.58s
```

## Commit

`adfa6c6` test(check4): pin drill-hole findings exactly (code only).

## Audit for Round DA

Remaining weaker/partial pins in `tests/test_check4.py` after Round CZ:

- `test_moved_drill_holes_reports_missing_and_extra` (L663-680) pins only
  the ordered `kinds` list, neither the missing nor the extra finding dict.
- `test_extra_drill_hole_is_reported` (L702-718) pins only
  `extras[0]["detail"]["center_mm"] == [1.0, 1.0]` plus hit/missing counts.
- `test_deleted_drill_holes_reports_missing` (L637-660) pins only two
  `detail` fields (`source_center_mm`, `nearest_drill_distance_mm is None`)
  plus package/summary fields.
- BOM/PnP scenario tests pin mostly `detail` and counts:
  `test_deleting_bom_line_reports_missing_device` (L250-261) and
  `test_extra_pick_place_designator_is_reported` (L384-395) assert only
  the `detail` dict (plus counts); `test_small_pick_place_deviation_is_reported`
  (L309-327) asserts only `detail` (with a duplicate `deviation_mm` assert).
- Their dedicated exact-field tests
  (`test_bom_device_missing_detail_exact_kind_and_fields` L264-284,
  `test_bom_device_extra_detail_exact_kind_and_fields` L287-306,
  `test_pick_place_position_deviation_detail_exact_kind_and_fields` L330-359,
  `test_pick_place_device_missing_detail_exact_kind_and_fields` L362-381,
  `test_pick_place_device_extra_detail_exact_kind_and_fields` L398-417)
  pin every field individually but still lack a single full-dict equality
  `hit == {...}` (some also lack `result["findings"] == [hit]`).

## DA Proposal

1. Probe `test_moved_drill_holes_reports_missing_and_extra` in two separate
   processes and dump both finding dicts (missing and extra) as sorted JSON;
   confirm byte-identical across processes.
2. Promote `test_moved_drill_holes_reports_missing_and_extra` to pin both full
   finding dicts exactly (while keeping the ordered `kinds` assertion), and
   optionally tighten `test_extra_drill_hole_is_reported` /
   `test_deleted_drill_holes_reports_missing` to full-dict equality after the
   same probe check.
3. Probe the BOM/PnP scenario outputs and add full-dict equality pins to the
   dedicated exact-field tests (keeping existing field asserts and adding
   `result["findings"] == [hit]` where absent); consider whether the
   scenario-only duplicate tests should then be left as count/detail smoke
   tests or also promoted.
