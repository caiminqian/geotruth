# Round DF Report

## Baseline

Starting commit: `0c356f6` (docs: add Round DE report).

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.36s
```

## Probe

Ran `/dev/shm/geotruth-tmp/probe_df.py` in two separate processes, dumping the
full `result["findings"]` lists (plus `summary.total_findings`, count and kind
order) with `json.dumps(..., sort_keys=True, ensure_ascii=False)`. Both process
outputs were byte-identical (`cmp` exit 0; both sha256
`91c6709c2b832ffcff6d0a17d4ae907595937a5afaebe0a029b1188d6fd7eb1f`).

- `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`: total **2**,
  count **2**, order `["GERBER_PAD_EXTRA", "GERBER_PAD_MISSING"]` (EXTRA first,
  MISSING second). Findings are the 4.59956/-5.82807 extra plus the D1 pad 2
  GND missing hit.
- `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`: total **1**,
  count **1**, order `["GERBER_PAD_EXTRA"]` (BOTTOM layer, point `[1.0, 0.0]`,
  `nearest_source_distance_mm` infinite).
- `test_top_pad_findings_are_not_duplicated`: total **2**, count **2**, order
  `["GERBER_PAD_EXTRA", "GERBER_PAD_MISSING"]` (same mutation as the shifted
  scenario).
- Probe also checked the three BOM/PnP detail-only scenarios before editing:
  - `test_deleting_bom_line_reports_missing_device`: total **1**, exactly
    `BOM_DEVICE_MISSING` with `detail == {"designator": "R1", "source": "pcb"}`
    and message `"BOM 中没有源工程器件 R1 的位号"` — matches the dedicated
    exact-test dict exactly.
  - `test_small_pick_place_deviation_is_reported`: total **1**, exactly
    `PICKPLACE_POSITION_DEVIATION` with `x=5.2495704`,
    `y=-5.828014759999999` and the documented detail/message — matches the
    dedicated exact-test dict exactly.
  - `test_extra_pick_place_designator_is_reported`: total **1**, exactly
    `PICKPLACE_DEVICE_EXTRA` with `detail == {"designator": "U99", "source": "pick_and_place"}`
    and the documented message — matches the dedicated exact-test dict exactly.

## Change

Edited `tests/test_check4.py` only; no production code changed. All existing
assertions were kept except the one redundant assert explicitly removed below.

- `test_shifted_top_pad_endpoint_in_copied_zip_is_reported`: added the complete
  `GERBER_PAD_MISSING` full-dict equality for `hits[0]`, plus
  `result["summary"]["total_findings"] == 2` and
  `result["findings"] == [extras[0], hits[0]]` (pins exact list/order and
  rules out unexpected extra findings).
- `test_bottom_copper_pad_stroke_is_checked_after_layer_mapping`: added
  `result["summary"]["total_findings"] == 1` and
  `result["findings"] == [extras[0]]`.
- `test_top_pad_findings_are_not_duplicated`: added
  `result["summary"]["total_findings"] == 2` and
  `result["findings"] == [extras[0], missing[0]]` (pins exact order EXTRA then
  MISSING and the no-duplication closure).
- The three BOM/PnP detail-only tests all matched their dedicated exact dicts
  exactly, so none were left untouched:
  - `test_deleting_bom_line_reports_missing_device`: added `expected_hit` full
    BOM_DEVICE_MISSING dict and `result["findings"] == [expected_hit]`.
  - `test_small_pick_place_deviation_is_reported`: added `expected_hit` full
    PICKPLACE_POSITION_DEVIATION dict and
    `result["findings"] == [expected_hit]`; removed the redundant
    `assert hits[0]["detail"]["deviation_mm"] == 0.50043` (still covered by the
    retained `detail` dict equality and full-hit equality).
  - `test_extra_pick_place_designator_is_reported`: added `expected_hit` full
    PICKPLACE_DEVICE_EXTRA dict and `result["findings"] == [expected_hit]`.

## Verification

`tests/test_check4.py` full file after the change:

```
TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_check4.py -q
23 passed in 0.41s
```

## Commit

`db3539b` test(check4): pin scenario findings lists exactly (code only). The
report is committed separately as `docs: add Round DF report`.

## DG Audit + Proposal (added by watcher: worker died after writing report, before committing it)

check4 scenario-level list-closure pinning is now exhausted (all 23 tests pass,
scenario findings lists pinned exactly). Next queue step: same treatment for
tests/test_check3.py (17 tests), whose assertions are mostly detail-only
(hit.detail == {...} at L101/168/264/337/385/530 etc.) without full-finding
equality. Round DG: probe + pin full findings for the first three detail-only
check3 tests, small step, commit code before report, no push.
