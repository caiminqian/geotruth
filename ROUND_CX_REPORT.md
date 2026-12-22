# Round CX Report

## Baseline

Starting commit: `e480723` (docs: add Round CW report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.86s
```

## Probe

Ran `/tmp/opencode/probe_cx.py` in separate processes (two runs per scenario)
over the baseline pack copied from `tests/fixtures/production` with the same
top-pad rewrite as the two test scenarios. Each process printed the finding
dict as sorted JSON (`sort_keys=True, indent=2, ensure_ascii=False`).

- (a) `GERBER_PAD_MISSING` hit from
  `test_gerber_pad_missing_exact_kind_severity_detail_and_message`:
  both processes byte-identical, sha256
  `5fb412e979309ceb00480c88671ef68976cd2480dfb86b7b228e9c245f080c82`.
  Exact values:
  - `x`: `4.499559199999999`
  - `y`: `-5.82806556`
  - `detail.source_center_mm`: `[4.499559, -5.828066]`
  - `detail.nearest_gerber_endpoint_mm`: `[4.59956, -5.82807]`
  - `detail.nearest_distance_mm`: `0.100001`
  - `kind`: `GERBER_PAD_MISSING`, `net`: `GND`
- (b) `extras[0]` `GERBER_PAD_EXTRA` finding from
  `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`:
  both processes byte-identical, sha256
  `3edcf6f3a95fabe83549148e5f42621741877f3aaf94e8f8507a350590da0937`.
  Exact values:
  - `x`: `4.59956`
  - `y`: `-5.82807`
  - full dict matches the pin below (key order sorted in probe:
    `detail`, `kind`, `message`, `net`, `x`, `y`).

## Change

Edited `tests/test_check4.py` only; no production code changed.

- `test_shifted_top_pad_endpoint_in_copied_zip_is_reported` (L443):
  replaced `extras[0]["detail"]["layer"]` assertion with full exact
  `extras[0] == {...}` finding dict pin (detail with `layer`,
  `match_mode`, `nearest_source_distance_mm: 0.100001`,
  `point_mm: [4.59956, -5.82807]`, `source: "gerber"`; kind
  `GERBER_PAD_EXTRA`; message `顶层 Gerber Pad stroke 端点没有对应的源工程焊盘（4.600,-5.828 mm）`;
  `net: None`; `x: 4.59956`; `y: -5.82807`).
- `test_gerber_pad_missing_exact_kind_severity_detail_and_message`
  (L765-766): replaced tolerance asserts
  `abs(hit["x"] - 4.499559) < 1e-6` / `abs(hit["y"] + 5.828066) < 1e-6`
  with exact pins `hit["x"] == 4.499559199999999` and
  `hit["y"] == -5.82806556`.

All surrounding asserts were kept.

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.69s
```

## Commit

`c38ebb8` test(check4): pin missing-pad coords and extra finding exactly
(code only).

Note: the starting checkout was `e480723`; by the time the file was inspected,
`c38ebb8` was already the HEAD commit with exactly the requested
`tests/test_check4.py` diff (author date 2026-12-22 07:57:04 UTC). It was
verified against the probe outputs and full test run above, so no duplicate
code commit was created.

## Audit for Round CY

Remaining weaker/partial pins in `tests/test_check4.py`:

- `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`
  (L479-486): pins `extras[0]["detail"]["layer"]` and the exact `detail`
  dict only; the full extra finding (`kind`, `message`, `net`, `x`, `y`)
  is not pinned anywhere.
- `test_extra_drill_hole_is_reported` (L707): pins only
  `extras[0]["detail"]["center_mm"] == [1.0, 1.0]` plus missing count;
  the dedicated `test_extra_drill_hole_exact_kind_severity_detail_and_message`
  pins all fields individually but there is no full finding-dict pin.
- `test_extra_pick_place_designator_is_reported` (L391): pins only the
  `detail` dict and missing count; full fields exist field-by-field in
  `test_pick_place_device_extra_detail_exact_kind_and_fields`.
- `test_small_pick_place_deviation_is_reported` (L316-325): pins only
  `detail` plus `deviation_mm`; full fields exist field-by-field in
  `test_pick_place_position_deviation_detail_exact_kind_and_fields`.
- `test_deleting_bom_line_reports_missing_device` (L255-257): pins only
  the `detail` dict; full fields exist field-by-field in
  `test_bom_device_missing_detail_exact_kind_and_fields`.
- `test_missing_drill_hole_exact_kind_severity_detail_and_message`
  (L782-812) and `test_extra_drill_hole_exact_kind_severity_detail_and_message`
  (L714-744): pin every field individually plus `result["findings"] == [hit]`,
  but not a single full-dict equality pin.
- `test_moved_drill_holes_reports_missing_and_extra` (L670-671): pins only
  the ordered `kinds` list, not the two finding dicts.
- `test_deleted_drill_holes_reports_missing` (L643-644): pins only two
  `detail` fields of the missing-hole finding.

## CY Proposal

Next exact pin: promote `extras[0]` in
`test_bottom_copper_pad_stroke_is_checked_after_layer_mapping` (L479-486)
to a full exact finding dict pin. That finding is currently unpinned on
`kind`, `message`, `net`, `x`, and `y` anywhere in the file; a probe of
this scenario confirmed the values:

```python
assert extras[0] == {
    "detail": {
        "layer": "BOTTOM:Bottom Layer",
        "match_mode": "pad-stroke-endpoints",
        "nearest_source_distance_mm": float("inf"),
        "point_mm": [1.0, 0.0],
        "source": "gerber",
    },
    "kind": "GERBER_PAD_EXTRA",
    "message": "底层 Gerber Pad stroke 端点没有对应的源工程焊盘（1.000,0.000 mm）",
    "net": None,
    "x": 1.0,
    "y": 0.0,
}
```

After that, promote `test_missing_drill_hole_exact_kind_severity_detail_and_message`
and `test_extra_drill_hole_exact_kind_severity_detail_and_message` to full
single-finding dict equality pins (replacing/alongside the field-by-field
asserts) and tighten `test_moved_drill_holes_reports_missing_and_extra` to
pin both finding dicts.
